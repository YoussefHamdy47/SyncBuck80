"""Rev A schematic values (docs/schematic-design.md).

Every component value in the schematic doc that is not a part's own rating comes
from here, computed from the one ``Design`` parameter set.  Resistor and capacitor
choices live in ``Design``; this module turns them into the quantities the
circuit must meet (thresholds, time constants, pin voltages, margins).
"""
from __future__ import annotations

import numpy as np

from . import losses as ls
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
    """REF buffer input: REF35250 divided; the OPA320 copies it to REF1 = REF2."""
    return divider(d.v_thr_src, d.r_ref_top, d.r_ref_bot)


def ntc_r(d: Design, t_c: float, r25: float = 10e3) -> float:
    """NTC resistance from the B model (B is an ASSUMPTION until the part is chosen)."""
    return r25 * np.exp(d.ntc_b * (1.0 / (t_c + 273.15) - 1.0 / 298.15))


def thr_src_parts(d: Design) -> dict:
    """REF35250 load, worst case: dividers, and with R46 fitted (D-26) the NTCs and VREF+."""
    parts = dict(dividers=d.v_thr_src / (d.r_ref_top + d.r_ref_bot)
                 + d.v_thr_src / (d.r_trip_top + d.r_trip_bot)
                 + d.v_thr_src / (d.r_ovthr_top + d.r_ovthr_bot))  # OVP_THR (D-28)
    if d.adc_ref_external:
        parts.update(adc=d.n_adc_vref * d.i_vref_adc, dac=d.n_dac_vref * d.i_vref_dac)
    if d.v_ntc_top == d.v_thr_src:
        parts["ntc"] = d.n_ntc * d.v_ntc_top / (ntc_r(d, d.ntc_t_max) + d.r_ntc_iso + d.r_ntc_fix)
    return parts


def thr_src_load(d: Design) -> dict:
    """REF35250 load (the OPA320 and TLV3201 inputs draw ~nothing)."""
    i = sum(thr_src_parts(d).values())
    return dict(i_load=i, il_margin=d.thr_src_il_max / i,
                load_reg=d.thr_src_load_reg * i * 1e3,
                cl_ok=d.thr_src_cl_min <= d.c_thr_src_out <= d.thr_src_cl_max,
                vin_headroom=d.v_logic * (1 - d.rail_tol_lo) - d.v_thr_src - d.thr_src_vdo)


def thr_src_line(d: Design) -> float:
    """Line-regulation error: the p5 specs hold at VIN = VREF + 0.5 V; the rail sits elsewhere."""
    v_test = d.v_thr_src + d.thr_src_vin_test
    dv = max(abs(d.v_logic * (1 + d.rail_tol) - v_test), abs(d.v_logic * (1 - d.rail_tol_lo) - v_test))
    return d.thr_src_line_reg * dv


def thr_src_tol(d: Design) -> float:
    """REF35250 worst-case error: accuracy + TC x rise + long-term + hysteresis + load + line reg."""
    return (d.thr_src_acc + d.thr_src_tc * d.t_rise + d.thr_src_ltd + d.thr_src_hyst
            + thr_src_load(d)["load_reg"] + thr_src_line(d))


def ocp_threshold(d: Design) -> dict:
    """TLV3201 threshold from the REF35250 divider and the trip current it gives."""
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

    I_trip = (V_trip - V_ref) / (G R_sh).  Both dividers hang on the REF35250, so
    its tolerance scales the difference directly (D-19, D-21; was the +3V3 rail, D-18).  Offsets add to the difference;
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
    """External LMV7235 trip: threshold from VREF_TH (D-28), compared with VOUT_OVP."""
    v_thr = divider(d.v_thr_src, d.r_ovthr_top, d.r_ovthr_bot)
    k = ovp_divider_ratio(d)
    return dict(v_thr=v_thr, v_trip=v_thr / k, ratio=k,
                v_pin_at_max_setpoint=(d.vout_max + 1.0) * k)


