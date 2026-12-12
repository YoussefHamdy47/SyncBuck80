"""Every row of specification Appendix A, reproduced from the Rev 1.1 parameter set.

Tolerances follow the rounding printed in the spec (e.g. "1.06 A" -> +-0.005 A).
"""
import numpy as np
import pytest
from pytest import approx

from syncbuck import losses, powerstage as ps, review as rv
from syncbuck.caps import cin_cer_eff, cin_eff, cout_eff


@pytest.fixture(scope="module")
def d():
    from syncbuck import spec_rev11
    return spec_rev11()


def test_effective_capacitances_match_spec(d):
    # 460 uF effective output at 20 V; ~12 uF of input ceramics at 24 V; 232 uF total
    assert cout_eff(d, 20.0) == approx(460e-6, rel=1e-3)
    assert cin_cer_eff(d, 24.0) == approx(12e-6, rel=0.01)
    assert cin_eff(d, 24.0) == approx(232e-6, rel=0.005)


def test_max_duty(d):
    assert ps.duty_ideal(22, 20) == approx(0.91, abs=0.005)


def test_min_duty_and_on_time(d):
    assert ps.duty_ideal(28, 1) == approx(0.036, abs=0.0005)
    assert ps.on_time(d, 28, 1) == approx(180e-9, abs=3e-9)
    assert ps.off_time(d, 22, 20) == approx(0.45e-6, abs=0.01e-6)


def test_inductance(d):
    assert ps.l_required(d) == approx(29e-6, abs=0.5e-6)
    assert d.L == 33e-6


def test_worst_ripple_and_peak(d):
    assert ps.ripple_current(d, 28, 14) == approx(1.06, abs=0.005)
    assert ps.peak_current(d, 28, 14, 4) == approx(4.53, abs=0.005)
    # section 4.2 table
    assert ps.ripple_current(d, 24, 20) == approx(0.51, abs=0.006)
    assert ps.peak_current(d, 24, 20, 4) == approx(4.25, abs=0.005)
    assert ps.ripple_current(d, 22, 20) == approx(0.28, abs=0.005)
    assert ps.peak_current(d, 22, 20, 4) == approx(4.14, abs=0.005)


def _spec_esr(d):
    """The spec's Appendix A numbers assume 15 mOhm per polymer; the fitted KEMET
    A785MN227M1VLAS023 has 23 mOhm (H1, A785 data sheet p7)."""
    import dataclasses
    return dataclasses.replace(d, cout_bulk_esr=15e-3)


def test_output_ripple(d):
    dvc, dvesr = ps.output_ripple(_spec_esr(d), 28, 14, C=460e-6)
    assert dvc == approx(1.4e-3, abs=0.05e-3)
    assert dvesr == approx(8e-3, abs=0.1e-3)
    assert ps.output_ripple(d, 28, 14, C=460e-6)[1] == approx(12.2e-3, abs=0.1e-3)   # 23 mOhm part


def test_lc_pole_and_esr_zero(d):
    assert ps.lc_pole(d, C=460e-6) == approx(1.3e3, abs=20)
    assert ps.esr_zero(_spec_esr(d)) == approx(48e3, abs=0.5e3)
    assert ps.esr_zero(d) == approx(31.5e3, abs=0.5e3)                                # 23 mOhm part


def test_load_step(d):
    assert ps.load_step_deviation(d, 2.5, C=460e-6) == approx(0.43, abs=0.005)


def test_stored_energy(d):
    assert ps.output_energy(d, 20.0, C=460e-6) == approx(92e-3, rel=1e-3)


def test_input_cap_rms_and_ripple(d):
    assert ps.cin_rms(4.0, 0.5) == approx(2.0)
    assert ps.input_ripple(d, 4.0, 0.5, C=12e-6) == approx(0.42, abs=0.005)


def test_ringing(d):
    assert ps.ring_frequency(d) == approx(145e6, rel=0.01)
    assert ps.ring_z0(d) == approx(2.7, abs=0.05)
    assert ps.ring_overshoot(d, 4.0) == approx(11.0, abs=0.1)


def test_snubber_loss(d):
    assert ps.snubber_loss(d, 24.0) == approx(0.14, abs=0.005)


def test_bootstrap(d):
    assert ps.bootstrap_cmin(d) == approx(8e-9, abs=0.3e-9)


def test_short_circuit_didt(d):
    assert ps.short_di_dt(d, 24.0) == approx(0.73e6, rel=0.01)


def test_delay_phase(d):
    assert ps.delay_phase_deg(10e3, 1.5 / d.fs) == approx(27.0)


def test_voltage_plant_pole(d):
    assert 1 / (2 * np.pi * 5.0 * 460e-6) == approx(69, abs=0.5)


def test_total_loss_and_efficiency(d):
    t = losses.spec_loss_table(d)
    no_snub = sum(v for k, v in t.items() if k != "Snubber")
    assert no_snub == approx(2.1, abs=0.02)
    assert sum(t.values()) == approx(2.2, abs=0.03)
    assert 80 / (80 + sum(t.values())) == approx(0.97, abs=0.005)


def test_loss_table_rows(d):
    t = losses.spec_loss_table(d)
    printed = {"HS conduction": 0.13, "LS conduction": 0.03, "HS switching overlap": 0.29,
               "Coss": 0.05, "Body diode": 0.05, "Reverse recovery": 0.12, "Gate drive": 0.10,
               "Inductor DCR": 0.32, "Inductor core + AC": 0.15, "Shunt": 0.08,
               "Input cap ESR": 0.01, "Reverse-polarity FET": 0.07, "PCB copper": 0.10,
               "Auxiliary": 0.60, "Snubber": 0.14}
    for k, v in printed.items():
        assert t[k] == approx(v, abs=0.006), k


def test_full_load_input_current(d):
    assert ps.input_current_full_load(d) == approx(3.9, abs=0.05)


def test_energy_returned(d):
    assert rv.d1_energy_spec(d) == approx(86e-3, abs=0.5e-3)


def test_vin_after_unlimited_return(d):
    e = rv.d1_energy_spec(d)
    assert rv.d1_vin_unlimited(24, e, 232e-6) == approx(36.3, abs=0.05)
    assert rv.d1_vin_unlimited(28, e, 232e-6) == approx(39.1, abs=0.05)


def test_ocp_budget(d):
    assert rv.d2_total_delay(d) == approx(0.72e-6, abs=0.005e-6)
    assert rv.d2_worst_peak(d)[0] == approx(7.0, abs=0.06)


def test_current_sense_range(d):
    r = rv.d4_range(50, 0.825)
    assert r["i_min"] == approx(-3.3)
    assert r["i_max"] == approx(9.7)
    assert r["lsb"] == approx(3.2e-3, abs=0.05e-3)


def test_sampling_error_without_compensation(d):
    # spec's printed worst case: 24 -> 5 V sampled mid on-time (Rev 1.0 rule)
    assert abs(rv.d5_error_first_order(d, 24, 5, rule="on")) == approx(0.23, abs=0.005)


def test_feedback_filter_pole(d):
    ratio, rth, fp = ps.feedback_divider(d)
    assert rth == approx(8.5e3, abs=0.05e3)
    assert fp == approx(18.5e3, abs=0.1e3)
    assert ratio * 20 == approx(3.03, abs=0.005)


def test_converter_input_resistance(d):
    assert ps.converter_input_resistance(22, 85) == approx(-5.7, abs=0.01)
