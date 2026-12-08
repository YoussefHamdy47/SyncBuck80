"""Appendix D (D.1-D.7): the spec's numbers, plus the independent re-derivations.

Tests named ``*_spec`` assert the value printed in Rev 1.1.  Tests named
``*_finding`` lock in a result of the independent check that differs from, or
adds to, the spec (see docs/calculations.md "Review findings").
"""
import numpy as np
import pytest
from pytest import approx

from syncbuck import loops as lp, review as rv
from syncbuck.caps import cin_eff


@pytest.fixture(scope="module")
def d():
    from syncbuck import spec_rev11
    return spec_rev11()


@pytest.fixture(scope="module")
def p():
    from syncbuck import primary_parts
    return primary_parts()


# ------------------------------------------------------------------ D.1
def test_d1_energy_spec(d):
    assert rv.d1_energy_spec(d) == approx(0.086, abs=0.0005)


def test_d1_vin_rise_spec(d):
    e = rv.d1_energy_spec(d)
    assert rv.d1_vin_unlimited(24, e, cin_eff(d, 24)) == approx(36.3, abs=0.05)
    assert rv.d1_vin_unlimited(28, e, cin_eff(d, 24)) == approx(39.1, abs=0.05)


def test_d1_buffer_and_drain_spec(d):
    assert rv.d1_buffer_energy(d, 24) == approx(0.031, abs=0.0005)
    assert rv.d1_buffer_energy(d, 28) == approx(0.0066, abs=0.0001)
    assert rv.d1_drain_time_bound(d, 0.086) == approx(0.144, abs=0.001)
    assert rv.d1_slew_at_ineg(d) * 1e-3 == approx(2.2, abs=0.05)          # V/ms


def test_d1_derated_energy_finding(d):
    # ceramics have more capacitance at 5 V than at 20 V: slightly more energy
    assert rv.d1_energy_derated(d) == approx(0.0873, abs=0.0005)


@pytest.mark.parametrize("v0", [24.0, 28.0])
def test_d1_simulation_with_foldback(d, v0):
    r = rv.d1_simulate(d, v0=v0, foldback=True)
    assert r.vin_peak <= d.v_fold_end + 0.01      # never above 30 V
    assert r.vin_peak < d.v_ovp_fw                 # no firmware OVP trip
    assert r.t_settle <= 0.200                     # 20 -> 5 V within 200 ms


@pytest.mark.parametrize("v0,lo,hi", [(24.0, 35.0, 36.4), (28.0, 38.0, 39.1)])
def test_d1_simulation_without_foldback(d, v0, lo, hi):
    # losses and the aux load trim a little off the lossless 36.3 / 39.1 V
    r = rv.d1_simulate(d, v0=v0, foldback=False)
    assert lo < r.vin_peak < hi
    assert r.vin_peak > d.v_ovp_hw                 # the problem C-2 fixes is real


# ------------------------------------------------------------------ D.2
def test_d2_budget_spec(d):
    assert rv.csa_tau(d) == approx(0.40e-6, abs=0.005e-6)
    assert rv.d2_total_delay(d) == approx(0.72e-6, abs=0.005e-6)
    peak, didt, trip = rv.d2_worst_peak(d)
    assert didt == approx(1.06e6, rel=0.005)
    assert trip == approx(6.18)
    assert peak == approx(7.0, abs=0.06)
    assert peak < 8.0
    assert rv.d2_amp_ramp_rate(d) == approx(0.27e6, rel=0.02)              # V/s


def test_d2_time_domain_matches_budget(d):
    peak, t = rv.d2_simulate(d)
    assert peak == approx(rv.d2_worst_peak(d)[0], abs=0.02)
    assert t == approx(rv.d2_total_delay(d), abs=0.01e-6)


def test_d2_real_enable_delay_finding(d):
    # UCC27282 datasheet: EN low -> outputs disabled takes 1.5 us (typ), not 0.05 us
    en = d.with_(ocp_chain=tuple((n, 1.5e-6 if n.startswith("Driver") else t, b)
                                 for n, t, b in d.ocp_chain))
    peak, _, _ = rv.d2_worst_peak(en)
    assert rv.d2_total_delay(en) == approx(2.17e-6, abs=0.01e-6)
    assert peak > 8.0


def test_d2_primary_parts(p):
    peak, _, _ = rv.d2_worst_peak(p)
    assert rv.d2_total_delay(p) < 0.5e-6
    assert peak < 6.7          # trip tolerance from the REF35300 stack (D-19)