def ovp_tolerance(d: Design) -> dict:
    """Worst-case spread of the fixed OVP trip (D-28).

    V_trip = (V_thr + V_os) / k_ovp.  Relative terms: reference, the two 0.1 % dividers
    (a ratio R_b / (R_t + R_b) moves by (1 - k) x 2 tol).  Absolute terms at the
    comparator input: V_OS and I_B across the larger Thevenin resistance.
    """
    o = ovp_fixed(d)
    k_thr = d.r_ovthr_bot / (d.r_ovthr_top + d.r_ovthr_bot)
    r_th = max(r_parallel(d.r_ovthr_top, d.r_ovthr_bot), r_parallel(d.r_ovp_top, d.r_ovp_bot))
    parts = dict(reference=thr_src_tol(d),
                 thr_divider=(1 - k_thr) * 2 * d.r_tol_precision,
                 vout_divider=(1 - o["ratio"]) * 2 * d.r_tol_precision,
                 offset=(d.ovp_cmp_vos + d.ovp_cmp_ib * r_th) / o["v_thr"])
    rel = sum(parts.values())
    return dict(v_trip=o["v_trip"], rel=rel, v_min=o["v_trip"] * (1 - rel), v_max=o["v_trip"] * (1 + rel),
                parts=parts)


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


# DS12288 Rev 6 Table 67 p141: max R_AIN at 12 bits, f_ADC = 60 MHz.
# (sampling cycles, fast-channel R_AIN max, slow-channel R_AIN max or None)
ADC_RAIN_MAX_12B = ((2.5, 100, None), (6.5, 330, 100), (12.5, 680, 470), (24.5, 1500, 1200),
                    (47.5, 2200, 1800), (92.5, 4700, 3900), (247.5, 12000, 10000),
                    (640.5, 39000, 33000))


def adc_min_cycles(r_ain: float, fast: bool = True) -> float:
    """Shortest STM32G474 sampling time (cycles) whose Table 67 R_AIN max covers r_ain."""
    for cyc, r_fast, r_slow in ADC_RAIN_MAX_12B:
        r = r_fast if fast else r_slow
        if r is not None and r_ain <= r:
            return cyc
    return float("inf")


def adc_settle_cycles(d: Design, r_drive: float, c_pin: float, v_step: float = None) -> float:
    """Cycles for a low-impedance driver to settle the charge-share kick to 1/2 LSB."""
    a = adc_source(d, r_drive, c_pin, 1.0, v_step)
    n_tau = max(np.log(a["charge_share"] / (0.5 * a["lsb"])), 0.0)
    return r_drive * (c_pin + d.adc_c_sh) * n_tau * d.adc_f_clk


def vout_adc(d: Design) -> dict:
    """VOUT_SNS at the 200 kHz control rate: unbuffered divider (S-14) vs. OPA320 buffer (D-20)."""
    r_th = r_parallel(d.r_div_top, d.r_div_bot) + d.r_filt
    raw = adc_source(d, r_th, d.c_filt, d.fs)
    buf = adc_source(d, d.r_vsns_iso, d.c_vsns_pin, d.fs)
    t_s = 1.0 / d.fs
    cyc_raw = adc_min_cycles(r_th)
    return dict(r_th=r_th, unbuffered=raw, buffered=buf,
                cycles_unbuffered=cyc_raw, t_conv_unbuffered=(cyc_raw + d.adc_bits + 0.5) / d.adc_f_clk,
                cycles_buffered=adc_settle_cycles(d, d.r_vsns_iso, d.c_vsns_pin),
                f_pole_div=1.0 / (TWO_PI * r_th * d.c_filt),
                f_pole_iso=1.0 / (TWO_PI * d.r_vsns_iso * (d.c_vsns_pin + d.adc_c_sh)),
                t_period=t_s, v_pin_at_vout_max=(d.vout_max + 1.0) * d.r_div_bot / (d.r_div_top + d.r_div_bot))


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
def por_node(d: Design, v_rail: float = None) -> dict:
    """POR_N after PG releases: R27 to the rail, loaded by the UCC27282 EN pull-down (D-22)."""
    v_rail = d.v_logic if v_rail is None else v_rail
    v_hi = v_rail * d.r_en_drv / (d.r_por + d.r_en_drv)
    r_th = r_parallel(d.r_por, d.r_en_drv)
    return dict(v_high=v_hi, r_th=r_th, tau=r_th * d.c_por,
                margin_en=v_hi - d.v_en_drv_on, margin_lvc=v_hi - d.v_ih_lvc)


