"""One parameter set drives every calculation.

Two factories are provided:

* :func:`spec_rev11` reproduces the numbers assumed in specification Rev 1.1
  (Appendix A and D).  The tests assert against these.
* :func:`primary_parts` uses the datasheet values of the primary part choices in
  ``docs/parts-shortlist.md``.  Swap a part there and here, rerun the notebook,
  and every result and plot updates.

All values are SI (V, A, H, F, Ohm, s, W, Hz).  Capacitances of ceramic parts
are *nominal* here; :mod:`syncbuck.caps` turns them into DC-bias-derated
(effective) values at the operating voltage.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Dict, Tuple


@dataclass(frozen=True)
class CeramicCap:
    """A ceramic capacitor and its DC-bias derating model.

    Derating model: C(V) = C_nom / (1 + (V / v_half) ** n)
    v_half is the voltage at which half the nominal capacitance is left.
    """
    c_nom: float
    v_rated: float
    v_half: float
    n: float = 1.5
    esr: float = 3e-3
    part: str = ""
    source: str = "UNVERIFIED: fit to the spec's effective-capacitance assumption"


@dataclass(frozen=True)
class Design:
    name: str

    # --- operating envelope (spec 2.1) ---
    vin_min: float = 22.0
    vin_nom: float = 24.0
    vin_max: float = 28.0
    vout_min: float = 1.0
    vout_max: float = 20.0
    iout_max: float = 4.0
    fs: float = 200e3

    # --- inductor (4.2) ---
    L: float = 33e-6
    L_tol: float = 0.20               # worst-case low tolerance used in D.2
    dcr: float = 20e-3
    isat: float = 8.0
    p_core_ref: float = 0.15          # core + AC copper at the reference ripple
    di_core_ref: float = 0.505        # ripple at which p_core_ref applies (24->20 V)
    core_beta: float = 2.2            # Steinmetz-like exponent on ripple (assumption)
    ripple_target: float = 0.30

    # --- output capacitors (4.3) ---
    n_cout_bulk: int = 2
    cout_bulk: float = 220e-6         # polymer, no DC-bias derating
    cout_bulk_esr: float = 23e-3     # KEMET A785MN227M1VLAS023, 100 kHz 20 C (A785 data sheet p7)
    n_cout_cer: int = 4
    cout_cer: CeramicCap = CeramicCap(10e-6, 50, v_half=20.0, part="10 uF 50 V X7R 1210")

    # --- input capacitors (4.4) ---
    cin_bulk: float = 220e-6          # aluminium electrolytic
    cin_bulk_esr: float = 0.30        # middle of the 0.1-0.5 Ohm window
    cin_bulk_esl: float = 15e-9       # assumption
    n_cin_cer: int = 6
    cin_cer: CeramicCap = CeramicCap(4.7e-6, 50, v_half=19.7, part="4.7 uF 50 V X7R 1210")
    cin_esr_loss: float = 5e-3        # ESR used in the loss table

    # --- MOSFETs (4.5 / 5.1) ---
    rds_on_25: float = 7e-3
    rds_on_hot: float = 10e-3
    qg: float = 20e-9
    qrr: float = 25e-9
    coss: float = 400e-12
    t_rf: float = 30e-9               # tr + tf total
    vf_body: float = 0.8
    t_dt_cond: float = 40e-9          # body-diode conduction per edge
    t_deadtime: float = 50e-9
    vdrv: float = 12.0
    vds_rating: float = 60.0
    vgs_th_min: float = 2.0

    # --- other loss terms (5.1) ---
    r_shunt: float = 5e-3
    r_revpol: float = 5e-3
    p_pcb: float = 0.10
    p_aux: float = 0.60
    c_snubber: float = 1.2e-9
    snubber_fitted: bool = False

    # --- input current sense (D-30): shunt after Q3, upstream of C2 / C3-C8 ---
    r_shunt_in: float = 0.0           # 0 = not fitted (spec Rev 1.1)
    adc_et_lsb: float = 6.6           # ADC total unadjusted error max, DS12288 Table 69 p145

    # --- layout parasitics (6.2) ---
    l_loop: float = 3e-9

    # --- bootstrap (4.6, SLUA618A eq. 31) ---
    i_bst: float = 1e-3
    d_max_fw: float = 0.94
    v_bst_droop: float = 3.0
    qrr_bst_diode: float = 0.0

    # --- current sensing (7.1, D.4, D.5) ---
    csa_gain: float = 50.0
    csa_bw: float = 400e3
    csa_vos: float = 25e-6            # max input offset (INA240: +-25 uV)
    v_ref_csa: float = 0.825
    v_adc_fs: float = 3.3
    adc_bits: int = 12
    csa_headroom: float = 0.05        # output swing to VS (typ)
    i_trip: float = 6.0
    trip_tol: float = 0.03

    # --- OCP delay chain (D.2), seconds ---
    ocp_chain: Tuple[Tuple[str, float, str], ...] = (
        ("Current-sense amplifier lag", -1.0, "tau = 1/(2 pi BW) (computed)"),
        ("Blanking RC", 0.15e-6, "design value"),
        ("Comparator", 0.08e-6, "propagation + low overdrive"),
        ("Latch", 0.01e-6, "74LVC1G74 class"),
        ("Driver enable -> outputs low", 0.05e-6, "spec assumption (verify)"),
        ("FET turn-off", 0.03e-6, "gate discharge"),
    )

    # --- voltage sensing (7.2) ---
    r_div_top: float = 56e3
    r_div_bot: float = 10e3
    r_filt: float = 100.0
    c_filt: float = 1e-9

    # --- control (8) ---
    fc_i: float = 10e3
    fc_v: float = 2e3
    delay_periods: float = 1.5
    v_loop_decimation: int = 1        # spec 13: voltage PI every 4th ISR -> 4
    r_load_nom: float = 5.0

    # --- time-domain simulation (sim.py) ---
    t_pwm_res: float = 184e-12        # HRTIM high-resolution step, as quoted in calculations.md; DS page UNVERIFIED
    t_softstart: float = 10e-3        # spec: soft start default 10 ms (1-50 ms)
    i_ref_max: float = 4.8            # D-32: fixed inner I_ref clamp, 20 % above iout_max, below the OCP trip
    fc_cc: float = 200.0              # D-32: crossover of the outer CC loop (user I_set), 1/10 of fc_v
    v_cc_track: float = 0.1           # D-32: in CC, V_ref is held this far above V_out
    t_vin_step: float = 100e-6        # ASSUMPTION: rise time of a bench-supply line step

    # --- energy return (D.1) ---
    v_fold_start: float = 29.0
    v_fold_end: float = 30.0
    i_neg_max: float = 1.0
    downramp_time: float = 10e-3

    # --- input network (D.7) ---
    l_cable_per_m: float = 1e-6
    r_cable_per_m: float = 30e-3
    p_in_worst: float = 85.0

    # --- protection thresholds (2.1, D.1 ladder) ---
    v_ovp_fw: float = 31.0
    v_ovp_hw: float = 32.0
    v_tvs_br_min: float = 36.7
    v_tvs_clamp: float = 53.3
    ring_overshoot: float = 11.0

    # --- ADC accuracy budget (D.6) ---
    t_rise: float = 40.0
    div_tc: float = 25e-6
    ref_tc_int: float = 37.5e-6       # 0.15 % over 40 C as in D.6 (DS12288: 30 typ / 50 max)
    ref_tc_ext: float = 10e-6
    div_tc_ext: float = 10e-6
    adc_inl_lsb: float = 2.0
    shunt_tc: float = 50e-6
    shunt_rise: float = 60.0

    # --- Rev A schematic values (docs/schematic-design.md) ---
    v_logic: float = 3.3              # power-board logic rail (TPS62162, fixed 3.3 V)
    # threshold source: REF35250 2.5 V feeds the CSA REF and OCP trip dividers (D-19, D-21)
    v_thr_src: float = 2.5
    thr_src_acc: float = 0.0005       # initial accuracy max, SNAS809C p5
    thr_src_tc: float = 12e-6         # TC max (-40..105 C), p5
    thr_src_ltd: float = 40e-6        # long-term stability 1000 h, p5
    thr_src_hyst: float = 70e-6       # thermal hysteresis cycle 1, p5
    thr_src_load_reg: float = 60e-6   # per mA, sourcing, max, p5
    thr_src_il_max: float = 10e-3     # recommended output current (source), p4
    thr_src_vdo: float = 0.12         # dropout at 5 mA max, p5
    thr_src_line_reg: float = 120e-6  # line regulation max, VREF >= 2.5 V, per V, p5
    thr_src_vin_test: float = 0.5     # specs hold at VIN = VREF + 0.5 V (p5 conditions)
    thr_src_cl_min: float = 0.1e-6    # stable output capacitor range, p6 (ESR <= 0.4 Ohm)
    thr_src_cl_max: float = 10e-6
    c_thr_src_out: float = 1e-6       # C53
    r_ref_top: float = 28.0e3         # CSA REF divider 2.5 V -> 0.821 V, 0.1 % (E96, D-21)
    r_ref_bot: float = 13.7e3
    r_trip_top: float = 4.99e3        # OCP threshold divider 2.5 V -> 2.322 V, 0.1 % (E96, D-21)
    r_trip_bot: float = 64.9e3
    r_blank: float = 150.0            # leading-edge blanking RC (tau = 0.15 us, D.2 chain)
    c_blank: float = 1e-9
    r_isns: float = 100.0             # INA296 OUT -> ISNS (ADC / COMP1) RC
    c_isns: float = 220e-12
    r_ovp_top: float = 100e3          # VOUT_OVP divider (external 22 V comparator + MCU COMP2)
    r_ovp_bot: float = 10e3
    r_ovthr_top: float = 4.99e3       # 22 V OVP threshold divider from VREF_TH, 0.1 % E96 (D-28)
    r_ovthr_bot: float = 20.0e3
    v_ovp_fixed: float = 22.0
    ovp_cmp_vos: float = 8e-3         # LMV7235 VOS max over temperature (SNOS532O p5-6)
    ovp_cmp_ib: float = 600e-9        # LMV7235 IB max over temperature (p5-6)
    r_vin_top: float = 16e3           # VIN_SNS divider (MCU COMP7 input-OV, feed-forward)
    r_vin_bot: float = 1e3            # 941 Ohm Thevenin into the SAR ADC
    c_vin_filt: float = 22e-9         # pin reservoir >= C_sh * 2^N (1 LSB charge-share error)
    adc_c_sh: float = 5e-12           # C_ADC typ (only value given), DS12288 Rev 6 Table 66 p139
    adc_f_clk: float = 60e6           # ADC clock, DS12288 Table 66 p138 (single ADC, range 1)
    v_adc_ref_ext: float = 2.5        # REF35250 VREF+ option via R46 (D-11, D-21)
    # VOUT_SNS buffer (D-20): OPA320 follower after R13/C21, then R_iso / C_pin at the ADC pin
    r_vsns_iso: float = 100.0
    c_vsns_pin: float = 1e-9
    f_vin_sample_max: float = 5e3     # VIN_SNS conversion rate limit (firmware), lets the 22 nF recover
    v_mcu_abs: float = 3.3            # keep MCU analog pins at or below the logic rail
    rg_on: float = 4.7                # gate resistors (spec 4.6)
    rg_off: float = 1.0               # in series with a Schottky across rg_on
    c_bst: float = 220e-9             # bootstrap capacitor (spec 4.6)
    c_vdd_ratio: float = 10.0         # ASSUMPTION: C_VDD >= 10 x C_BST rule of thumb
    r_pullup: float = 10e3
    r_por: float = 10e3               # POR_N pull-up from TPS62162 PG (D-22; was 100 k)
    c_por: float = 1e-6
    r_en_drv: float = 250e3           # UCC27282 EN internal pull-down, typ only (SNVSAQ5B p5)
    v_en_drv_on: float = 2.0          # UCC27282 EN enable threshold max (p5)
    cin_bulk_v_rated: float = 50.0    # C2 rated voltage (no surge rating used, D-25)
    c_aux_in_v_rated: float = 50.0    # C40/C41 rated voltage
    n_aux_in_cer: int = 2             # C40/C41, same 4.7 uF part as cin_cer (D-25)

    # --- LM74800-Q1 ideal diode + load disconnect (D-33), SNOSD95C ---
    lm_v_th: tuple = (1.195, 1.231, 1.267)   # V(OVR) and V(UVLOR) min/typ/max, p5
    lm_v_ovf: float = 1.13                    # V(OVF) typ, p5
    lm_v_uvlof: float = 1.132                 # V(UVLOF) typ, p5
    lm_i_hgate: tuple = (39e-6, 55e-6, 75e-6) # HGATE source current min/typ/max, p6
    lm_i_leak_max: float = 200e-9             # OV and EN/UVLO input leakage max, p5-6
    lm_i_hgate_sink_min: float = 0.168        # HGATE sink current min, V(OV) > V(OVR), p6
    lm_v_hgate_max: float = 14.5              # V(HGATE) - V(OUT) max, 5 V < V(S) < 65 V, p6
    q3_ciss_max: float = 1.0e-9               # ISC060N06NM6 Rev 2.1 p5
    q4_ciss_max: float = 8.29e-9              # PSMN4R8-100YSE (25 Jun 2021) p6
    r_ov_top: float = 100e3                   # R55
    r_ov_bot: float = 3.74e3                  # R56 (D-34)
    r_uv_top: float = 100e3                   # R57
    r_uv_bot: float = 6.34e3                  # R58
    c_dvdt: float = 100e-9                    # C63, 100 V C0G 1210 (D-35); MPN UNVERIFIED
    r_c63_iso: float = 1e3                    # R59, isolates C63 from the HGATE sink (D-34, D-35)
    c_lm_a: float = 100e-9                    # C64, A pin to GND >= 0.1 uF (SNOSD95C p4, D-35)
    # D-35 worst-case inrush: C63 low / high factors (tolerance, C0G, DC bias)
    c_dvdt_tol: float = 0.05                  # "J" code
    c_dvdt_temp: float = 0.01                 # C0G 0 +-30 ppm/K over -55..125 C
    c_dvdt_bias: float = 0.50                 # requirement (D-35): C63 taken at -50 % (C0G has no DC-bias loss)
    cin_bulk_tol: float = 0.20                # C2, assumption +-20 %
    cin_cer_tol: float = 0.10                 # C3-C8, C40/C41, "K" code
    # Q4 SOA: PSMN4R8-100YSE (25 Jun 2021) p4 Fig. 3 DC line at T_mb = 25 C, taken from the
    # PDF's vector path (straight in log-log from 2.45 V / 102 A to 100 V / 1.23 A)
    soa_dc_i10: float = 19.2                  # A at V_DS = 10 V
    soa_dc_k: float = 1.193                   # I ~ V_DS^-k
    soa_t_case: float = 75.0                  # derated linearly to 0 W at 175 C (p3 Fig. 1)
    soa_margin_min: float = 3.0               # D-35
    # U10 EN divider: LMR36015 starts only near the end of the ramp (D-34)
    r_en12_top: float = 154e3                 # R60
    r_en12_bot: float = 10e3                  # R61
    u10_v_en: tuple = (1.157, 1.231, 1.30)    # V_EN-VOUT-H, SNVSAY8D p7
    u10_v_en_hys: float = 0.11
    u10_t_ss_min: float = 3e-3                # internal soft start min, SNVSAY8D
    c_12v_total: float = 54e-6                # C44, C45, C46 nominal
    i_12v_start_load: float = 0.10            # D-35 requirement (was 0.05): +12 V static load at start
    aux12_eff_start: float = 0.80             # ASSUMPTION
    c_lm_cap: float = 220e-9                  # C1, CAP to VS
    vin_uvlo_rise: float = 20.5               # spec 2.1 input UVLO rising / falling
    vin_uvlo_fall: float = 19.5
    r53_p_rated: float = 2.5                  # BVT-I-R005 P70 (1.5 W at 100 C), Nov-2025 p3; p5 pulse curve has no R005 line (D-39)
    # --- external ADC reference (D-26): REF35250 -> R46 -> Nucleo VREF+ ---
    adc_ref_external: bool = False    # D.6 uses ref_tc_ext / div_tc_ext when True
    i_vref_adc: float = 140e-6        # per ADC, VREF+ current at 4 Msps single-ended, max (DS12288 Table 66 p139)
    n_adc_vref: int = 2               # ADC1 + ADC2
    i_vref_dac: float = 955e-6        # per 15 MSPS DAC channel, from VREF+, max (DS12288 Table 76 p159)
    n_dac_vref: int = 3               # DAC3/DAC4 thresholds for COMP1, COMP2, COMP7
    c_vref_mcu: float = 1.1e-6        # VREF+ decoupling 100 nF + 1 uF (DS12288 Figure 16 p81)
    vref_over_vdda_max: float = 0.4   # VREF+ - VDDA abs max (DS12288 Table 14 p82)
    v_ntc_top: float = 3.3            # NTC divider supply (D-26 primary: VREF_TH)
    ntc_b: float = 3435.0             # ASSUMPTION: NTC B25/85 not chosen (S-12)
    ntc_t_max: float = 125.0          # highest NTC temperature checked, C
    i_neg_check: float = -1.0         # most negative current the ADC must read (D-26 check)
    v_sns_pin_max: float = 2.4        # D-24: VOUT_SNS ceiling, fits VDDA, 3.0 V or 2.5 V VREF+
    v_sns_readable: float = 24.0      # D-24: 22 V OVP + 2 V must still read below v_sns_pin_max
    v_ih_lvc: float = 2.0             # SN74LVC2G08 V_IH min at VCC 3-3.6 V (SCES198N p5)
    r_ntc_fix: float = 10e3           # NTC divider fixed resistor, 0.1 %
    r_ntc_iso: float = 0.0            # D-27: series R from VREF_TH to each NTC divider top (0 = direct)
    c_ntc_iso: float = 0.0            # D-27: capacitor to GND at each NTC divider top
    n_ntc: int = 3                    # RT1-RT3
    v_ih_frac: float = 0.65           # ASSUMPTION: LVC V_IH as a fraction of VCC
    # --- OCP trip tolerance stack (schematic.trip_tolerance_stack) ---
    rail_tol: float = 0.04            # TPS62162 +4 % max, power-save mode (SLVSAM2E p6)
    rail_tol_lo: float = 0.035        # TPS62162 -3.5 % min, device only: line/load regulation excluded (p6 note 5)
    r_tol_precision: float = 0.001    # 0.1 % divider resistors
    cmp_vos: float = 4e-3             # TLV3201 VIO max, -40..125 C (SBOS561C p5)
    cmp_hyst: float = 1.2e-3          # TLV3201 input hysteresis typ (SBOS561C p5)
    buf_vos: float = 150e-6           # OPA320 VOS max (SBOS513F p7)
    csa_gain_err: float = 0.00015     # INA296 gain error max (SBOSA04D p5-6)
    shunt_tol: float = 0.01           # BVT-I-R005-1.0: '-1.0' = 1 % (ordering code p1, D-39)
    aux12_v: float = 12.0
    aux12_fsw: float = 2.1e6          # LMR36015FSCQRNXRQ1 (SNVSAY8D p4), D-17
    aux12_fsw_max: float = 2.35e6     # FOSC max, SNVSAY8D p8
    aux12_fsw_min: float = 1.95e6     # FOSC min, SNVSAY8D p8
    aux12_ss_span: float = 0.04       # spread spectrum +-4 %, SNVSAY8D p9
    aux12_ton_min: float = 83e-9      # tON-MIN max, SNVSAY8D p8
    aux12_v_fb: float = 1.0           # VFB 0.985 / 1 / 1.015 V, SNVSAY8D p7
    aux12_r_fb_bot: float = 10e3
    aux12_r_fb_top: float = 110e3
    aux12_L: float = 6.8e-6
    aux12_i_rated: float = 1.5        # LMR36015 rated output current (shortlist)
    aux12_ripple_frac: float = 0.30   # inductor ripple target vs rated current
    # --- firmware decisions FD-01 ... FD-06 (firmware/ARCHITECTURE.md, decisions.md D-37) ---
    i_comp1_trip: float = 6.4         # FD-01: COMP1 second OCP, above external trip max, below ISNS clip
    d_sample_on_enter: float = 0.52   # FD-02: on-time sampling above this duty
    d_sample_on_exit: float = 0.48    # FD-02: back to off-time sampling below this duty
    n_precharge_periods: int = 1      # FD-03: low-side-only bootstrap pre-charge periods at soft-start (B1)
    vin_rise_slope_max: float = 1.0   # FD-04: V/s, input-stable "not rising" (0.1 V per 100 ms)
    v_ovp_sns_disagree: float = 1.0   # FD-05: VOUT_SNS vs VOUT_OVP plausibility limit, V
    t_fw_vin_response_max: float = 400e-6  # FD-06: firmware input UV/OV response, accepted (2 VIN samples)

    notes: Dict[str, str] = field(default_factory=dict)

    def with_(self, **kw) -> "Design":
        """Return a copy with some fields replaced (swap a part)."""
        return replace(self, **kw)


def spec_rev11() -> Design:
    """The parameter set exactly as assumed in specification Rev 1.1."""
    return Design(name="spec Rev 1.1")


def primary_parts() -> Design:
    """Primary part choices (docs/parts-shortlist.md) with datasheet values.

    Every value carries its source in ``notes``.  Values the datasheets do not
    give are kept from the spec and marked ASSUMPTION.
    """
    notes = {
        "FET": "Infineon ISC060N06NM6, DS Rev 2.1 p5-6: RDS(on) 5.1/6.0 mOhm @10 V, "
               "Qg 12.4/15.5 nC, Coss 330/430 pF @30 V, Qrr 10/20 nC @100 A/us, "
               "45/90 nC @1000 A/us, VGS(th) 2.1/2.7/3.3 V",
        "rds_on_hot": "ASSUMPTION: 6.0 mOhm max x 1.5 at Tj ~100 C (read Diagram 9 p9 to confirm)",
        "qrr": "45 nC typ at 1000 A/us used (hard-switched turn-on is fast)",
        "inductor": "Coilcraft XAL1510-333, Doc 947 rev 05/04/26 p1: 33 uH +-20 %, "
                    "DCR 18.7/20.0 mOhm, Isat 16.7 A, Irms 8.6 A (20 C rise) / 12 A (40 C)",
        "shunt": "Isabellenhuette BVT-I-R005-1.0, Nov-2025 p1/p3: 5 mOhm 1 %, 2.5 W (P70), "
                 "0 +-50 ppm/K (20-60 C only); 75 ppm/K kept as envelope (D-39)",
        "csa": "TI INA296A3, SBOSA04D p5-6: 50 V/V, BW 1.1 MHz, Vos +-3/+-10 uV, "
               "gain error +-0.015 % max, swing to VS VS-0.07/VS-0.2 V",
        "comparator": "TI TLV3201, SBOS561C: tPD 40 typ / 50 max ns at 20 mV overdrive",
        "latch": "TI SN74LVC1G74, SCES794G: tpd max 5.9 ns at 3.3 V",
        "gating": "TI SN74LVC2G08, SCES198N: tpd max 4.7 ns at 3.3 V (latch gates HI/LI; "
                  "a second 2G08 ORs the active-low faults into PRE)",
        "driver": "TI UCC27282, SNVSAQ5B p6: HI/LI to output 16/30 ns; EN-to-off 1.5 us (p5) "
                  "-> EN is NOT used in the fast path",
        "trip_tol": "derived: worst-case stack of REF35250, dividers, offsets, gain and shunt "
                    "(schematic.trip_tolerance_stack, D-19); the spec assumed 3 %",
        "ref_tc_int": "STM32G474 DS12288 Rev 6 Table 20 p87: VREFINT TCoeff 30 typ / 50 max ppm/C",
    }
    chain = (
        ("Current-sense amplifier lag", -1.0, "INA296A3: tau = 1/(2 pi 1.1 MHz)"),
        ("Blanking RC", 0.15e-6, "design value, may shrink after T-09"),
        ("Comparator (TLV3201) incl. overdrive", 0.12e-6,
         "50 ns max tPD + 20 mV overdrive at 0.27 V/us (~75 ns)"),
        ("EN gate PRE_N -> EN_PWM (U14 SN74LVC2G08)", 0.005e-6,
         "4.7 ns max at 3.3 V; D-23: PRE_N gates EN_PWM directly, the latch (5.9 ns) only holds it"),
        ("Fault-OR gate OCP_N -> PRE (SN74LVC2G08)", 0.005e-6,
         "4.7 ns max at 3.3 V; Rev A schematic, OVP and POR enter the other gate"),
        ("AND gate on HI/LI (SN74LVC2G08)", 0.005e-6, "4.7 ns max at 3.3 V"),
        ("Driver HI->HO off (UCC27282)", 0.03e-6, "tDHFF 30 ns max"),
        ("FET turn-off", 0.03e-6, "gate discharge (spec value)"),
    )
    d = Design(
        name="primary parts",
        dcr=20.0e-3, isat=16.7,
        rds_on_25=6.0e-3, rds_on_hot=9.0e-3, qg=15.5e-9, qrr=45e-9, coss=430e-12,
        vgs_th_min=2.1,
        csa_bw=1.1e6, csa_vos=10e-6, csa_headroom=0.2,
        r_div_top=90.9e3, r_div_bot=10e3,   # D-24: 24 V -> 2.38 V, below 2.4 V for any VREF+
        # D-25: everything on VIN rated >= the 53.3 V TVS clamp without surge ratings
        cin_cer=CeramicCap(4.7e-6, 100, v_half=19.7,
                           part="TDK C3225X7S2A475K200AB 4.7 uF 100 V X7S 1210",
                           source="ASSUMPTION: derating kept equal to the 50 V model (conservative); "
                                  "TDK DC-bias graph not read (S-19)"),
        cin_bulk_v_rated=63.0, c_aux_in_v_rated=100.0,
        # D-26: R46 fitted, VREF+ = REF35250 2.5 V; NTCs ratiometric to it
        adc_ref_external=True, v_adc_fs=2.5, ref_tc_ext=12e-6, v_ntc_top=2.5,
        # D-27: each NTC divider top fed from VREF_TH through 1.5 kOhm, 1 uF to GND
        r_ntc_iso=1.5e3, c_ntc_iso=1e-6,
        ocp_chain=chain,
        shunt_tc=75e-6,                   # D-39: BVT 0+-50 ppm/K is 20-60 C only; 75 kept as envelope
        r_shunt_in=5e-3,                  # D-30: same part as R10
        ref_tc_int=50e-6,
        notes=notes,
    )
    from .schematic import csa_ref, trip_tolerance_stack   # lazy: schematic imports this module
    d = d.with_(v_ref_csa=csa_ref(d))                      # 0.821 V from the E96 divider (D-21)
    rel = trip_tolerance_stack(d)["rel_vs_target"]
    return d.with_(trip_tol=math.ceil(rel * 1000) / 1000)  # rounded up to 0.1 %
