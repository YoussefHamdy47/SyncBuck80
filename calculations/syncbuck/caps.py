"""DC-bias-derated (effective) capacitance."""
from __future__ import annotations

import numpy as np

from .params import CeramicCap, Design


def ceramic_ceff(cap: CeramicCap, v):
    """Effective capacitance of one ceramic capacitor at DC bias v."""
    v = np.abs(np.asarray(v, dtype=float))
    return cap.c_nom / (1.0 + (v / cap.v_half) ** cap.n)


def cout_eff(d: Design, vout):
    """Total effective output capacitance at vout (polymer + derated ceramics)."""
    return d.n_cout_bulk * d.cout_bulk + d.n_cout_cer * ceramic_ceff(d.cout_cer, vout)


def cin_cer_eff(d: Design, vin):
    """Effective input ceramic capacitance at vin."""
    return d.n_cin_cer * ceramic_ceff(d.cin_cer, vin)


def cin_eff(d: Design, vin, bulk=True):
    """Total effective input capacitance at vin."""
    return cin_cer_eff(d, vin) + (d.cin_bulk if bulk else 0.0)


def stored_energy(cfun, v1, v2, n=2001):
    """Energy released when a voltage-dependent capacitor goes from v1 to v2.

    E = integral_{v2}^{v1} C(v) v dv  (exact for a nonlinear capacitor).
    """
    v = np.linspace(v2, v1, n)
    return np.trapezoid(cfun(v) * v, v)