# ------------------------------------------------------------------ D.3
def test_d3_ring_spec():
    dt, f = rv.d3_ring_time(1e-6, 12e-6, v_start=24, v_step=24)
    assert f == approx(46e3, rel=0.01)
    assert dt == approx(0.9e-6, abs=0.05e-6)


def test_d3_hotplug_from_zero_finding():
    dt, _ = rv.d3_ring_time(1e-6, 12e-6, v_start=0, v_step=24)
    assert dt == approx(0.81e-6, abs=0.01e-6)


def test_d3_margins_spec(d):
    static, dynamic = rv.d3_margins(d)
    assert static == approx(0.12, abs=0.01)
    assert dynamic == approx(64, abs=0.5)


# ------------------------------------------------------------------ D.4
def test_d4_table_spec():
    a = rv.d4_range(20, 1.65)
    assert (a["i_min"], a["i_max"]) == (approx(-16.5), approx(16.0))
    assert a["lsb"] == approx(8.1e-3, abs=0.05e-3)
    assert a["v_trip"] == approx(2.25)
    b = rv.d4_range(50, 0.825)
    assert b["v_trip"] == approx(2.325)
    assert b["lsb"] == approx(3.2e-3, abs=0.05e-3)


def test_d4_swing_to_trip_finding():
    # Rev 1.0 used 0.6 V of swing up to the 6 A trip (C-6 says ~0.7 V: that is the 7 A peak)
    assert rv.d4_range(20, 1.65)["swing_to_trip"] == approx(0.6)


def test_d4_worst_case_headroom_finding():
    # INA240 swing to VS is 50 mV typ but 200 mV max: range shrinks to ~9.1 A, still > 7 A
    assert rv.d4_range(50, 0.825, headroom=0.2)["i_max"] == approx(9.1)


def test_d4_offset_spec(d):
    assert rv.d4_offset_current(d) == approx(5e-3)


# ------------------------------------------------------------------ D.5
@pytest.mark.parametrize("vin,vout,rule,err", [
    (28, 14, "longer", 0.17), (24, 12, "longer", 0.14), (24, 20, "longer", 0.05),
    (24, 5, "longer", 0.06), (24, 5, "on", 0.23)])
def test_d5_table_spec(d, vin, vout, rule, err):
    assert abs(rv.d5_error_first_order(d, vin, vout, rule)) == approx(err, abs=0.006)


def test_d5_exact_uncompensated_finding(d):
    # exact first-order response: the steady-ramp approximation overstates the error
    assert abs(rv.d5_error_exact(d, 28, 14)) == approx(0.154, abs=0.002)
    # Rev 1.0 at 24 -> 5 V: the 1.04 us on-time is only 2.6 tau, so 0.23 A becomes 0.15 A
    assert abs(rv.d5_error_exact(d, 24, 5, rule="on")) == approx(0.151, abs=0.002)


def test_d5_compensated_residual_finding(d):
    vin = np.linspace(22, 28, 7)
    vout = np.linspace(1, 20, 20)
    e = np.abs(rv.d5_grid(d, vin, vout, iout=4.0, rule="longer", compensate=True))
    assert np.nanmax(e) < 0.006            # residual from the edge transient, < 6 mA
    assert np.nanmax(e) < 0.030            # inside the +-30 mA budget at 4 A


def test_d5_tau_error_spec(d):
    # "A 10 % error in tau leaves <= 17 mA at the steepest point"
    slope = (28 - 14) / d.L
    assert slope * 0.1 * rv.csa_tau(d) == approx(0.017, abs=0.001)


# ------------------------------------------------------------------ D.6
def test_d6_budget_spec(d):
    a = rv.d6_budget(d)
    assert a["divider_pct"] == approx(0.20)
    assert a["ref_pct"] == approx(0.15)
    assert a["adc_mV"] == approx(11, abs=0.5)
    assert a["rss_pct"] == approx(0.25, abs=0.005)
    b = rv.d6_budget(d, external=True)
    assert b["rss_pct"] == approx(0.09, abs=0.005)
    err, allowed = rv.d6_meets(b, 20.0)
    assert err < allowed


def test_d6_internal_marginal_finding(d):
    # the internal-reference case misses only at the top of the range, and only by ~1 mV
    a = rv.d6_budget(d)
    err20, al20 = rv.d6_meets(a, 20.0)
    err5, al5 = rv.d6_meets(a, 5.0)
    assert err20 - al20 == approx(0.0006, abs=0.0005)
    assert err5 < al5


