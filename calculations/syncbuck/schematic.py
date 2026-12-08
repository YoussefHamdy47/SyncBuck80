"""Rev A schematic values (docs/schematic-design.md).

Every component value in the schematic doc that is not a part's own rating comes
from here, computed from the one ``Design`` parameter set.  Resistor and capacitor
choices live in ``Design``; this module turns them into the quantities the
circuit must meet (thresholds, time constants, pin voltages, margins).
"""
from __future__ import annotations

import numpy as np

from . import powerstage as ps
from . import review as rv
from .params import Design

TWO_PI = 2.0 * np.pi

E24 = (1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0,
       3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1)
E96 = tuple(round(10 ** (i / 96), 2) for i in range(96))


def e_nearest(x: float, series=E96) -> float:
    """Nearest value of an E-series to x (decade-scaled)."""
    dec = 10 ** np.floor(np.log10(x))
    cands = [v * dec for v in series] + [10 * dec]
    return float(min(cands, key=lambda v: abs(v - x)))


def divider(v_top: float, r_top: float, r_bot: float) -> float:
    return v_top * r_bot / (r_top + r_bot)


def r_parallel(a: float, b: float) -> float:
    return a * b / (a + b)


# ------------------------------------------------------- current sense / OCP
def csa_ref(d: Design) -> float:
    """REF buffer input: 3.3 V divided; the OPA320 copies it to REF1 = REF2."""
    return divider(d.v_logic, d.r_ref_top, d.r_ref_bot)


def ocp_threshold(d: Design) -> dict:
    """TLV3201 threshold from the 3.3 V divider and the trip current it gives."""
    k = d.csa_gain * d.r_shunt
    v_trip = divider(d.v_logic, d.r_trip_top, d.r_trip_bot)
    i_trip = (v_trip - csa_ref(d)) / k
    target = d.v_ref_csa + d.i_trip * k
    return dict(v_trip=v_trip, i_trip=i_trip, v_trip_target=target,
                r_bot_exact=d.r_trip_top * target / (d.v_logic - target))


def blanking_tau(d: Design) -> float:
    return d.r_blank * d.c_blank


def blanking_chain_value(d: Design) -> float:
    """The blanking delay budgeted in the D.2 chain (must match R_b C_b)."""
    for name, t, _ in d.ocp_chain:
        if name.startswith("Blanking"):
            return t
    raise KeyError("no blanking stage in ocp_chain")


def isns_tau(d: Design) -> float:
    return d.r_isns * d.c_isns


def ocp_peak_revA(d: Design) -> float:
    """D.2 worst-case peak with the Rev A chain (fault-OR gate included)."""
    return rv.d2_worst_peak(d)[0]


# ------------------------------------------------------------- output OVP
def ovp_divider_ratio(d: Design) -> float:
    return d.r_ovp_bot / (d.r_ovp_top + d.r_ovp_bot)


def ovp_fixed(d: Design) -> dict:
    """External LMV7235 trip: threshold from 3.3 V, compared with VOUT_OVP."""
    v_thr = divider(d.v_logic, d.r_ovthr_top, d.r_ovthr_bot)
    k = ovp_divider_ratio(d)
    return dict(v_thr=v_thr, v_trip=v_thr / k, ratio=k,
                v_pin_at_max_setpoint=(d.vout_max + 1.0) * k)


# ---------------------------------------------------------------- input OV
def vin_sense(d: Design) -> dict:
    k = d.r_vin_bot / (d.r_vin_top + d.r_vin_bot)
    r_th = r_parallel(d.r_vin_top, d.r_vin_bot)
    return dict(ratio=k,
                v_at_hw_trip=d.v_ovp_hw * k,          # COMP7 threshold (DAC)
                v_at_fw_trip=d.v_ovp_fw * k,
                v_at_tvs_br_min=d.v_tvs_br_min * k,
                v_at_tvs_clamp=d.v_tvs_clamp * k,
                vin_at_rail=d.v_mcu_abs / k,
                i_inj_at_clamp=(d.v_tvs_clamp - d.v_mcu_abs) / d.r_vin_top,
                f_pole=1.0 / (TWO_PI * r_th * d.c_vin_filt))


# -------------------------------------------------------------- gate drive
def bootstrap(d: Design) -> dict:
    cmin = ps.bootstrap_cmin(d)
    c_vdd = d.c_vdd_ratio * d.c_bst
    return dict(c_min=cmin, c_bst=d.c_bst, margin=d.c_bst / cmin,
                droop=(d.qg + d.i_bst * d.d_max_fw / d.fs) / d.c_bst,
                c_vdd_min=c_vdd)


def gate_peak_currents(d: Design) -> dict:
    """Upper bound on gate current (driver output resistance ignored)."""
    return dict(i_on=d.vdrv / d.rg_on, i_off=d.vdrv / d.rg_off)


def snubber_r(d: Design) -> float:
    """RC-snubber resistor = characteristic impedance of the switch-node ring."""
    return float(ps.ring_z0(d))


# ----------------------------------------------------------- fault logic
def por_delay(d: Design) -> float:
    """POR_N reaches the LVC V_IH ~ 0.65 * V_logic after ~ R C ln(1/(1-0.65))."""
    return d.r_por * d.c_por * np.log(1.0 / (1.0 - 0.65))


# ------------------------------------------------------------ aux supplies
def aux12(d: Design) -> dict:
    vout = d.aux12_v_fb * (1 + d.aux12_r_fb_top / d.aux12_r_fb_bot)
    vin = d.vin_max
    di = (vin - vout) * vout / (vin * d.aux12_fsw * d.aux12_L)
    di_target = d.aux12_ripple_frac * d.aux12_i_rated
    l_target = (vin - d.aux12_v) * d.aux12_v / (vin * d.aux12_fsw * di_target)
    return dict(vout=vout, ripple=di, l_target=l_target,
                r_fb_top_exact=d.aux12_r_fb_bot * (d.aux12_v / d.aux12_v_fb - 1))


# ------------------------------------------------------------------- NTC
def ntc_divider(d: Design, r_ntc: float) -> float:
    """NTC to 3.3 V, fixed resistor to ground: pin voltage."""
    return divider(d.v_logic, r_ntc, d.r_ntc_fix)


def summary(d: Design) -> dict:
    """All schematic numbers in one dict (used by docs/schematic-design.md)."""
    return dict(csa_ref=csa_ref(d), ocp=ocp_threshold(d), t_blank=blanking_tau(d),
                t_isns=isns_tau(d), t_csa=rv.csa_tau(d), ocp_delay=rv.d2_total_delay(d),
                ocp_peak=ocp_peak_revA(d), ovp=ovp_fixed(d), vin=vin_sense(d),
                vout_fb=ps.feedback_divider(d), bst=bootstrap(d), gate=gate_peak_currents(d),
                r_snub=snubber_r(d), t_por=por_delay(d), aux12=aux12(d),
                ntc_25=ntc_divider(d, 10e3))
