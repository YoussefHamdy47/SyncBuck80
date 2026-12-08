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
    """REF buffer input: REF35300 divided; the OPA320 copies it to REF1 = REF2."""
    return divider(d.v_thr_src, d.r_ref_top, d.r_ref_bot)


def thr_src_load(d: Design) -> dict:
    """REF35300 load: both dividers (the OPA320 and TLV3201 inputs draw ~nothing)."""
    i = d.v_thr_src / (d.r_ref_top + d.r_ref_bot) + d.v_thr_src / (d.r_trip_top + d.r_trip_bot)
    return dict(i_load=i, il_margin=d.thr_src_il_max / i,
                load_reg=d.thr_src_load_reg * i * 1e3,
                cl_ok=d.thr_src_cl_min <= d.c_thr_src_out <= d.thr_src_cl_max,
                vin_headroom=d.v_logic * (1 - 0.035) - d.v_thr_src - d.thr_src_vdo)


def thr_src_tol(d: Design) -> float:
    """REF35300 worst-case error: accuracy + TC x rise + long-term + hysteresis + load reg."""
    return (d.thr_src_acc + d.thr_src_tc * d.t_rise + d.thr_src_ltd + d.thr_src_hyst
            + thr_src_load(d)["load_reg"])


def ocp_threshold(d: Design) -> dict:
    """TLV3201 threshold from the 3.3 V divider and the trip current it gives."""
    k = d.csa_gain * d.r_shunt
    v_trip = divider(d.v_thr_src, d.r_trip_top, d.r_trip_bot)
    i_trip = (v_trip - csa_ref(d)) / k
    target = csa_ref(d) + d.i_trip * k
    return dict(v_trip=v_trip, i_trip=i_trip, v_trip_target=target,
                r_bot_exact=d.r_trip_top * target / (d.v_thr_src - target))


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


def trip_tolerance_stack(d: Design) -> dict:
    """Worst-case high OCP trip current from the Rev A threshold circuit.

    I_trip = (V_trip - V_ref) / (G R_sh).  Both dividers hang on the REF35300, so
    its tolerance scales the difference directly (D-19; was the +3V3 rail, D-18).  Offsets add to the difference;
    gain error and a low shunt divide it.
    """
    k = d.csa_gain * d.r_shunt
    v_ref, v_trip = csa_ref(d), divider(d.v_thr_src, d.r_trip_top, d.r_trip_bot)
    dv = v_trip - v_ref
    kt = d.r_trip_bot / (d.r_trip_top + d.r_trip_bot)
    kr = d.r_ref_bot / (d.r_ref_top + d.r_ref_bot)
    e_div = d.v_thr_src * (kt * (1 - kt) + kr * (1 - kr)) * 2 * d.r_tol_precision
    e_off = d.cmp_vos + d.cmp_hyst / 2 + d.buf_vos + d.csa_vos * d.csa_gain
    shunt_low = d.shunt_tol + d.shunt_tc * d.shunt_rise
    i_nom = dv / k
    src = thr_src_tol(d)
    i_max = (dv * (1 + src) + e_div + e_off) / (k * (1 - d.csa_gain_err) * (1 - shunt_low))
    return dict(i_nom=i_nom, i_max=i_max, rel=i_max / i_nom - 1,
                rel_vs_target=i_max / d.i_trip - 1,
                parts=dict(reference=src, dividers=e_div / dv, offsets=e_off / dv,
                           gain=d.csa_gain_err, shunt=shunt_low))


def ocp_peak_tolerance(d: Design) -> float:
    """D.2 peak from the computed worst trip (not the trip_tol budget)."""
    _, didt, _ = rv.d2_worst_peak(d)
    return trip_tolerance_stack(d)["i_max"] + didt * rv.d2_total_delay(d)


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
    return dict(ratio=k, r_th=r_th,
                vin_fs_ext_ref=d.v_adc_ref_ext / k,       # 3.0 V VREF: ADC clips above this
                v_at_hw_trip=d.v_ovp_hw * k,          # COMP7 threshold (DAC)
                v_at_fw_trip=d.v_ovp_fw * k,
                v_at_tvs_br_min=d.v_tvs_br_min * k,
                v_at_tvs_clamp=d.v_tvs_clamp * k,
                vin_at_rail=d.v_mcu_abs / k,
                i_inj_at_clamp=(d.v_tvs_clamp - d.v_mcu_abs) / d.r_vin_top,
                f_pole=1.0 / (TWO_PI * r_th * d.c_vin_filt))


