"""Rev A schematic values (docs/schematic-design.md) meet their targets."""
import pytest
from pytest import approx

from syncbuck import review as rv, schematic as sc


@pytest.fixture(scope="module")
def p():
    from syncbuck import primary_parts
    return primary_parts()


def test_csa_reference(p):
    assert sc.csa_ref(p) == approx(0.825, abs=0.005)                # 0.821 V from REF35250 (D-21)
    assert p.v_ref_csa == approx(sc.csa_ref(p))                      # D.4 uses the real value


def test_reference_source_limits(p):
    r = sc.thr_src_load(p)
    assert sc.thr_src_parts(p)["dividers"] == approx(196e-6, rel=0.01)  # three dividers (D-28)
    assert r["i_load"] == approx(3.96e-3, rel=0.01)                  # + VREF+ ADC/DAC + NTCs (D-26, D-27)
    assert r["il_margin"] > 2                                        # vs 10 mA (SNAS809C p4)
    assert r["cl_ok"]                                                # 1 uF in 0.1-10 uF (p6)
    assert r["vin_headroom"] > p.thr_src_vin_test                    # +3V3A min - 2.5 V - VDO > 0.5 V (D-21)
    assert sc.thr_src_line(p) < 60e-6                                # line reg vs the p5 test point
    assert sc.thr_src_tol(p) == approx(0.0014, abs=0.0001)          # + 232 ppm load reg at 3.86 mA (D-27)


def test_ocp_threshold_e96_and_trip_current(p):
    o = sc.ocp_threshold(p)
    assert sc.e_nearest(o["r_bot_exact"]) == p.r_trip_bot           # 64.9 k is nearest E96
    assert o["i_trip"] == approx(p.i_trip, rel=0.001)               # 6.00 A
    assert o["v_trip"] < p.v_logic - p.csa_headroom                  # reachable by the CSA


def test_blanking_matches_d2_chain(p):
    assert sc.blanking_tau(p) == approx(sc.blanking_chain_value(p))
    assert sc.blanking_tau(p) == approx(0.15e-6)


def test_isns_rc_small_vs_csa_lag(p):
    assert sc.isns_tau(p) <= 0.2 * rv.csa_tau(p)


def test_ocp_peak_with_fault_or_gate(p):
    assert rv.d2_total_delay(p) == approx(0.491e-6, abs=0.002e-6)
    assert sc.ocp_peak_revA(p) == approx(6.65, abs=0.01)            # trip_tol 2.1 % (D-19)
    assert sc.ocp_peak_revA(p) < p.isat
    assert sc.ocp_peak_revA(p) < 8.0                                 # spec saturation requirement


def test_fixed_ovp(p):
    o = sc.ovp_fixed(p)
    assert o["v_trip"] == approx(p.v_ovp_fixed, rel=0.005)          # 22 V
    assert o["v_pin_at_max_setpoint"] < o["v_thr"]                   # tracking range below it
    assert p.v_ovp_fixed * o["ratio"] < p.v_logic


def test_ovp_tolerance_d28(p):
    t = sc.ovp_tolerance(p)
    assert t["rel"] == approx(0.0103, abs=0.0002)                    # was > 4 % from +3V3A
    assert t["v_min"] > p.vout_max + 1.0                             # above the 21 V tracking limit
    assert t["v_max"] < p.v_adc_fs / (p.r_div_bot / (p.r_div_top + p.r_div_bot))  # VOUT_SNS still reads it
    assert sc.ntc_isolation(p)["i_startup"] == approx(9.24e-3, rel=0.01)


def test_trip_tolerance_stack(p):
    t = sc.trip_tolerance_stack(p)
    assert t["i_max"] == approx(6.12, abs=0.01)
    assert t["parts"]["shunt"] > 0.5 * t["rel"]                     # the shunt now dominates
    assert t["parts"]["reference"] < 0.002
    assert p.trip_tol == approx(0.021)                               # derived, rounded up
    assert p.i_trip * (1 + p.trip_tol) >= t["i_max"]                 # D.2 budget covers it
    assert sc.ocp_peak_tolerance(p) == approx(6.65, abs=0.01)
    assert sc.ocp_peak_tolerance(p) < 8.0


