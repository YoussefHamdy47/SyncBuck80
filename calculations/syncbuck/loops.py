"""First-pass loop feasibility check (spec 8.1-8.3).  Full design is phase 2.

Current loop:  T_i(s) = C_i(s) * Vin/(s L) * 1/(1 + s tau_a) * exp(-s t_d) [* exp(-s tau_a)]
Voltage loop:  T_v(s) = C_v(s) * T_icl(s) * Z_o(s) * 1/(1 + s/w_fb) * exp(-s t_dv)

* t_d = 1.5 Ts (sample, compute, PWM zero-order hold);
* the optional exp(-s tau_a) is the extra ADC-trigger delay that compensates
  the amplifier lag (D.5);
* T_icl = T_i / (1 + T_i) is the closed current loop seen by the voltage loop;
* t_dv = (N - 1) T_s / 2: both PIs run in the same ISR, so the sample-compute-PWM
  delay is already inside T_icl; a voltage PI run every N-th ISR adds only the
  hold of its I_ref over N periods (D-32; before, t_dv = 1.5 N T_s counted the
  1.5 T_s twice);
* Z_o = R || (ESR + 1/(s C_bulk)) || 1/(s C_cer)   with derated ceramics;
* PI controllers C(s) = Kp (1 + w_z / s), w_z = w_c / zfac, Kp chosen so that
  |T(j w_c)| = 1 for the delay-free plant at the target crossover.
Gains are in normalised units (duty per ampere, amperes per volt): the ADC and
sensor scale factors cancel once the controller is expressed in engineering
units, which is how the firmware will implement it.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .caps import ceramic_ceff, cout_eff
from .params import Design
from .powerstage import TWO_PI, cout_esr, feedback_divider
from .review import csa_tau


@dataclass
class Margins:
    fc: float
    pm: float
    gm_db: float
    f180: float


def freq_axis(n=4000):
    return np.logspace(1, np.log10(5e5), n)


def pi_ctrl(s, kp, wz):
    return kp * (1 + wz / s)


def current_loop(d: Design, f, vin=24.0, comp_trigger=True, zfac=10.0, L=None,
                 kp_vin=None):
    """Loop gain T_i(jw).  kp_vin: the Vin used to compute Kp (feed-forward
    normalisation); by default the actual Vin, i.e. perfect Vin feed-forward."""
    L = d.L if L is None else L
    s = 2j * np.pi * np.asarray(f, float)
    wc = TWO_PI * d.fc_i
    kp = wc * d.L / (vin if kp_vin is None else kp_vin)
    tau = csa_tau(d)
    td = d.delay_periods / d.fs + (tau if comp_trigger else 0.0)
    plant = vin / (s * L)
    return pi_ctrl(s, kp, wc / zfac) * plant / (1 + s * tau) * np.exp(-s * td)


def zout(d: Design, f, r_load, vout=12.0):
    s = 2j * np.pi * np.asarray(f, float)
    c_cer = d.n_cout_cer * ceramic_ceff(d.cout_cer, vout)
    c_b = d.n_cout_bulk * d.cout_bulk
    y = 1 / r_load + 1 / (cout_esr(d) + 1 / (s * c_b)) + s * c_cer
    return 1 / y


def voltage_loop(d: Design, f, r_load=5.0, vout=12.0, vin=24.0, zfac=5.0,
                 decimation=None, comp_trigger=True):
    s = 2j * np.pi * np.asarray(f, float)
    decimation = d.v_loop_decimation if decimation is None else decimation
    ti = current_loop(d, f, vin=vin, comp_trigger=comp_trigger)
    ticl = ti / (1 + ti)
    ratio, _, f_fb = feedback_divider(d)
    wc = TWO_PI * d.fc_v
    kv = wc * cout_eff(d, vout) / ratio      # firmware gain per volt at the ADC pin (D-24)
    tdv = (decimation - 1) / 2 / d.fs       # I_ref hold only; 1.5 Ts is in T_icl (D-32)
    return pi_ctrl(s, kv, wc / zfac) * ticl * zout(d, f, r_load, vout) * ratio \
        / (1 + s / (TWO_PI * f_fb)) * np.exp(-s * tdv)


def margins(f, T):
    """Crossover (first |T| = 1 going down), phase margin, gain margin."""
    mag = np.abs(T)
    ph = np.unwrap(np.angle(T))
    ph_deg = np.degrees(ph)
    idx = np.nonzero((mag[:-1] >= 1) & (mag[1:] < 1))[0]
    if idx.size == 0:
        return Margins(np.nan, np.nan, np.nan, np.nan)
    k = idx[0]
    # log interpolation
    x = (np.log(mag[k])) / (np.log(mag[k]) - np.log(mag[k + 1]))
    fc = np.exp(np.log(f[k]) + x * (np.log(f[k + 1]) - np.log(f[k])))
    pc = ph_deg[k] + x * (ph_deg[k + 1] - ph_deg[k])
    pm = 180 + pc
    j = np.nonzero((ph_deg[:-1] > -180) & (ph_deg[1:] <= -180))[0]
    j = j[f[j] > fc] if j.size else j
    if j.size == 0:
        return Margins(fc, pm, np.inf, np.nan)
    j = j[0]
    gm_db = -20 * np.log10(mag[j])
    return Margins(fc, pm, gm_db, f[j])


def phase_budget_current(d: Design, comp_trigger=True, zfac=10.0):
    """Analytic phase budget at the target crossover (degrees of lag)."""
    fc = d.fc_i
    tau = csa_tau(d)
    return {
        "integrator plant": 90.0,
        "PI zero (fc/%g)" % zfac: np.degrees(np.arctan(1 / zfac)),
        "digital delay 1.5 Ts": 360 * fc * d.delay_periods / d.fs,
        "amplifier pole": np.degrees(np.arctan(TWO_PI * fc * tau)),
        "trigger compensation delay": 360 * fc * tau if comp_trigger else 0.0,
    }