def adc_source(d: Design, r_th: float, c_pin: float, f_sample: float, v_step: float = None,
               bits: int = None) -> dict:
    """SAR-ADC loading of an RC-filtered divider tap.

    charge_share: kick when the sample cap (left at another channel's voltage,
    worst a full-scale step) connects to the pin reservoir; it is the error if
    the sampling time is short compared with r_th * c_pin.
    dc_error: average current C_sh * V_step * f_sample through r_th.
    """
    v_step = d.v_adc_ref_ext if v_step is None else v_step
    bits = d.adc_bits if bits is None else bits
    lsb = d.v_adc_ref_ext / 2 ** bits
    share = v_step * d.adc_c_sh / (c_pin + d.adc_c_sh)
    dc = d.adc_c_sh * v_step * f_sample * r_th
    tau = r_th * (c_pin + d.adc_c_sh)
    t_s_no_cap = r_th * d.adc_c_sh * np.log(2 ** (bits + 1))
    return dict(lsb=lsb, charge_share=share, charge_share_lsb=share / lsb,
                dc_error=dc, dc_error_lsb=dc / lsb, tau=tau,
                recovers=5 * tau < 1.0 / f_sample, t_s_without_pin_cap=t_s_no_cap)


def vin_adc(d: Design) -> dict:
    v = vin_sense(d)
    return adc_source(d, v["r_th"], d.c_vin_filt, d.f_vin_sample_max)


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
    """After PG releases, POR_N reaches V_IH = v_ih_frac * V_logic after R C ln(1/(1-f))."""
    return d.r_por * d.c_por * np.log(1.0 / (1.0 - d.v_ih_frac))


def por_rc_only_frac(d: Design, t_ramp: float) -> float:
    """POR_N / V_logic at the end of a linear rail ramp of length t_ramp if the RC
    alone (no PG pull-down) had to hold it: 1 - tau/T (1 - exp(-T/tau))."""
    tau = d.r_por * d.c_por
    return 1.0 - tau / t_ramp * (1.0 - np.exp(-t_ramp / tau))


def por_rc_only_max_ramp(d: Design) -> float:
    """Slowest ramp for which the RC alone keeps POR_N below V_IH at full rail."""
    from scipy.optimize import brentq
    return brentq(lambda t: por_rc_only_frac(d, t) - d.v_ih_frac, 1e-6, 10.0)


# ------------------------------------------------------------ aux supplies
def aux12(d: Design) -> dict:
    vout = d.aux12_v_fb * (1 + d.aux12_r_fb_top / d.aux12_r_fb_bot)
    vin = d.vin_max
    di = (vin - vout) * vout / (vin * d.aux12_fsw * d.aux12_L)
    di_target = d.aux12_ripple_frac * d.aux12_i_rated
    l_target = (vin - d.aux12_v) * d.aux12_v / (vin * d.aux12_fsw * di_target)
    f_hi = d.aux12_fsw_max * (1 + d.aux12_ss_span)
    t_on_clamp = d.aux12_v / d.v_tvs_clamp / f_hi        # ideal D, highest frequency
    return dict(vout=vout, ripple=di, l_target=l_target,
                ripple_clamp=(d.v_tvs_clamp - vout) * vout / (d.v_tvs_clamp * d.aux12_fsw * d.aux12_L),
                r_fb_top_exact=d.aux12_r_fb_bot * (d.aux12_v / d.aux12_v_fb - 1),
                t_on_at_clamp=t_on_clamp, t_on_margin=t_on_clamp / d.aux12_ton_min,
                harmonic_nominal=d.aux12_fsw / d.fs,
                band_nominal=(d.aux12_fsw * (1 - d.aux12_ss_span), d.aux12_fsw * (1 + d.aux12_ss_span)),
                band_worst=(d.aux12_fsw_min * (1 - d.aux12_ss_span), f_hi))


def harmonic_clearance(f_lo: float, f_hi: float, fs: float) -> float:
    """Distance (Hz) from a band to the nearest harmonic of fs; negative if one lies inside."""
    n_lo, n_hi = np.ceil(f_lo / fs), np.floor(f_hi / fs)
    if n_lo <= n_hi:
        return -1.0
    return float(min(f_lo - np.floor(f_lo / fs) * fs, np.ceil(f_hi / fs) * fs - f_hi))


# ------------------------------------------------------------------- NTC
def ntc_divider(d: Design, r_ntc: float) -> float:
    """NTC to 3.3 V, fixed resistor to ground: pin voltage."""
    return divider(d.v_logic, r_ntc, d.r_ntc_fix)


def summary(d: Design) -> dict:
    """All schematic numbers in one dict (used by docs/schematic-design.md)."""
    return dict(csa_ref=csa_ref(d), ocp=ocp_threshold(d), t_blank=blanking_tau(d),
                t_isns=isns_tau(d), t_csa=rv.csa_tau(d), ocp_delay=rv.d2_total_delay(d),
                ocp_peak=ocp_peak_revA(d), thr_src=thr_src_load(d), trip_stack=trip_tolerance_stack(d),
                ocp_peak_tol=ocp_peak_tolerance(d), vin_adc=vin_adc(d),
                t_por_rc_only_max=por_rc_only_max_ramp(d), ovp=ovp_fixed(d), vin=vin_sense(d),
                vout_fb=ps.feedback_divider(d), bst=bootstrap(d), gate=gate_peak_currents(d),
                r_snub=snubber_r(d), t_por=por_delay(d), aux12=aux12(d),
                ntc_25=ntc_divider(d, 10e3))
