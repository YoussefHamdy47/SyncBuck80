"""Layout-plan numbers (calculations/syncbuck/layout.py, docs/layout-plan.md)."""
import pytest

from syncbuck import layout as L
from syncbuck.params import primary_parts


@pytest.fixture(scope="module")
def d():
    return primary_parts()


def test_ipc2221_reference_points():
    # 1 oz outer, 10 K: 1 A needs about 0.30 mm (IPC-2221 chart 10 mil is 0.8 A at 10 K)
    assert L.width_mm(1.0) == pytest.approx(0.30, abs=0.03)
    assert L.width_mm(4.0, oz=2.0) == pytest.approx(L.width_mm(4.0) / 2)
    assert L.width_mm(4.0, outer=False) > 2.5 * L.width_mm(4.0)


def test_currents(d):
    c = L.currents(d)
    assert c.i_peak == pytest.approx(6.65, abs=0.01)            # D.2
    assert 4.0 < c.i_l_rms < 4.05
    assert c.i_hs_rms < c.i_l_rms and c.i_ls_rms < c.i_l_rms
    assert c.i_in == pytest.approx(3.73, abs=0.01)                # D-30 full-load input
    assert c.i_cin_rms == pytest.approx(2.01, abs=0.02)


def test_vias(d):
    assert 0.7 < L.via_current() < 0.8                            # 0.3 mm drill, 20 um
    for _, (_, w_o, w_i, n) in L.copper_table(d).items():
        assert n >= 7 and w_i > w_o


def test_thermal(d):
    t = L.thermal(d)
    for q in ("Q1", "Q2", "Q3", "Q4"):
        assert t[q][3] < L.TJ_MAX - 25                            # >= 25 K margin to the design limit
    assert t["Q1"][0] == max(t[q][0] for q in ("Q1", "Q2", "Q3", "Q4"))
    assert t["L1"][1] < 20.0


def test_two_oz_halves_copper_loss(d):
    p1, p2 = L.oz_compare(d)
    assert p2 == pytest.approx(p1 / 2) and p1 < d.p_pcb * 2