def por_delay(d: Design) -> float:
    """After PG releases, POR_N reaches V_IH = v_ih_frac * V_logic (Thevenin of R27 and R_EN)."""
    n = por_node(d)
    return n["tau"] * np.log(1.0 / (1.0 - d.v_ih_frac * d.v_logic / n["v_high"]))


def por_rc_only_frac(d: Design, t_ramp: float) -> float:
    """POR_N / V_logic at the end of a linear rail ramp of length t_ramp if the RC
    alone (no PG pull-down) had to hold it: 1 - tau/T (1 - exp(-T/tau)), scaled by the
    R27 / R_EN divider."""
    n = por_node(d)
    tau = n["tau"]
    return n["v_high"] / d.v_logic * (1.0 - tau / t_ramp * (1.0 - np.exp(-t_ramp / tau)))


def por_rc_only_max_ramp(d: Design) -> float:
    """Slowest ramp for which the RC alone keeps POR_N below V_IH at full rail."""
    from scipy.optimize import brentq
    return brentq(lambda t: por_rc_only_frac(d, t) - d.v_ih_frac, 1e-6, 10.0)


# --------------------------------------------------------- input ratings
def input_ratings(d: Design) -> dict:
    """Rated voltage of every capacitor on VIN against the 53.3 V TVS clamp (D-25)."""
    r = dict(cin_cer=d.cin_cer.v_rated, cin_bulk=d.cin_bulk_v_rated, c_aux_in=d.c_aux_in_v_rated)
    return dict(ratings=r, clamp=d.v_tvs_clamp, min_margin=min(r.values()) - d.v_tvs_clamp)


def inrush(d: Design, slew: float, vin: float | None = None, n: int = 400,
           worst_c: bool = False) -> dict:
    """Controlled inrush: the input FET ramps VIN at ``slew`` (V/s)
    into every VIN capacitor (bulk, power-stage and aux ceramics at their DC-bias
    capacitance), with the converter off.  I(v) = C(v) * slew.

    ``worst_c`` takes every capacitor at its upper tolerance with no DC-bias loss.
    Returns the peak current, ramp time, I^2 t through F1 and the energy in R53
    (r_shunt_in).  The BVT-I-R005 pulse limit is not on file (p5 has no R005 line), so no limit is applied here.
    """
    from .caps import ceramic_ceff
    vin = d.vin_max if vin is None else vin
    v = np.linspace(0.0, vin, n)
    n_cer = d.n_cin_cer + d.n_aux_in_cer
    if worst_c:
        c = np.full(n, d.cin_bulk * (1 + d.cin_bulk_tol) + n_cer * d.cin_cer.c_nom * (1 + d.cin_cer_tol))
    else:
        c = d.cin_bulk + n_cer * np.asarray([float(ceramic_ceff(d.cin_cer, x)) for x in v])
    i = c * slew
    i2t = float(np.trapezoid(i ** 2, v / slew))
    return dict(slew=slew, c_max=float(c.max()), i_peak=float(i.max()), t_ramp=vin / slew,
                charge=float(np.trapezoid(c, v)), i2t=i2t, e_r53=i2t * d.r_shunt_in,
                p_r53_peak=float(i.max()) ** 2 * d.r_shunt_in)


def q4_soa_limit(d: Design, vds: float) -> float:
    """DC SOA current of Q4 at ``vds``, derated from 25 C to soa_t_case (PSMN4R8-100YSE p3-4).

    The DC line is used for every ramp length (conservative: the ramp is < 100 ms).  The
    linear power derating to 175 C lies below the datasheet's own 125 C curve.
    """
    return d.soa_dc_i10 * (vds / 10.0) ** -d.soa_dc_k * (175.0 - d.soa_t_case) / 150.0


