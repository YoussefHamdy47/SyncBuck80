"""Loss budget and efficiency (spec section 5.1).

``spec_loss_table`` reproduces the Rev 1.1 table line by line (its simplifying
assumptions included).  ``loss_breakdown`` is the refined, vectorised model used
for the sweeps: RMS currents include ripple, switching losses use the actual
valley/peak currents, and forced-CCM light load (negative valley current) gets
soft turn-on of the high-side FET.
"""
from __future__ import annotations

from collections import OrderedDict

import numpy as np

from .params import Design
from .powerstage import (cin_rms, duty_ideal, duty_real, inductor_rms, peak_current,
                         ripple_current, valley_current)

LOSS_ORDER = [
    "HS conduction", "LS conduction", "HS switching overlap", "Coss", "Body diode",
    "Reverse recovery", "Gate drive", "Inductor DCR", "Inductor core + AC",
    "Shunt", "Input cap ESR", "Reverse-polarity FET", "Input shunt", "PCB copper", "Auxiliary",
    "Snubber",
]


def spec_loss_table(d: Design, vin=24.0, vout=20.0, iout=4.0, i_in=3.6,
                    i_cin_rms=1.5, snubber=True):
    """Section 5.1 exactly as written (I = Iout, no ripple, D = Vout/Vin)."""
    D = duty_ideal(vin, vout)
    I = iout
    t = OrderedDict()
    t["HS conduction"] = I ** 2 * d.rds_on_hot * D
    t["LS conduction"] = I ** 2 * d.rds_on_hot * (1 - D)
    t["HS switching overlap"] = 0.5 * vin * I * d.t_rf * d.fs
    t["Coss"] = 2 * 0.5 * d.coss * vin ** 2 * d.fs
    t["Body diode"] = 2 * d.vf_body * I * d.t_dt_cond * d.fs
    t["Reverse recovery"] = vin * d.qrr * d.fs
    t["Gate drive"] = 2 * d.qg * d.vdrv * d.fs
    t["Inductor DCR"] = I ** 2 * d.dcr
    t["Inductor core + AC"] = d.p_core_ref
    t["Shunt"] = I ** 2 * d.r_shunt
    t["Input cap ESR"] = i_cin_rms ** 2 * d.cin_esr_loss
    t["Reverse-polarity FET"] = i_in ** 2 * d.r_revpol
    t["Input shunt"] = i_in ** 2 * d.r_shunt_in
    t["PCB copper"] = d.p_pcb
    t["Auxiliary"] = d.p_aux
    t["Snubber"] = d.c_snubber * vin ** 2 * d.fs if snubber else 0.0
    return t


def loss_breakdown(d: Design, vin, vout, iout, snubber=None):
    """Refined loss model, vectorised over (vin, vout, iout) arrays."""
    vin, vout, iout = np.broadcast_arrays(np.asarray(vin, float), np.asarray(vout, float),
                                          np.asarray(iout, float))
    snubber = d.snubber_fitted if snubber is None else snubber
    D = np.clip(duty_real(d, vin, vout, iout), 0, 1)
    di = ripple_current(d, vin, vout)
    ipk = peak_current(d, vin, vout, iout)
    ivl = valley_current(d, vin, vout, iout)
    irms = inductor_rms(d, vin, vout, iout)
    hard_on = ivl > 0                      # HS turn-on is hard-switched only if valley > 0
    t_half = d.t_rf / 2.0

    L = OrderedDict()
    L["HS conduction"] = irms ** 2 * d.rds_on_hot * D
    L["LS conduction"] = irms ** 2 * d.rds_on_hot * (1 - D)
    L["HS switching overlap"] = 0.5 * vin * d.fs * t_half * (np.maximum(ipk, 0) + np.where(hard_on, ivl, 0))
    L["Coss"] = np.where(hard_on, d.coss * vin ** 2 * d.fs, 0.0)
    L["Body diode"] = d.vf_body * d.t_dt_cond * d.fs * (np.abs(ipk) + np.abs(ivl))
    L["Reverse recovery"] = np.where(hard_on, vin * d.qrr * d.fs, 0.0)
    L["Gate drive"] = np.full_like(vin, 2 * d.qg * d.vdrv * d.fs)
    L["Inductor DCR"] = irms ** 2 * d.dcr
    L["Inductor core + AC"] = d.p_core_ref * (di / d.di_core_ref) ** d.core_beta
    L["Shunt"] = irms ** 2 * d.r_shunt
    L["Input cap ESR"] = cin_rms(iout, D, di) ** 2 * d.cin_esr_loss
    L["PCB copper"] = d.p_pcb * (iout / d.iout_max) ** 2
    L["Auxiliary"] = np.full_like(vin, d.p_aux)
    L["Snubber"] = d.c_snubber * vin ** 2 * d.fs if snubber else np.zeros_like(vin)
    pout = vout * iout
    p_other = sum(L.values())
    i_in = (pout + p_other) / vin
    L["Reverse-polarity FET"] = i_in ** 2 * d.r_revpol
    L["Input shunt"] = i_in ** 2 * d.r_shunt_in
    out = OrderedDict((k, L[k]) for k in LOSS_ORDER)
    return out


def efficiency(d: Design, vin, vout, iout, snubber=None):
    losses = loss_breakdown(d, vin, vout, iout, snubber)
    ptot = sum(losses.values())
    pout = np.asarray(vout, float) * np.asarray(iout, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        eta = np.where(pout > 0, pout / (pout + ptot), 0.0)
    return eta, ptot, losses
