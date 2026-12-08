"""Time-domain simulation (syncbuck.sim) against targets and the loops.py margins."""
import numpy as np
import pytest

from syncbuck import sim
from syncbuck.params import primary_parts


@pytest.fixture(scope="module")
def d():
    return primary_parts()


@pytest.fixture(scope="module")
def res(d):
    return sim.summary(d)


@pytest.fixture(scope="module")
def chk(d):
    return sim.pm_check(d)


def test_startup_to_12v(d, res):
    tr, m = res["startup"]
    assert m.over_mv < 120                     # < 1 %
    assert m.t_settle == 0.0                   # inside 1 % when the ramp ends
    assert abs(m.ss_err_mv) < 6.2              # one VOUT_SNS LSB
    assert tr.il.max() < d.i_ref_max


@pytest.mark.parametrize("key", ["up12", "down12", "up20", "down20"])
def test_load_step(d, res, key):
    tr, m = res[key]
    assert 250 < max(m.over_mv, m.under_mv) < 600
    assert m.t_settle < 1e-3
    assert abs(m.ss_err_mv) < 6.2 and m.ripple_mv < 13
    assert tr.il.max() < d.i_ref_max           # the inner clamp never engages
    assert tr.icc.min() > d.iout_max           # nor does the CC ceiling (I_set = 4 A)
    assert tr.duty.max() < d.d_max_fw


def test_line_step_24_to_30(res):
    tr, m = res["line"]
    assert max(m.over_mv, m.under_mv) < 240    # < 2 %
    assert m.t_settle < 1e-3
    assert abs(m.ss_err_mv) < 6.2
    assert tr.vin[-1] == 30.0


def test_step_response_matches_phase_margin(chk):
    assert 60 < chk["pm"] < 70                 # one 1.5 Ts in the outer loop (D-32)
    assert 0.07 < chk["os_sim"] < 0.18         # PI zero + ~60 deg PM
    assert chk["os_sim"] == pytest.approx(chk["os_lin"], abs=0.03)
    assert chk["dip_sim"] == pytest.approx(chk["dip_lin"], rel=0.12)


def test_gain_margin_matches_loops(chk):
    # D-32: one 1.5 Ts delay in the outer loop; the sim has no ADC trigger shift
    assert chk["gm_db"] < chk["gm_nc_db"]
    assert chk["gm_sim_db"] == pytest.approx(chk["gm_nc_db"], abs=0.6)


def test_gain_margin_decimated_matches_loops(d):
    # voltage PI every 4th ISR: the I_ref hold adds 1.5 Ts, not 6 Ts (D-32)
    from syncbuck import loops as lp
    f = lp.freq_axis()
    m = lp.margins(f, lp.voltage_loop(d, f, 5.0, 12.0, decimation=4, comp_trigger=False))
    assert sim.gain_limit(d.with_(v_loop_decimation=4)) == pytest.approx(m.gm_db, abs=0.8)


def test_4a_load_held_at_cc_limit(d):
    # D-32: I_set = 4 A with a 4 A load; the inner clamp leaves recharge current
    tr = sim.load_step(d, i_set=d.iout_max)
    m = sim.metrics(tr, 12.0, sim.T_UP, sim.T_DOWN)
    assert abs(m.ss_err_mv) < 6.2              # was ~360 mV low with the clamp at I_set
    assert m.t_settle < 1e-3
    hold = (tr.t > sim.T_DOWN - 1e-3) & (tr.t < sim.T_DOWN)
    assert tr.il[hold].mean() == pytest.approx(d.iout_max, abs=0.01)
    assert d.iout_max < tr.icc.min() and tr.il.max() < d.i_ref_max


def test_cc_handover(d, res):
    tr, m_cc = res["cc_on"]
    cc = (tr.t > sim.T_CC_OFF - 1e-3) & (tr.t < sim.T_CC_OFF)
    assert tr.il[cc].mean() == pytest.approx(d.iout_max, rel=0.01)    # CC at I_set
    assert tr.vout[cc].mean() == pytest.approx(2.0 * d.iout_max, rel=0.01)
    assert m_cc.ripple_mv < 13
    _, m_cv = res["cc_off"]
    assert m_cv.over_mv < 120                  # back to CV without > 1 % overshoot
    assert abs(m_cv.ss_err_mv) < 6.2


def test_inner_clamp_below_trip(d):
    b = sim.current_limit_budget(d)
    assert b["il_avg_pk"] < d.i_ref_max + 0.1
    assert b["margin"] > 0.25                  # A, all worst cases stacked
    assert b["headroom"] >= 0.5                # recharge current at the rated load


def test_pwm_and_adc_quantisation(d):
    tr = sim.load_step(d)
    counts = tr.duty * (1 / d.fs) / d.t_pwm_res
    assert np.allclose(counts[1:], np.round(counts[1:]), atol=1e-6)