def u10_en(d: Design, tol: float = 0.01) -> dict:
    """VIN thresholds of the LMR36015 EN divider R60 / R61 (D-34)."""
    k = d.r_en12_top / d.r_en12_bot
    spread = (1 + tol) / (1 - tol)
    return dict(on=d.u10_v_en[1] * (1 + k), on_lo=d.u10_v_en[0] * (1 + k / spread),
                on_hi=d.u10_v_en[2] * (1 + k * spread),
                off=(d.u10_v_en[1] - d.u10_v_en_hys) * (1 + k),
                v_en_max=d.v_tvs_clamp / (1 + k))


def lm_ladder(d: Design, top: float, bot: float, tol: float = 0.01) -> tuple:
    """Nominal / lowest / highest LM74800 threshold of a divider (SNOSD95C p5, 1 % resistors)."""
    v = d.lm_v_th
    return (v[1] * (1 + top / bot), v[0] * (1 + top * (1 - tol) / (bot * (1 + tol))),
            v[2] * (1 + top * (1 + tol) / (bot * (1 - tol))))


def q4_start_soa(d: Design, vin: float | None = None) -> dict:
    """Q4 SOA during the ramp with worst-case tolerances (D-34, D-35).

    ``vin`` defaults to the lowest OV cut-off (the highest input that still turns Q4 on).
    Two points: the start (V_DS = vin) and U10 start-up (V_DS = vin - earliest EN
    threshold), where the aux converter's soft-start current also flows through Q4.  The
    resistive loads (VIN_SNS, EN divider) are taken at vin.
    """
    vin = lm_ladder(d, d.r_ov_top, d.r_ov_bot)[1] if vin is None else vin
    c63_min = d.c_dvdt * (1 - d.c_dvdt_tol) * (1 - d.c_dvdt_temp) * (1 - d.c_dvdt_bias)
    i_c = inrush(d, d.lm_i_hgate[2] / c63_min, worst_c=True)["i_peak"]
    i_res = vin / (d.r_vin_top + d.r_vin_bot) + vin / (d.r_en12_top + d.r_en12_bot)
    en = u10_en(d)
    i_charge = d.c_12v_total * (1 + d.cin_cer_tol) * d.aux12_v / d.u10_t_ss_min
    i_aux = d.aux12_v * (i_charge + d.i_12v_start_load) / (d.aux12_eff_start * en["on_lo"])
    points = dict(start=(vin, i_c + i_res), aux=(vin - en["on_lo"], i_c + i_res + i_aux))
    margins = {k_: q4_soa_limit(d, v) / i for k_, (v, i) in points.items()}
    c63_max = d.c_dvdt * (1 + d.c_dvdt_tol) * (1 + d.c_dvdt_temp)
    return dict(vin=vin, i_inrush_worst=i_c, i_res=i_res, i_aux=i_aux, points=points, margins=margins,
                margin=min(margins.values()), slew_min=d.lm_i_hgate[0] / c63_max,
                slew_max=d.lm_i_hgate[2] / c63_min, t_ramp_max=vin * c63_max / d.lm_i_hgate[0])


def q4_soa_sweep(d: Design, n: int = 12) -> dict:
    """Lowest Q4 SOA margin over the input range, UVLO-on (highest) to the lowest OV cut-off."""
    lo, hi = lm_ladder(d, d.r_uv_top, d.r_uv_bot)[2], lm_ladder(d, d.r_ov_top, d.r_ov_bot)[1]
    runs = [q4_start_soa(d, v) for v in np.linspace(lo, hi, n)]
    worst = min(runs, key=lambda r: r["margin"])
    return dict(vin_lo=lo, vin_hi=hi, margin=worst["margin"], vin_worst=worst["vin"])


def q4_turnoff(d: Design) -> dict:
    """HGATE sink current left for Q4's gate after R59 takes C63's discharge (D-35, SNOSD95C p6),
    and the VCAP sizing rule C1 >= 10 x (Ciss3 + Ciss4) (p23)."""
    ov_hi = lm_ladder(d, d.r_ov_top, d.r_ov_bot)[2]
    i_r59 = (ov_hi + d.lm_v_hgate_max) / d.r_c63_iso
    return dict(i_r59=i_r59, i_left=d.lm_i_hgate_sink_min - i_r59,
                c_vcap_min=10 * (d.q3_ciss_max + d.q4_ciss_max))


