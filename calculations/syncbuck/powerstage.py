"""Power-stage design equations (spec sections 4 and 6, Appendix A).

Every function is vectorised: pass numpy arrays for vin, vout, iout to sweep.
"""
from __future__ import annotations

import numpy as np

from .caps import cin_cer_eff, cout_eff
from .params import Design

TWO_PI = 2.0 * np.pi


# ---------------------------------------------------------------- duty cycle
def duty_ideal(vin, vout):
    """D = Vout / Vin (volt-second balance, lossless)."""
    return np.asarray(vout, float) / np.asarray(vin, float)


def duty_real(d: Design, vin, vout, iout):
    """Duty cycle including resistive drops (first order).

    Volt-second balance with series resistance R = DCR + Rshunt + RDS(on):
    D*Vin = Vout + Iout*R   ->   D = (Vout + Iout*R) / Vin
    """
    r = d.dcr + d.r_shunt + d.rds_on_hot
    return (np.asarray(vout, float) + np.asarray(iout, float) * r) / np.asarray(vin, float)


def on_time(d: Design, vin, vout):
    return duty_ideal(vin, vout) / d.fs


def off_time(d: Design, vin, vout):
    return (1.0 - duty_ideal(vin, vout)) / d.fs


# ----------------------------------------------------------------- inductor
def ripple_current(d: Design, vin, vout, L=None):
    """Peak-to-peak inductor ripple: dI = Vout (1 - Vout/Vin) / (fs L)."""
    L = d.L if L is None else L
    vin = np.asarray(vin, float)
    vout = np.asarray(vout, float)
    return vout * (1.0 - vout / vin) / (d.fs * L)


def l_required(d: Design, vin=28.0, vout=14.0, frac=None):
    """Inductance for a target ripple fraction of Iout_max at the worst point."""
    frac = d.ripple_target if frac is None else frac
    di = frac * d.iout_max
    return vout * (1.0 - vout / vin) / (d.fs * di)


def peak_current(d: Design, vin, vout, iout):
    return np.asarray(iout, float) + ripple_current(d, vin, vout) / 2.0


def valley_current(d: Design, vin, vout, iout):
    return np.asarray(iout, float) - ripple_current(d, vin, vout) / 2.0


def inductor_rms(d: Design, vin, vout, iout):
    """RMS of a triangle on a DC level: sqrt(I^2 + dI^2/12)."""
    di = ripple_current(d, vin, vout)
    return np.sqrt(np.asarray(iout, float) ** 2 + di ** 2 / 12.0)


# --------------------------------------------------------- output capacitors
def cout_esr(d: Design):
    """Parallel ESR of the polymer bulk capacitors."""
    return d.cout_bulk_esr / d.n_cout_bulk


def output_ripple(d: Design, vin, vout, C=None):
    """(capacitive, ESR) output ripple, p-p.

    dV_C = dI / (8 fs C)   ;   dV_ESR = dI * ESR
    """
    di = ripple_current(d, vin, vout)
    C = cout_eff(d, vout) if C is None else C
    return di / (8.0 * d.fs * C), di * cout_esr(d)


def lc_pole(d: Design, C=None, vout=20.0):
    C = cout_eff(d, vout) if C is None else C
    return 1.0 / (TWO_PI * np.sqrt(d.L * C))


def esr_zero(d: Design):
    """ESR zero of the polymer capacitors alone (the ceramics have ~no ESR)."""
    return 1.0 / (TWO_PI * cout_esr(d) * d.n_cout_bulk * d.cout_bulk)


def load_step_deviation(d: Design, di_step=2.5, C=None, fc=None, vout=12.0):
    """dV ~ dI / (2 pi fc C): the capacitor carries the step until the loop responds."""
    C = cout_eff(d, vout) if C is None else C
    fc = d.fc_v if fc is None else fc
    return di_step / (TWO_PI * fc * C)


def output_energy(d: Design, v=20.0, C=None):
    C = cout_eff(d, v) if C is None else C
    return 0.5 * C * v ** 2


# ---------------------------------------------------------- input capacitors
def cin_rms(iout, D, di=None):
    """Input-capacitor RMS current.

    Ripple-free: I sqrt(D(1-D)).  With inductor ripple dI included:
    sqrt(D (I^2 + dI^2/12) - (D I)^2).
    """
    iout = np.asarray(iout, float)
    D = np.asarray(D, float)
    if di is None:
        return iout * np.sqrt(D * (1.0 - D))
    return np.sqrt(np.maximum(D * (iout ** 2 + np.asarray(di) ** 2 / 12.0) - (D * iout) ** 2, 0.0))


def input_ripple(d: Design, iout, D, C=None, vin=24.0):
    """Input ripple at the FETs from the ceramics alone: I D (1-D) / (fs C)."""
    C = cin_cer_eff(d, vin) if C is None else C
    return np.asarray(iout, float) * D * (1.0 - D) / (d.fs * C)


# ------------------------------------------------------------- switch node
def ring_frequency(d: Design, coss=None):
    coss = d.coss if coss is None else coss
    return 1.0 / (TWO_PI * np.sqrt(d.l_loop * coss))


def ring_z0(d: Design, coss=None):
    coss = d.coss if coss is None else coss
    return np.sqrt(d.l_loop / coss)


def ring_overshoot(d: Design, i=4.0, coss=None):
    """Overshoot ~ I * Z0 (energy of L*I^2/2 moved into Coss)."""
    return i * ring_z0(d, coss)


def snubber_loss(d: Design, vin=24.0):
    """RC snubber: the capacitor is charged and discharged every cycle: Cs V^2 fs."""
    return d.c_snubber * vin ** 2 * d.fs


def bootstrap_cmin(d: Design):
    """TI SLUA618A eq. 31: C >= (Qg + Qrr + Ibst * ton_max) / dV."""
    ton_max = d.d_max_fw / d.fs
    return (d.qg + d.qrr_bst_diode + d.i_bst * ton_max) / d.v_bst_droop


# ------------------------------------------------------------ short circuit
def short_di_dt(d: Design, vin=24.0, vout=0.0, L=None):
    L = d.L if L is None else L
    return (vin - vout) / L


# --------------------------------------------------------------- misc rows
def input_current_full_load(d: Design, vin=22.0, pout=80.0, eta=0.94):
    return pout / (vin * eta)


def converter_input_resistance(vin, pin):
    """Incremental input resistance of a regulated converter: -Vin^2 / Pin."""
    return -np.asarray(vin, float) ** 2 / pin


def feedback_divider(d: Design):
    ratio = d.r_div_bot / (d.r_div_top + d.r_div_bot)
    r_th = d.r_div_top * d.r_div_bot / (d.r_div_top + d.r_div_bot)
    f_pole = 1.0 / (TWO_PI * (r_th + d.r_filt) * d.c_filt)
    return ratio, r_th, f_pole


def delay_phase_deg(f, t_delay):
    return 360.0 * f * t_delay
