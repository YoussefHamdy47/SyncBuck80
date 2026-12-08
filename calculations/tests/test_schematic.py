"""Rev A schematic values (docs/schematic-design.md) meet their targets."""
import pytest
from pytest import approx

from syncbuck import review as rv, schematic as sc


@pytest.fixture(scope="module")
def p():
    from syncbuck import primary_parts
    return primary_parts()


def test_csa_reference(p):
    assert sc.csa_ref(p) == approx(p.v_ref_csa, rel=1e-6)          # 0.825 V


def test_ocp_threshold_e96_and_trip_current(p):
    o = sc.ocp_threshold(p)
    assert o["v_trip_target"] == approx(2.325)
    assert sc.e_nearest(o["r_bot_exact"]) == p.r_trip_bot           # 23.7 k is nearest E96
    assert o["i_trip"] == approx(p.i_trip, rel=0.01)                # 5.98 A
    assert o["v_trip"] < p.v_logic - p.csa_headroom                  # reachable by the CSA


def test_blanking_matches_d2_chain(p):
    assert sc.blanking_tau(p) == approx(sc.blanking_chain_value(p))
    assert sc.blanking_tau(p) == approx(0.15e-6)


def test_isns_rc_small_vs_csa_lag(p):
    assert sc.isns_tau(p) <= 0.2 * rv.csa_tau(p)


def test_ocp_peak_with_fault_or_gate(p):
    assert rv.d2_total_delay(p) == approx(0.491e-6, abs=0.002e-6)
    assert sc.ocp_peak_revA(p) == approx(6.70, abs=0.01)
    assert sc.ocp_peak_revA(p) < p.isat
    assert sc.ocp_peak_revA(p) < 8.0                                 # spec saturation requirement


def test_fixed_ovp(p):
    o = sc.ovp_fixed(p)
    assert o["v_trip"] == approx(p.v_ovp_fixed, rel=0.005)          # 22 V
    assert o["v_pin_at_max_setpoint"] < o["v_thr"]                   # tracking range below it
    assert p.v_ovp_fixed * o["ratio"] < p.v_logic


def test_vin_sense_range(p):
    v = sc.vin_sense(p)
    assert v["v_at_hw_trip"] < 0.9 * p.v_logic                       # 32 V trip inside ADC range
    assert v["v_at_tvs_clamp"] <= p.v_mcu_abs                        # no injection at TVS clamp
    assert v["f_pole"] > 10e3                                        # fast enough for feed-forward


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


def test_ntc_midscale_at_25c(p):
    assert sc.ntc_divider(p, 10e3) == approx(p.v_logic / 2)


def test_e_nearest():
    assert sc.e_nearest(23846) == 23700
    assert sc.e_nearest(2.64, sc.E24) == approx(2.7)