def test_vin_adc_source(p):
    v = sc.vin_sense(p)
    a = sc.vin_adc(p)
    assert v["r_th"] == approx(941, abs=1)
    assert a["charge_share_lsb"] < 1.0                               # 22 nF reservoir
    assert a["dc_error_lsb"] < 0.5
    assert a["recovers"]                                             # 5 tau < 1 / 5 kHz
    assert v["vin_fs_ext_ref"] == approx(42.5)                       # 2.5 V VREF+ option full scale
    assert v["vin_fs_ext_ref"] > p.v_ovp_hw                          # COMP7 trip still in range
    assert v["v_at_tvs_clamp"] > p.v_adc_ref_ext                     # clips at 53.3 V ...
    assert v["v_at_tvs_clamp"] <= p.v_mcu_abs                        # ... but the pin is safe


def test_por_needs_pg_for_slow_ramps(p):
    assert sc.por_rc_only_max_ramp(p) == approx(28.1e-3, rel=0.01)
    assert sc.por_rc_only_frac(p, 100e-3) > p.v_ih_frac              # RC alone would fail


def test_aux12_2mhz_variant(p):
    a = sc.aux12(p)
    assert a["harmonic_nominal"] == approx(10.5)
    assert sc.harmonic_clearance(*a["band_nominal"], p.fs) == approx(16e3)
    assert sc.harmonic_clearance(*a["band_worst"], p.fs) < 0          # tolerance can hit one
    assert a["t_on_at_clamp"] > p.aux12_ton_min                      # 92 ns > 83 ns at 53.3 V
    assert a["l_target"] == approx(7.26e-6, rel=0.01)


def test_vin_sense_range(p):
    v = sc.vin_sense(p)
    assert v["v_at_hw_trip"] < 0.9 * p.v_logic                       # 32 V trip inside ADC range
    assert v["v_at_tvs_clamp"] <= p.v_mcu_abs                        # no injection at TVS clamp
    assert v["f_pole"] > p.f_vin_sample_max                          # 7.7 kHz, tau 21 us (input events are ms)


def test_bootstrap_and_vdd(p):
    b = sc.bootstrap(p)
    assert b["c_min"] == approx(6.7e-9, rel=0.01)
    assert b["margin"] > 10
    assert b["droop"] < 0.2                                          # V per cycle at D max
    assert b["c_vdd_min"] == approx(2.2e-6)


def test_snubber_resistor(p):
    assert sc.snubber_r(p) == approx(2.64, abs=0.01)
    assert sc.e_nearest(sc.snubber_r(p), sc.E24) == approx(2.7)


def test_por_delay(p):
    assert 5e-3 < sc.por_delay(p) < 20e-3


def test_aux12(p):
    a = sc.aux12(p)
    assert a["vout"] == approx(p.aux12_v)
    assert a["r_fb_top_exact"] == approx(p.aux12_r_fb_top)
    assert 0.2 * p.aux12_i_rated < a["ripple"] < 0.4 * p.aux12_i_rated


def test_ntc_at_25c(p):
    v = sc.ntc_divider(p, 10e3)                                       # ratiometric to VREF_TH
    assert v == approx(p.v_ntc_top * 10e3 / (20e3 + p.r_ntc_iso))     # 1.16 V with R_iso (D-27)


def test_ntc_isolation_d27(p):
    n = sc.ntc_isolation(p)
    assert n["f_corner"] == approx(106, abs=1)                       # 1.5 k / 1 uF
    assert n["frac_at_fs"] < 1e-3                                    # wiring noise at 200 kHz: < -60 dB
    assert n["i_startup"] < p.thr_src_il_max                         # 3 x 1 uF charging: 8.2 mA < 10 mA
    assert n["r_thev_cold"] < 10e3                                   # NTC ADC rule R_AIN <= 10 k holds
    assert sc.thr_src_parts(p)["ntc"] == approx(0.62e-3, rel=0.01)   # was 0.71 mA direct


def test_e_nearest():
    assert sc.e_nearest(23846) == 23700
    assert sc.e_nearest(2.64, sc.E24) == approx(2.7)


def test_adc_table67_lookup():
    assert sc.adc_min_cycles(941) == 24.5                            # VIN_SNS without its 22 nF
    assert sc.adc_min_cycles(8.6e3) == 247.5                         # unbuffered VOUT_SNS
    assert sc.adc_min_cycles(100, fast=False) == 6.5


def test_vout_sns_buffer_s14(p):
    v = sc.vout_adc(p)
    assert v["unbuffered"]["dc_error_lsb"] > 30                      # S-14 as found
    assert v["t_conv_unbuffered"] > 0.8 * v["t_period"]              # 247.5 cycles eat the 5 us period
    b = v["buffered"]
    assert b["dc_error_lsb"] < 0.5                                   # buffer supplies the charge
    assert v["cycles_buffered"] <= 24.5                              # settles within 24.5 cycles
    assert v["f_pole_iso"] > 50 * v["f_pole_div"]                    # adds no loop pole
    assert v["f_pole_div"] == approx(17.5e3, rel=0.01)               # 90.9 k / 10 k + 100 Ohm, 1 nF (D-24)