def lm74800(d: Design) -> dict:
    """LM74800-Q1 thresholds and inrush (D-33 / D-34, SNOSD95C).

    OV ladder from SW: V_ov = V(OVR) (1 + R55/R56); UVLO ladder from VS: V_uv = V(UVLOR) (1 + R57/R58).
    Worst cases: threshold min/max with 1 % resistors.  Inrush: HGATE sources I_HGATE into
    C63, the source follows, so dV/dt = I_HGATE / C_dVdT (Eq. 2 p16).
    """
    ov, ov_lo, ov_hi = lm_ladder(d, d.r_ov_top, d.r_ov_bot)
    uv, uv_lo, uv_hi = lm_ladder(d, d.r_uv_top, d.r_uv_bot)
    slews = [i / d.c_dvdt for i in d.lm_i_hgate]
    soa = q4_start_soa(d)
    worst = inrush(d, soa["i_inrush_worst"] / inrush(d, 1.0, worst_c=True)["c_max"], worst_c=True)
    i_ladder_min = min(d.lm_v_th[0] / d.r_ov_bot, d.lm_v_th[0] / d.r_uv_bot)
    return dict(ov=ov, ov_lo=ov_lo, ov_hi=ov_hi, ov_fall=d.lm_v_ovf * (1 + d.r_ov_top / d.r_ov_bot),
                uv=uv, uv_lo=uv_lo, uv_hi=uv_hi, uv_fall=d.lm_v_uvlof * (1 + d.r_uv_top / d.r_uv_bot),
                slew=slews, i_inrush_max=worst["i_peak"], t_ramp_max=soa["t_ramp_max"], soa=soa,
                soa_sweep=q4_soa_sweep(d), turnoff=q4_turnoff(d),
                inrush=worst, p_r53_margin=d.r53_p_rated / worst["p_r53_peak"],
                p_q4_start=worst["i_peak"] * soa["vin"], e_q4=0.5 * worst["charge"] * soa["vin"],
                leak_ratio=i_ladder_min / d.lm_i_leak_max)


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
    """NTC to its supply (VREF_TH in Rev A, D-26) through the D-27 isolation R, fixed R to ground."""
    return divider(d.v_ntc_top, r_ntc + d.r_ntc_iso, d.r_ntc_fix)


def ntc_isolation(d: Design) -> dict:
    """D-27: R_iso / C_iso at each NTC divider top, between VREF_TH and the off-board NTC wiring.

    * Noise current coupled into the NTC wiring at f divides between C_iso (to GND) and
      R_iso (to the low-impedance REF output): the fraction reaching VREF_TH is
      |Z_C| / |R_iso + Z_C|.
    * At REF turn-on every C_iso is at 0 V: the bound on the REF current is the static
      load (without the NTCs) plus n x V_REF / R_iso, plus the extra current into the empty
      divider filter capacitors C24, C28, C34 (D-28), against the 10 mA rating.
    * C_iso sits behind R_iso >> the 0.4 Ohm ESR bound, so it is not REF output capacitance.
    """
    def frac(f):
        zc = 1.0 / (TWO_PI * f * d.c_ntc_iso)
        return zc / abs(complex(d.r_ntc_iso, -zc))
    static = sum(v for k, v in thr_src_parts(d).items() if k != "ntc")
    caps = sum(d.v_thr_src / rt - d.v_thr_src / (rt + rb) for rt, rb in
               ((d.r_ref_top, d.r_ref_bot), (d.r_trip_top, d.r_trip_bot), (d.r_ovthr_top, d.r_ovthr_bot)))
    i_start = static + caps + d.n_ntc * d.v_ntc_top / d.r_ntc_iso
    return dict(f_corner=1.0 / (TWO_PI * d.r_ntc_iso * d.c_ntc_iso), tau=d.r_ntc_iso * d.c_ntc_iso,
                frac_at_fs=frac(d.fs), frac_at_1mhz=frac(1e6), i_startup=i_start,
                i_startup_ok=i_start <= d.thr_src_il_max,
                r_thev_cold=r_parallel(ntc_r(d, -40.0) + d.r_ntc_iso, d.r_ntc_fix),
                v_at_25=ntc_divider(d, 10e3))