def test_d6_shunt_spec(d):
    assert rv.d6_shunt_drift(d) == approx(0.3)


# ------------------------------------------------------------------ D.7
def test_d7_rin_spec():
    assert rv.d7_rin(22, 85) == approx(-5.7, abs=0.01)


def test_d7_ceramics_only_spec():
    f0, z0, q, pk = rv.d7_simple(1e-6, 12e-6, 30e-3)
    assert f0 == approx(46e3, rel=0.01)
    assert z0 == approx(0.29, abs=0.005)
    assert q == approx(10, abs=0.4)
    assert pk == approx(2.9, abs=0.15)


def test_d7_with_bulk_spec():
    f0, z0, _, _ = rv.d7_simple(1e-6, 232e-6)
    assert f0 == approx(10e3, rel=0.05)
    assert z0 == approx(0.07, abs=0.005)


@pytest.mark.parametrize("esr", [0.1, 0.3, 0.5])
@pytest.mark.parametrize("m", [1, 2])
def test_d7_margin_with_bulk(d, esr, m):
    pk, _ = rv.d7_peak(d, cable_m=m, esr=esr)
    margin_db = 20 * np.log10(abs(rv.d7_rin()) / pk)
    assert margin_db >= 15


def test_d7_ceramics_only_margin_finding(d):
    pk, _ = rv.d7_peak(d, bulk=False)
    assert 20 * np.log10(abs(rv.d7_rin()) / pk) < 7      # only ~2x below |Rin|


def test_d7_low_esr_is_not_unstable_finding(d):
    # with 30 mOhm/m of cable resistance even a 10 mOhm bulk capacitor keeps >= 15 dB
    pk, _ = rv.d7_peak(d, esr=0.01)
    assert 20 * np.log10(abs(rv.d7_rin()) / pk) >= 15


def test_d7_middlebrook_optimum():
    rd, zmm, n = rv.middlebrook_optimum(1e-6, 12e-6, 220e-6)
    assert rd == approx(0.082, abs=0.002)
    assert zmm == approx(0.100, abs=0.002)


# ------------------------------------------------------------------ loops (8.2)
def test_current_loop_margins(d):
    f = lp.freq_axis()
    m = lp.margins(f, lp.current_loop(d, f))
    assert m.fc == approx(10e3, rel=0.05)
    assert m.pm >= 45
    assert m.gm_db >= 6


def test_current_loop_phase_budget_spec(d):
    b = lp.phase_budget_current(d)
    assert b["digital delay 1.5 Ts"] == approx(27.0)
    assert b["amplifier pole"] == approx(1.4, abs=0.05)
    assert b["trigger compensation delay"] == approx(1.4, abs=0.05)


@pytest.mark.parametrize("r,vout", [(5.0, 12.0), (1e6, 20.0), (0.25, 1.0)])
def test_voltage_loop_margins(d, r, vout):
    f = lp.freq_axis()
    m = lp.margins(f, lp.voltage_loop(d, f, r_load=r, vout=vout))
    assert m.pm >= 45
    assert m.gm_db >= 6


def test_voltage_loop_decimation_finding(d):
    # D-32: every 4th ISR adds only the 1.5 Ts hold of I_ref, not 4 x 1.5 Ts:
    # PM ~60 deg, so finding F2 (and D-07's reason) no longer holds
    f = lp.freq_axis()
    m = lp.margins(f, lp.voltage_loop(d, f, 5.0, 12.0, decimation=4))
    assert 55 < m.pm < 65
    assert m.gm_db > 10


def test_current_loop_gain_spread_finding(d):
    # additive feed-forward does not normalise the loop gain: designed at 24 V and
    # nominal L, the loop at 28 V with L -20 % drops below 45 deg
    f = lp.freq_axis()
    m = lp.margins(f, lp.current_loop(d, f, L=d.L * 0.8, vin=28, kp_vin=24))
    assert m.pm < 45
    assert m.gm_db > 3


def test_d7_esr_upper_limit_finding(d):
    # the 15 dB margin holds up to ~1.6 Ohm of bulk ESR, not just 0.5 Ohm
    pk, _ = rv.d7_peak(d, esr=1.5)
    assert 20 * np.log10(abs(rv.d7_rin()) / pk) > 15
    pk, _ = rv.d7_peak(d, esr=2.0)
    assert 20 * np.log10(abs(rv.d7_rin()) / pk) < 15