def test_por_node_with_driver_en_pulldown(p):
    lo = sc.por_node(p, p.v_logic * (1 - p.rail_tol_lo))
    assert lo["margin_en"] > 0.5                                     # > 2.0 V EN threshold
    assert lo["margin_lvc"] > 0.5                                    # > 2.0 V LVC V_IH
    weak = sc.por_node(p.with_(r_en_drv=0.5 * p.r_en_drv), p.v_logic * (1 - p.rail_tol_lo))
    assert weak["margin_en"] > 0.5                                   # R_EN has no min: halve it
    old = sc.por_node(p.with_(r_por=100e3, c_por=100e-9, r_en_drv=0.5 * p.r_en_drv),
                      p.v_logic * (1 - p.rail_tol_lo))
    assert old["margin_en"] < 0                                      # the 100 k pull-up failed (D-22)


def test_vout_sns_rescale_d24(p):
    from syncbuck import powerstage as ps
    ratio, _, _ = ps.feedback_divider(p)
    assert p.v_sns_readable * ratio < p.v_sns_pin_max                # 24 V -> 2.38 V < 2.4 V
    assert p.v_sns_pin_max < 2.5                                     # fits a 2.5 V VREF+ too
    assert sc.ovp_fixed(p)["v_pin_at_max_setpoint"] < sc.ovp_fixed(p)["v_thr"]  # OVP divider separate


@pytest.mark.parametrize("r,vout", [(5.0, 12.0), (1e6, 20.0), (0.25, 1.0)])
def test_voltage_loop_after_rescale(p, r, vout):
    from syncbuck import loops as lp
    f = lp.freq_axis()
    m = lp.margins(f, lp.voltage_loop(p, f, r_load=r, vout=vout))
    assert m.pm >= 45
    assert m.gm_db >= 6


def test_lm74800_d33(p):
    r = sc.lm74800(p)
    assert p.v_ovp_hw < r["ov_lo"]                                          # D-34: above the 32 V firmware trip
    assert p.v_fold_end < r["ov_lo"] and r["ov_hi"] < p.v_tvs_br_min          # energy return never trips it; below the TVS
    assert p.vin_max < r["ov_fall"] < r["ov_lo"]                            # hysteresis, reconnects above 28 V
    assert r["uv"] == pytest.approx(p.vin_uvlo_rise, abs=0.3)
    assert r["uv_hi"] < p.vin_min                                          # always on at 22 V
    assert r["uv_fall"] < p.vin_uvlo_fall                                  # firmware UVLO acts first
    assert r["p_r53_margin"] > 100                                         # R53 inside its 2.5 W rating
    assert r["i_inrush_max"] <= 0.5 and r["t_ramp_max"] < 0.1               # D-35: under 100 ms, DC SOA line is conservative
    assert r["leak_ratio"] > 50                                            # ladder current vs 200 nA leakage


def test_q4_soa_d35(p):
    s = sc.q4_start_soa(p)
    assert p.soa_margin_min == 3.0 and p.i_12v_start_load >= 0.1 and p.c_dvdt_bias >= 0.5
    assert sc.q4_soa_limit(p, 32.5) == pytest.approx(3.14, rel=0.01)       # PSMN4R8-100YSE DC, 75 C
    assert s["vin"] == pytest.approx(sc.lm74800(p)["ov_lo"])               # start at the lowest OV cut-off
    assert s["vin"] > 32.5
    assert s["margins"]["start"] >= p.soa_margin_min
    assert s["margins"]["aux"] >= p.soa_margin_min
    sw = sc.q4_soa_sweep(p)
    assert sw["margin"] >= p.soa_margin_min and sw["vin_hi"] == pytest.approx(s["vin"])
    assert sc.q4_start_soa(p.with_(c_dvdt=33e-9))["margin"] < p.soa_margin_min   # a faster ramp fails 3x


def test_lm74800_turnoff_and_caps_d35(p):
    t = sc.q4_turnoff(p)
    assert t["i_r59"] < p.lm_i_hgate_sink_min / 3                          # R59 takes < 1/3 of the HGATE sink
    assert p.c_lm_cap >= max(t["c_vcap_min"], 100e-9)                      # C1 >= 10 x (Ciss3 + Ciss4), p23
    assert p.c_lm_a >= 100e-9                                              # C64 on the A pin, p4
    en = sc.u10_en(p)
    assert 18.0 < en["on_lo"] and en["on_hi"] < p.vin_min                  # starts late, always at 22 V
    assert en["v_en_max"] < p.vin_min