# ------------------------------------------------------------- ADC ranges
def adc_ranges(d: Design) -> dict:
    """Clip point of every ADC channel at full scale v_adc_fs (D-26), and its largest signal."""
    fs = d.v_adc_fs
    k_i = d.csa_gain * d.r_shunt
    i_pk = ocp_peak_tolerance(d)
    r_vout = d.r_div_bot / (d.r_div_top + d.r_div_bot)
    r_vin = d.r_vin_bot / (d.r_vin_top + d.r_vin_bot)
    r_ovp = ovp_divider_ratio(d)
    shunt_hi = 1 + d.shunt_tol + d.shunt_tc * d.shunt_rise
    return dict(
        isns=dict(clip_hi=(fs - csa_ref(d)) / k_i, clip_lo=-csa_ref(d) / k_i,
                  clip_hi_shunt_hi=(fs - csa_ref(d)) / (k_i * shunt_hi),
                  v_at_peak=csa_ref(d) + k_i * i_pk, i_peak=i_pk,
                  v_at_neg=csa_ref(d) + k_i * d.i_neg_check),
        vout_sns=dict(clip=fs / r_vout, v_at_max=(d.vout_max + 1.0) * r_vout, v_at_ovp=d.v_ovp_fixed * r_vout),
        vout_ovp=dict(clip=fs / r_ovp, v_at_ovp=d.v_ovp_fixed * r_ovp),
        vin_sns=dict(clip=fs / r_vin, v_at_hw_trip=d.v_ovp_hw * r_vin, v_at_clamp=d.v_tvs_clamp * r_vin),
        ntc=dict(v_at_tmax=ntc_divider(d, ntc_r(d, d.ntc_t_max)),
                 ratiometric=d.v_ntc_top == fs))


def vref_drive(d: Design) -> dict:
    """REF35250 driving the MCU VREF+ (D-26): load and capacitance vs SNAS809C p4-6."""
    c = d.c_thr_src_out + d.c_vref_mcu
    t = thr_src_load(d)
    return dict(c_total=c, c_ok=d.thr_src_cl_min <= c <= d.thr_src_cl_max,
                i_load=t["i_load"], il_margin=t["il_margin"], parts=thr_src_parts(d),
                headroom=t["vin_headroom"])


# ----------------------------------------------------- input current (D-30)
def input_current(d: Design, vin: float, vout: float = None, iout: float = None) -> dict:
    """DC input current from the refined loss model (default: full load, V_OUT max)."""
    vout = d.vout_max if vout is None else vout
    iout = d.iout_max if iout is None else iout
    eta, p_loss, _ = ls.efficiency(d, vin, vout, iout)
    p_in = vout * iout + float(p_loss)
    i_in = p_in / vin
    return dict(i_in=i_in, p_in=p_in, eta=float(eta), v_pin=csa_ref(d) + d.csa_gain * d.r_shunt_in * i_in,
                p_shunt=i_in ** 2 * d.r_shunt_in)


def iin_sense(d: Design) -> dict:
    """ISNS_IN = CSA_REF + G R I_in: range, clip points and the full-load readings."""
    k = d.csa_gain * d.r_shunt_in
    shunt_hi = 1 + d.shunt_tol + d.shunt_tc * d.shunt_rise
    lo, hi = input_current(d, d.vin_min), input_current(d, d.vin_max)
    clip_hi = (d.v_adc_fs - csa_ref(d)) / k
    clip_hi_shunt = (d.v_adc_fs - csa_ref(d)) / (k * shunt_hi)
    return dict(v_zero=csa_ref(d), volts_per_amp=k, clip_hi=clip_hi, clip_lo=-csa_ref(d) / k,
                clip_hi_shunt_hi=clip_hi_shunt, at_vin_min=lo, at_vin_max=hi,
                margin=clip_hi_shunt / lo["i_in"])


