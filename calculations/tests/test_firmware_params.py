"""FD-01 ... FD-06 (decision D-37): firmware parameters in Design."""
import pytest

from syncbuck import schematic as sc


@pytest.fixture(scope="module")
def p():
    from syncbuck import primary_parts
    return primary_parts()


def test_fd01_comp1_between_external_trip_and_clip(p):
    a = sc.adc_ranges(p)["isns"]
    assert p.i_trip * (1 + p.trip_tol) < p.i_comp1_trip < a["clip_hi_shunt_hi"]


def test_fd02_sampling_hysteresis_brackets_half(p):
    assert p.d_sample_on_exit < 0.5 < p.d_sample_on_enter


def test_fd04_slope_far_below_inrush_ramp(p):
    assert p.vin_rise_slope_max * 100 < 390.0          # inrush ramp min 390 V/s (D-35)


def test_fd06_response_is_two_vin_samples(p):
    assert p.t_fw_vin_response_max >= 2 / p.f_vin_sample_max - 1e-12
