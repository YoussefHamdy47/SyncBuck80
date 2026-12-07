"""Model sanity: derating, sweep envelope, refined losses, part swapping."""
import numpy as np
from pytest import approx

from syncbuck import losses, primary_parts, spec_rev11
from syncbuck.caps import ceramic_ceff, cout_eff
from syncbuck.sweep import envelope_extremes, sweep


def test_derating_is_monotonic_and_bounded():
    d = spec_rev11()
    v = np.linspace(0, 50, 51)
    c = ceramic_ceff(d.cout_cer, v)
    assert c[0] == approx(d.cout_cer.c_nom)
    assert np.all(np.diff(c) < 0)
    assert cout_eff(d, 5.0) > cout_eff(d, 20.0)


def test_envelope_extremes():
    d = spec_rev11()
    e = envelope_extremes(d)
    assert e["di_max"] == approx(1.06, abs=0.01)          # 28 -> 14 V
    assert e["ipk_max"] == approx(4.53, abs=0.01)
    assert e["t_on_min"] == approx(178.6e-9, rel=0.01)    # 28 -> 1 V
    assert e["D_real_max"] < d.d_max_fw                   # 22 -> 20 V at 4 A
    assert e["t_off_min"] > 0.3e-6
    assert e["icin_max"] == approx(2.0, abs=0.03)


def test_refined_loss_close_to_spec_table_at_full_load():
    d = spec_rev11()
    eta, ptot, _ = losses.efficiency(d, 24, 20, 4)
    spec = sum(v for k, v in losses.spec_loss_table(d).items() if k != "Snubber")
    assert ptot == approx(spec, rel=0.05)


def test_forced_ccm_light_load_has_soft_turn_on():
    d = spec_rev11()
    L = losses.loss_breakdown(d, 24, 12, 0.1)     # valley current negative
    assert float(L["Reverse recovery"]) == 0.0
    assert float(L["Coss"]) == 0.0


def test_swapping_a_part_changes_results():
    d = spec_rev11()
    d2 = d.with_(dcr=10e-3)
    assert losses.efficiency(d2, 24, 20, 4)[1] < losses.efficiency(d, 24, 20, 4)[1]


def test_primary_parts_efficiency_target():
    p = primary_parts()
    eta, _, _ = losses.efficiency(p, 24, 20, 4)
    assert eta > 0.94


def test_sweep_shapes():
    s = sweep(spec_rev11())
    assert s["eta"].shape == s["VIN"].shape
    assert np.all(s["eta"][:, :, 0] == 0)        # zero output power -> zero efficiency