def test_inrush_scales_with_slew(p):
    a, b = sc.inrush(p, 1e3), sc.inrush(p, 2e3)
    assert b["i_peak"] == pytest.approx(2 * a["i_peak"])            # I = C dV/dt
    assert b["i2t"] == pytest.approx(2 * a["i2t"], rel=1e-6)        # I^2 t = slew * int C^2 dv
    assert a["e_r53"] == pytest.approx(a["i2t"] * p.r_shunt_in)
    assert p.cin_bulk < a["c_max"] < p.cin_bulk + 50e-6


def test_vin_ratings_d25(p):
    r = sc.input_ratings(p)
    assert r["min_margin"] > 0                                       # all >= 53.3 V clamp, no surge rating


def test_d7_middlebrook_primary_d25(p):
    import numpy as np
    from syncbuck.params import CeramicCap
    pk, _ = rv.d7_peak(p)
    assert 20 * np.log10(abs(rv.d7_rin()) / pk) >= 15
    half = p.with_(cin_cer=CeramicCap(4.7e-6, 100, v_half=p.cin_cer.v_half / 2))
    pk, _ = rv.d7_peak(half)                                         # ceramics at about half the model
    assert 20 * np.log10(abs(rv.d7_rin()) / pk) >= 15


def test_adc_ranges_at_2v5_d26(p):
    a = sc.adc_ranges(p)
    assert p.v_adc_fs == 2.5 and p.adc_ref_external
    assert a["isns"]["v_at_peak"] < p.v_adc_fs                       # 6.65 A -> 2.48 V (nominal shunt)
    assert a["isns"]["clip_hi"] == approx(6.71, abs=0.01)
    assert a["isns"]["clip_hi_shunt_hi"] < a["isns"]["i_peak"]       # +1.45 % shunt clips the fault peak
    assert 0 < a["isns"]["v_at_neg"] < p.v_adc_fs                    # -1 A -> 0.57 V
    assert a["vout_sns"]["clip"] == approx(25.2, abs=0.05)
    assert a["vout_ovp"]["clip"] == approx(27.5)
    assert a["vin_sns"]["clip"] == approx(42.5)
    assert a["vin_sns"]["v_at_hw_trip"] < p.v_adc_fs
    assert a["ntc"]["ratiometric"] and a["ntc"]["v_at_tmax"] < p.v_adc_fs


def test_vref_drive_d26(p):
    v = sc.vref_drive(p)
    assert v["c_ok"]                                                 # 1 uF + 1.1 uF in 0.1-10 uF
    assert v["i_load"] < p.thr_src_il_max                            # 3.95 mA < 10 mA
    assert v["i_load"] < 5e-3                                        # inside the 5 mA dropout spec
    assert v["headroom"] > p.thr_src_vin_test


def test_d6_external_reference_d26(p):
    b = rv.d6_budget(p)
    for v in (1.0, 5.0, 20.0):
        err, allowed = rv.d6_meets(b, v)
        assert err < allowed


def test_input_current_sense_d30(p):
    s = sc.iin_sense(p)
    assert s["v_zero"] == approx(0.821, abs=0.001)
    assert s["volts_per_amp"] == approx(0.25)
    assert s["clip_lo"] == approx(-3.29, abs=0.01)
    assert s["clip_hi"] == approx(6.72, abs=0.01)
    assert s["at_vin_min"]["i_in"] > s["at_vin_max"]["i_in"] > 0
    assert s["at_vin_min"]["v_pin"] < p.v_adc_fs
    assert s["margin"] > 1.5
    assert s["at_vin_min"]["p_in"] < p.p_in_worst                    # D.7 uses 85 W
    assert sc.vref_drive(p)["i_load"] == approx(3.96e-3, rel=0.01)   # D-30 adds no REF35250 load


def test_input_shunt_middlebrook_d30(p):
    m = sc.input_shunt_middlebrook(p)
    assert m["with"]["peak"] < m["without"]["peak"]                  # series R only damps
    assert m["with"]["margin_db"] >= 15


def test_efficiency_error_budget_d30(p):
    raw, cal = sc.eta_error(p), sc.eta_error(p, calibrated=True)
    assert cal["rss"] < raw["rss"] < raw["worst"]
    assert raw["parts"]["i_in"] > p.shunt_tol
    assert cal["rss"] < 0.02