def input_shunt_middlebrook(d: Design, cable_m: float = 1.0) -> dict:
    """Input-filter peak and margin with and without the input shunt in the source path."""
    r_in = abs(rv.d7_rin(d.vin_min, d.p_in_worst))

    def one(x):
        pk, f = rv.d7_peak(x, cable_m=cable_m)
        return dict(peak=float(pk), f=float(f), margin_db=float(20 * np.log10(r_in / pk)))
    return {"with": one(d), "without": one(d.with_(r_shunt_in=0.0))}


def eta_error(d: Design, vin: float = None, vout: float = None, iout: float = None,
              calibrated: bool = False) -> dict:
    """Relative error of the measured efficiency (V_OUT I_OUT) / (V_IN I_IN).

    All four channels use VREF+ = CSA_REF's source (D-26), so a reference error cancels
    in the ratio.  Uncalibrated: part tolerances, CSA_REF divider and offsets.
    Calibrated: one-point gain calibration against bench meters and the CSA zero read on
    ISNS with the converter off; temperature drift, offset mismatch and ADC error remain.
    """
    vin = d.vin_nom if vin is None else vin
    vout = d.vout_max if vout is None else vout
    iout = d.iout_max if iout is None else iout
    i_in = input_current(d, vin, vout, iout)["i_in"]
    v_adc = d.adc_et_lsb * d.v_adc_fs / 2 ** d.adc_bits
    kr = d.r_ref_bot / (d.r_ref_top + d.r_ref_bot)

    def volt(r_top, r_bot, v):
        k = r_bot / (r_top + r_bot)
        drift = (1 - k) * 2 * d.div_tc_ext * d.t_rise
        tol = 0.0 if calibrated else (1 - k) * 2 * d.r_tol_precision
        return tol + drift + v_adc / (v * k)

    def amp(r_sh, i):
        g_ohm = d.csa_gain * r_sh
        drift = d.shunt_tc * d.shunt_rise
        if calibrated:
            tol, v_off = 0.0, (2 * d.csa_vos * d.csa_gain)
        else:
            tol = d.shunt_tol + d.csa_gain_err
            v_off = (csa_ref(d) * (1 - kr) * 2 * d.r_tol_precision + d.buf_vos + d.csa_vos * d.csa_gain)
        return tol + drift + (v_off + v_adc) / (g_ohm * i)

    parts = dict(v_out=volt(d.r_div_top, d.r_div_bot, vout), i_out=amp(d.r_shunt, iout),
                 v_in=volt(d.r_vin_top, d.r_vin_bot, vin), i_in=amp(d.r_shunt_in, i_in))
    vals = np.array(list(parts.values()))
    return dict(parts=parts, rss=float(np.sqrt(np.sum(vals ** 2))), worst=float(vals.sum()),
                eta_model=input_current(d, vin, vout, iout)["eta"])


def summary(d: Design) -> dict:
    """All schematic numbers in one dict (used by docs/schematic-design.md)."""
    return dict(csa_ref=csa_ref(d), ocp=ocp_threshold(d), t_blank=blanking_tau(d),
                t_isns=isns_tau(d), t_csa=rv.csa_tau(d), ocp_delay=rv.d2_total_delay(d),
                ocp_peak=ocp_peak_revA(d), thr_src=thr_src_load(d), trip_stack=trip_tolerance_stack(d),
                ocp_peak_tol=ocp_peak_tolerance(d), vin_adc=vin_adc(d), vout_adc=vout_adc(d),
                por_node=por_node(d), por_node_min=por_node(d, d.v_logic * (1 - d.rail_tol_lo)),
                t_por_rc_only_max=por_rc_only_max_ramp(d), ovp=ovp_fixed(d), ovp_tol=ovp_tolerance(d), vin=vin_sense(d),
                vout_fb=ps.feedback_divider(d), bst=bootstrap(d), gate=gate_peak_currents(d),
                r_snub=snubber_r(d), t_por=por_delay(d), aux12=aux12(d), vin_ratings=input_ratings(d),
                ntc_25=ntc_divider(d, 10e3), ntc_iso=ntc_isolation(d), adc_ranges=adc_ranges(d), vref_drive=vref_drive(d),
                iin=iin_sense(d), middlebrook_in=input_shunt_middlebrook(d), eta_err=eta_error(d),
                eta_err_cal=eta_error(d, calibrated=True))
