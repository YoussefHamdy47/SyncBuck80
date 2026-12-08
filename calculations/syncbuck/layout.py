"""Layout numbers for docs/layout-plan.md (Phase 3a): currents, copper, vias, thermal.

Conductor sizing uses the IPC-2221 curve fit I = k dT^0.44 A^0.725 (A in mil^2;
k = 0.048 outer, 0.024 inner). It is the conservative older chart; IPC-2152 gives
wider currents for the same copper on a board with planes, so these widths are upper
bounds. Via barrels are treated as inner conductors with area pi * drill * plating.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .losses import loss_breakdown
from .params import Design
from .powerstage import cin_rms, duty_real, inductor_rms, ripple_current
from .review import d2_worst_peak

MIL = 0.0254                      # mm
OZ_MIL = 1.378                    # 1 oz/ft^2 copper = 35 um = 1.378 mil

# Thermal data from docs/datasheets (single points; see thermal())
RTH_JA_ISC060 = 50.0              # K/W, 6 cm^2 70 um one-layer drain copper, ISC060N06NM6 Rev 2.1 p4 Table 3
RTH_JC_ISC060 = 3.0               # K/W max, junction-case bottom, same table
AREA_ISC060 = 6.0                 # cm^2 for RTH_JA_ISC060
RTH_JA_PSMN = 42.0                # K/W, 25.4 mm square 70 um on FR4, PSMN4R8-100YSE p5 Table 6 / Fig. 6
AREA_PSMN = 2.54 ** 2             # cm^2 for RTH_JA_PSMN
R_Q4_MAX = 4.8e-3                 # Ohm, PSMN4R8-100YSE R_DS(on) max at 25 C (p1)
Q4_HOT = 2.0                      # R_DS(on) hot factor: ASSUMPTION (UNVERIFIED, not read from the p7 curve)
I_L1_20C = 8.6                    # A for 20 C rise, XAL1510-333, Coilcraft doc 947 p1 (shortlist)

# Design assumptions for the layout (stated in layout-plan.md)
T_AMB = 40.0                      # C, open bench with margin over the 25 C acceptance test (ASSUMPTION)
TJ_MAX = 125.0                    # C, design limit (below the 175 C ratings)


def width_mm(i, dt=10.0, oz=1.0, outer=True):
    """IPC-2221 trace width (mm) for current i (A) at rise dt (K)."""
    k = 0.048 if outer else 0.024
    area = (i / (k * dt ** 0.44)) ** (1 / 0.725)              # mil^2
    return area / (oz * OZ_MIL) * MIL


def via_current(drill=0.3, plating=0.020, dt=10.0):
    """Current (A) per via barrel at rise dt, as an IPC-2221 inner conductor."""
    area = math.pi * drill * plating / MIL ** 2                # mil^2
    return 0.024 * dt ** 0.44 * area ** 0.725


def vias_for(i, drill=0.3, plating=0.020, dt=10.0, minimum=2):
    return max(minimum, math.ceil(i / via_current(drill, plating, dt)))


def copper_mohm_per_square(oz=1.0, t=25.0):
    """Sheet resistance of copper in mOhm/square at temperature t."""
    rho = 1.72e-8 * (1 + 0.00393 * (t - 20.0))
    return rho / (oz * 35e-6) * 1e3


@dataclass
class Currents:
    i_peak: float          # D.2 worst-case peak (A)
    i_l_rms: float         # inductor / SW / output path
    i_hs_rms: float        # Q1
    i_ls_rms: float        # Q2
    i_cin_rms: float       # input ceramics C3-C8
    i_in: float            # input path J1-F1-Q3-Q4-R53 (DC)


def currents(d: Design, n=41) -> Currents:
    """Worst case of each RMS current over Vin 22-28 V, Vout 1-20 V at iout_max."""
    vin, vout = np.meshgrid(np.array([d.vin_min, d.vin_nom, d.vin_max]),
                            np.linspace(d.vout_min, d.vout_max, n))
    i = d.iout_max
    D = np.clip(duty_real(d, vin, vout, i), 0, 1)
    di = ripple_current(d, vin, vout)
    irms = inductor_rms(d, vin, vout, i)
    p = loss_breakdown(d, d.vin_min, d.vout_max, i)
    i_in = float((d.vout_max * i + sum(p.values())) / d.vin_min)
    return Currents(i_peak=float(d2_worst_peak(d)[0]), i_l_rms=float(irms.max()),
                    i_hs_rms=float(np.sqrt(D * irms ** 2).max()),
                    i_ls_rms=float(np.sqrt((1 - D) * irms ** 2).max()),
                    i_cin_rms=float(cin_rms(i, D, di).max()), i_in=i_in)


def copper_table(d: Design, oz_outer=1.0, oz_inner=1.0):
    """{path: (current, outer width mm, inner width mm, vias)}.

    Each path is sized for its RMS current at 10 K and for the D.2 peak treated as DC at
    20 K (the trip holds it below 6.65 A for at most one cycle; treating it as DC covers
    a stuck CC limit at 6.13 A). The wider result is kept.
    """
    c = currents(d)
    paths = {"SW / L1 / R10 / VOUT (J2)": c.i_l_rms, "VIN at Q1 drain": c.i_hs_rms,
             "Q2 source / PGND": c.i_ls_rms, "Input J1-F1-Q3-Q4-R53-VIN": c.i_in}
    out = {}
    for name, irms in paths.items():
        ipk = c.i_peak if name != "Input J1-F1-Q3-Q4-R53-VIN" else max(irms, 6.3)  # F1 rating holds the input
        w_o = max(width_mm(irms, 10, oz_outer, True), width_mm(ipk, 20, oz_outer, True))
        w_i = max(width_mm(irms, 10, oz_inner, False), width_mm(ipk, 20, oz_inner, False))
        n_via = max(vias_for(irms, dt=10), vias_for(ipk, dt=20))
        out[name] = (irms, w_o, w_i, n_via)
    return out


def fet_losses(d: Design, n=41):
    """Worst-case loss (W) per FET over the envelope at iout_max, and in L1."""
    vin, vout = np.meshgrid(np.array([d.vin_min, d.vin_nom, d.vin_max]),
                            np.linspace(d.vout_min, d.vout_max, n))
    p = loss_breakdown(d, vin, vout, d.iout_max)
    q1 = p["HS conduction"] + p["HS switching overlap"] + p["Coss"] + p["Reverse recovery"]
    q2 = p["LS conduction"] + p["Body diode"]
    l1 = p["Inductor DCR"] + p["Inductor core + AC"]
    i_in = currents(d).i_in
    return {"Q1": float(q1.max()), "Q2": float(q2.max()),
            "Q3": float(i_in ** 2 * d.r_revpol), "Q4": float(i_in ** 2 * R_Q4_MAX * Q4_HOT),
            "L1": float(l1.max())}


def rth_ja(area_cm2, rth_ref=RTH_JA_ISC060, area_ref=AREA_ISC060):
    """Junction-ambient vs drain copper, scaled as A^-0.5 from the datasheet point.

    The A^-0.5 law is an ASSUMPTION valid near the reference area (single-layer data).
    On this 4-layer board the inner planes add spreading, so it is conservative there.
    """
    return rth_ref * math.sqrt(area_ref / area_cm2)


def thermal(d: Design, area_cm2=None, t_amb=T_AMB):
    """{part: (loss W, copper cm^2, Rth_JA K/W, Tj C)} for Q1-Q4; L1 as (loss, rise)."""
    area_cm2 = area_cm2 or {"Q1": 6.0, "Q2": 2.0, "Q3": 4.0, "Q4": 4.0}   # Q2 tab = SW: kept small (P1-3)
    p = fet_losses(d)
    out = {}
    for q, a in area_cm2.items():
        r = rth_ja(a, RTH_JA_PSMN, AREA_PSMN) if q == "Q4" else rth_ja(a)
        out[q] = (p[q], a, r, t_amb + p[q] * r)
    # Coilcraft rates 20 K at I_L1_20C of DC (doc 947): that fixes the part's K/W, applied to
    # the whole loss (DCR + core + AC). Coupling to board copper is not counted (conservative).
    k_per_w = 20.0 / (I_L1_20C ** 2 * d.dcr)
    out["L1"] = (p["L1"], p["L1"] * k_per_w)
    return out


def oz_compare(d: Design, length_mm=60.0, width=4.0):
    """Copper loss (W) of the main power path, 1 oz vs 2 oz outer, at the inductor RMS current.

    length_mm: SW-L1-R10-J2 plus J1-Q4-R53-VIN-Q1 path length on the outer layer (layout
    plan floorplan); width: pour width at its narrowest. Returns (P_1oz, P_2oz).
    """
    i = currents(d).i_l_rms
    sq = length_mm / width
    return tuple(i ** 2 * sq * copper_mohm_per_square(oz, 80.0) * 1e-3 for oz in (1.0, 2.0))
