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
    assert tr.il.max() < d.i_set_sim


@pytest.mark.parametrize("key", ["up12", "down12", "up20", "down20"])
def test_load_step(d, res, key):
    tr, m = res[key]
    assert 250 < max(m.over_mv, m.under_mv) < 600
    assert m.t_settle < 1e-3
    assert abs(m.ss_err_mv) < 6.2 and m.ripple_mv < 13
    assert tr.il.max() < d.i_set_sim           # the clamp never engages
    assert tr.duty.max() < d.d_max_fw


def test_line_step_24_to_30(res):
    tr, m = res["line"]
    assert max(m.over_mv, m.under_mv) < 240    # < 2 %
    assert m.t_settle < 1e-3
    assert abs(m.ss_err_mv) < 6.2
    assert tr.vin[-1] == 30.0


def test_step_response_matches_phase_margin(chk):
    assert 55 < chk["pm"] < 65
    assert 0.07 < chk["os_sim"] < 0.18         # PI zero + ~60 deg PM
    assert chk["os_sim"] == pytest.approx(chk["os_lin"], abs=0.03)
    assert chk["dip_sim"] == pytest.approx(chk["dip_lin"], rel=0.12)


def test_gain_margin_not_below_loops(chk):
    # loops.py counts the 1.5 Ts delay twice in the outer loop, so it is a lower bound
    assert chk["gm_db"] < chk["gm_sim_db"] < chk["gm_db"] + 6


def test_current_limit_at_load_current_blocks_recovery(d):
    tr = sim.load_step(d, i_set=d.iout_max)
    m = sim.metrics(tr, 12.0, sim.T_UP, sim.T_DOWN)
    assert m.ss_err_mv < -100                  # why i_set_sim is above iout_max


def test_pwm_and_adc_quantisation(d):
    tr = sim.load_step(d)
    counts = tr.duty * (1 / d.fs) / d.t_pwm_res
    assert np.allclose(counts[1:], np.round(counts[1:]), atol=1e-6)
