"""Appendix D (Rev 1.1 design review) calculations, D.1 to D.7.

Each subsection has a *spec method* that reproduces the number printed in the
specification, and where useful a *refined* model that checks it independently
(time-domain simulation, derated capacitance, exact filter response).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp

from .caps import cin_eff, cout_eff, stored_energy
from .params import Design
from .powerstage import TWO_PI

# =========================================================================
# D.1  Energy returned to the input on down-programming
# =========================================================================


def d1_energy_spec(d: Design, v1=20.0, v2=5.0):
    """E = 1/2 C (V1^2 - V2^2) with the constant effective C at V1 (spec method)."""
    C = cout_eff(d, v1)
    return 0.5 * C * (v1 ** 2 - v2 ** 2)


def d1_energy_derated(d: Design, v1=20.0, v2=5.0):
    """Same energy with voltage-dependent ceramic capacitance (integral of C(v) v dv)."""
    return stored_energy(lambda v: cout_eff(d, v), v1, v2)


def d1_vin_unlimited(v0, energy, c_in):
    """All returned energy lands in Cin: 1/2 C (V^2 - V0^2) = E."""
    return np.sqrt(v0 ** 2 + 2.0 * energy / c_in)


def d1_buffer_energy(d: Design, v0=24.0):
    """Energy the input capacitors can take between v0 and the foldback start."""
    c = cin_eff(d, v0)
    return 0.5 * c * (d.v_fold_start ** 2 - v0 ** 2)


def d1_drain_time_bound(d: Design, energy):
    """Upper bound: all energy leaves through the auxiliary load only."""
    return energy / d.p_aux


def d1_slew_at_ineg(d: Design, vout=20.0):
    return d.i_neg_max / cout_eff(d, vout)


def i_neg_limit(d: Design, vin, foldback=True):
    """Lower current clamp (a negative number): -1 A below 29 V, 0 A at 30 V."""
    if not foldback:
        return -d.iout_max
    x = np.clip((d.v_fold_end - vin) / (d.v_fold_end - d.v_fold_start), 0.0, 1.0)
    return -d.i_neg_max * x


@dataclass
class DownProgResult:
    t: np.ndarray
    vin: np.ndarray
    vout: np.ndarray
    il: np.ndarray
    vin_peak: float
    t_settle: float  # time for Vout to reach v2 + 50 mV (nan if never)


def d1_simulate(d: Design, v0=24.0, v1=20.0, v2=5.0, foldback=True, t_end=0.40,
                r_src=0.02, r_load=None, n_out=4000):
    """Average-model simulation of a 20 -> 5 V step at no load in forced CCM.

    Assumptions (documented in docs/calculations.md):
      * current loop ideal: I_L = I_ref (its 10 kHz bandwidth is fast compared
        with the 10-100 ms events here);
      * voltage loop: I_ref = C dVref/dt + Kv (Vref - Vout), Kv = 2 pi fc_v C,
        clamped to [I_neg(Vin), Iset];
      * Vref ramps linearly over d.downramp_time (default 10 ms);
      * source: ideal bench supply at v0 that can source but not sink
        (series r_src, ideal diode);
      * input load: auxiliary power p_aux (constant power) plus converter
        losses: gate drive + Coss + I_L^2 (RDS(on) + DCR + Rshunt);
      * output load: the two dividers (~33 kOhm) unless r_load is given;
      * Cin and Cout use DC-bias-derated ceramic capacitance.
    """
    r_out = 33e3 if r_load is None else r_load
    c_nom = cout_eff(d, v1)
    kv = TWO_PI * d.fc_v * c_nom
    ramp = d.downramp_time
    slope = (v1 - v2) / ramp
    r_series = d.rds_on_hot + d.dcr + d.r_shunt

    def vref(t):
        return np.maximum(v2, v1 - slope * t)

    def iref(t, vout, vin):
        ff = -slope * c_nom if t < ramp else 0.0
        i = ff + kv * (vref(t) - vout)
        return float(np.clip(i, i_neg_limit(d, vin, foldback), d.iout_max))

    def rhs(t, y):
        vout, vin = y
        il = iref(t, vout, vin)
        dvout = (il - vout / r_out) / cout_eff(d, vout)
        p_conv_in = vout * il + 2 * d.qg * d.vdrv * d.fs + d.coss * vin ** 2 * d.fs + il ** 2 * r_series
        i_src = max(0.0, (v0 - vin) / r_src)
        dvin = (i_src - (d.p_aux + p_conv_in) / vin) / cin_eff(d, vin)
        return [dvout, dvin]

    # start in steady state at v1 (Vin sits slightly below v0 due to the load)
    sol = solve_ivp(rhs, (0, t_end), [v1, v0], method="LSODA", max_step=2e-5,
                    t_eval=np.linspace(0, t_end, n_out), rtol=1e-6, atol=1e-8)
    vout, vin = sol.y
    il = np.array([iref(t, a, b) for t, a, b in zip(sol.t, vout, vin)])
    idx = np.nonzero(vout <= v2 + 0.05)[0]
    t_settle = float(sol.t[idx[0]]) if idx.size else float("nan")
    return DownProgResult(sol.t, vin, vout, il, float(vin.max()), t_settle)


# =========================================================================
# D.2  Overcurrent delay budget
# =========================================================================


def csa_tau(d: Design):
    """A first-order amplifier with -3 dB bandwidth BW delays a ramp by tau = 1/(2 pi BW)."""
    return 1.0 / (TWO_PI * d.csa_bw)


def d2_chain(d: Design):
    """List of (stage, delay_s, basis) with the amplifier lag filled in."""
    return [(n, csa_tau(d) if t < 0 else t, b) for n, t, b in d.ocp_chain]


def d2_total_delay(d: Design):
    return sum(t for _, t, _ in d2_chain(d))


def d2_worst_peak(d: Design, vin=None, total_delay=None):
    """Peak = trip(1+tol) + Vin / (L (1 - tol_L)) * total delay."""
    vin = d.vin_max if vin is None else vin
    t = d2_total_delay(d) if total_delay is None else total_delay
    didt = vin / (d.L * (1 - d.L_tol))
    trip = d.i_trip * (1 + d.trip_tol)
    return trip + didt * t, didt, trip


def d2_amp_ramp_rate(d: Design, vin=None):
    """Slope of the amplifier output during a hard short (V/s)."""
    vin = d.vin_max if vin is None else vin
    return d.csa_gain * d.r_shunt * vin / (d.L * (1 - d.L_tol))


def d2_simulate(d: Design, vin=None, vout_before=14.0, dt=1e-10, t_max=5e-6):
    """Time-domain check of the OCP chain during a hard short.

    The short starts at the peak of normal operation (28 V -> 14 V, 4 A).
    Inductor current ramps at Vin / L_low.  It passes through the amplifier
    (first order, tau_a) and the blanking RC (first order, tau_b); both start
    in their steady ramp-tracking state for the pre-short slope.  When the RC
    output crosses the trip threshold, the remaining fixed delays run.
    Returns (peak current, time from the inductor crossing the trip to gates off).
    """
    vin = d.vin_max if vin is None else vin
    L = d.L * (1 - d.L_tol)
    chain = d2_chain(d)
    tau_a = chain[0][1]
    tau_b = next(t for n, t, _ in chain if n.lower().startswith("blanking"))
    fixed = sum(t for n, t, _ in chain[1:] if not n.lower().startswith("blanking"))
    trip = d.i_trip * (1 + d.trip_tol)
    s0 = (vin - vout_before) / L
    s1 = vin / L
    i0 = 4.0 + (vout_before * (1 - vout_before / vin) / (d.fs * d.L)) / 2
    t = np.arange(0, t_max, dt)
    i = i0 + s1 * t
    ya = i0 - s0 * tau_a
    yb = i0 - s0 * (tau_a + tau_b)
    aa = np.exp(-dt / tau_a)
    ab = np.exp(-dt / tau_b)
    t_cross_l = (trip - i0) / s1
    for k in range(1, t.size):
        ya = i[k] + (ya - i[k]) * aa
        yb = ya + (yb - ya) * ab
        if yb >= trip:
            t_off = t[k] + fixed
            return i0 + s1 * t_off, t_off - t_cross_l
    return float("nan"), float("nan")


# =========================================================================
# D.3  FET voltage during an input surge
# =========================================================================


def d3_ring_time(l_cable=1e-6, c=12e-6, v_start=24.0, v_step=24.0, va=32.0, vb=37.0):
    """Undamped LC response V = v_start + v_step (1 - cos wt); time from va to vb."""
    w = 1.0 / np.sqrt(l_cable * c)

    def t_at(v):
        x = 1.0 - (v - v_start) / v_step
        return np.arccos(np.clip(x, -1, 1)) / w

    return t_at(vb) - t_at(va), w / TWO_PI


def d3_margins(d: Design):
    static = (d.vds_rating - d.v_tvs_clamp) / d.vds_rating
    dynamic = d.v_tvs_clamp + d.ring_overshoot
    return static, dynamic


# =========================================================================
# D.4  Current-sense gain and reference
# =========================================================================


def d4_range(gain, v_ref, r_shunt=5e-3, v_fs=3.3, headroom=0.05, bits=12, i_trip=6.0):
    k = gain * r_shunt                       # V/A
    i_min = -v_ref / k
    i_max = (v_fs - headroom - v_ref) / k
    lsb = v_fs / 2 ** bits / k
    v_trip = v_ref + i_trip * k
    return dict(k=k, i_min=i_min, i_max=i_max, lsb=lsb, v_trip=v_trip,
                swing_to_trip=i_trip * k)


def d4_offset_current(d: Design):
    return d.csa_vos / d.r_shunt


# =========================================================================
# D.5  Current-sampling error from amplifier lag
# =========================================================================


def d5_slopes(d: Design, vin, vout):
    return (vin - vout) / d.L, vout / d.L      # on-time rise, off-time fall (A/s)


def d5_interval(vin, vout, rule="longer"):
    D = vout / vin
    if rule == "on":
        return "on"
    return "on" if D >= 0.5 else "off"


def d5_error_first_order(d: Design, vin, vout, rule="longer", tau=None):
    """Steady-ramp approximation: error = -slope * tau in the sampled interval."""
    tau = csa_tau(d) if tau is None else tau
    vin = np.asarray(vin, float)
    vout = np.asarray(vout, float)
    s_on, s_off = d5_slopes(d, vin, vout)
    use_on = np.full(np.broadcast(vin, vout).shape, rule == "on") | (vout / vin >= 0.5)
    return np.where(use_on, -s_on * tau, +s_off * tau)


def _filtered_triangle(d, vin, vout, iout, tau, t_query):
    """Exact first-order response to the periodic inductor-current triangle.

    Input x(t): rises at s_on for ton, falls at s_off for toff, average = iout.
    For a linear input segment x = x0 + m t the exact solution is
        y(t) = x0 + m t - m tau + (y0 - x0 + m tau) exp(-t / tau).
    The filter is run for 6 periods (transient < e^-60) and evaluated at
    t_query (seconds after the start of the on-time, within the last period).
    """
    Ts = 1.0 / d.fs
    ton = vout / vin * Ts
    toff = Ts - ton
    s_on = (vin - vout) / d.L
    s_off = vout / d.L
    di = s_on * ton
    x_valley = iout - di / 2
    y = x_valley
    segs = [(ton, s_on, x_valley), (toff, -s_off, x_valley + di)]
    for _ in range(6):
        for T, m, x0 in segs:
            y = x0 + m * T - m * tau + (y - x0 + m * tau) * np.exp(-T / tau)
    tq = t_query % Ts
    for T, m, x0 in segs:
        if tq <= T:
            return x0 + m * tq - m * tau + (y - x0 + m * tau) * np.exp(-tq / tau)
        y = x0 + m * T - m * tau + (y - x0 + m * tau) * np.exp(-T / tau)
        tq -= T
    return y


def d5_error_exact(d: Design, vin, vout, iout=2.0, rule="longer", compensate=False,
                   tau=None, tau_assumed=None):
    """Sample error (A) = filtered value at the trigger instant - true average.

    rule='longer': mid of the longer interval (Rev 1.1); rule='on': mid on-time
    (Rev 1.0).  compensate=True delays the trigger by tau_assumed (default: the
    true tau), so tau_assumed != tau models a mis-measured lag.
    """
    tau = csa_tau(d) if tau is None else tau
    tau_assumed = tau if tau_assumed is None else tau_assumed
    Ts = 1.0 / d.fs
    ton = vout / vin * Ts
    interval = d5_interval(vin, vout, rule)
    t_mid = ton / 2 if interval == "on" else ton + (Ts - ton) / 2
    t_s = t_mid + (tau_assumed if compensate else 0.0)
    return _filtered_triangle(d, vin, vout, iout, tau, t_s) - iout


def d5_grid(d: Design, vin_arr, vout_arr, **kw):
    out = np.full((len(vin_arr), len(vout_arr)), np.nan)
    for a, vi in enumerate(vin_arr):
        for b, vo in enumerate(vout_arr):
            if vo < vi:
                out[a, b] = d5_error_exact(d, vi, vo, **kw)
    return out


def current_budget(i):
    """Spec 2.1 current accuracy: +-(0.5 % + 10 mA)."""
    return 0.005 * np.abs(i) + 0.010


# =========================================================================
# D.6  ADC accuracy budget
# =========================================================================


def d6_budget(d: Design, external=None, exact_divider=False):
    """Returns dict of % terms, mV term and RSS % (the spec's D.6 table)."""
    external = d.adc_ref_external if external is None else external
    ratio = d.r_div_bot / (d.r_div_top + d.r_div_bot)
    tc_div = d.div_tc_ext if external else d.div_tc
    tc_ref = d.ref_tc_ext if external else d.ref_tc_int
    # worst case: the two resistors drift in opposite directions
    # spec: 2 * TC * dT (0.20 % / 0.08 %); exact: d(ratio)/ratio = (1 - ratio)(dR2/R2 - dR1/R1)
    k = (1 - ratio) if exact_divider else 1.0
    div = k * 2 * tc_div * d.t_rise * 100
    ref = tc_ref * d.t_rise * 100
    lsb_v = d.v_adc_fs / 2 ** d.adc_bits
    adc_mv = d.adc_inl_lsb * lsb_v / ratio * 1e3
    rss = np.hypot(div, ref)
    return dict(divider_pct=div, ref_pct=ref, adc_mV=adc_mv, rss_pct=rss)


def d6_meets(b, v):
    """Compare the budget with +-(0.2 % + 20 mV) at output voltage v."""
    err = b["rss_pct"] / 100 * v + b["adc_mV"] / 1e3
    allowed = 0.002 * v + 0.020
    return err, allowed


def d6_shunt_drift(d: Design):
    return d.shunt_tc * d.shunt_rise * 100


# =========================================================================
# D.7  Input-filter stability (Middlebrook)
# =========================================================================


def d7_rin(vin=22.0, pin=85.0):
    return -vin ** 2 / pin


def d7_zout(d: Design, f, cable_m=1.0, bulk=True, esr=None, r_damp_extra=0.0, vin=24.0):
    """Output impedance of source + cable + input capacitors, seen by the converter.

    Z = (R_cable + s L_cable) || Z_cer || Z_bulk
    Z_bulk = ESR + R_extra + s ESL + 1/(s C_bulk)
    """
    s = 2j * np.pi * np.asarray(f, float)
    l_c = d.l_cable_per_m * cable_m
    r_c = d.r_cable_per_m * cable_m
    z_src = r_c + d.r_shunt_in + s * l_c          # D-30: the input shunt is in series with the source
    c_cer = cin_eff(d, vin, bulk=False)
    z_cer = 2e-3 + 1.0 / (s * c_cer)
    y = 1 / z_src + 1 / z_cer
    if bulk:
        esr = d.cin_bulk_esr if esr is None else esr
        z_b = esr + r_damp_extra + s * d.cin_bulk_esl + 1.0 / (s * d.cin_bulk)
        y = y + 1 / z_b
    return 1 / y


def d7_peak(d: Design, f=None, **kw):
    f = np.logspace(2, 6, 6000) if f is None else f
    z = np.abs(d7_zout(d, f, **kw))
    k = int(np.argmax(z))
    return z[k], f[k]


def d7_simple(l_cable=1e-6, c=12e-6, r=30e-3):
    """Spec-method numbers: resonance, Z0, Q = Z0 / R, peak ~ Z0 Q."""
    f0 = 1 / (TWO_PI * np.sqrt(l_cable * c))
    z0 = np.sqrt(l_cable / c)
    q = z0 / r
    return f0, z0, q, z0 * q


def middlebrook_optimum(l_cable, c, cd):
    """Erickson & Maksimovic, Fundamentals of Power Electronics, 2nd ed., 10.4.1:
    optimal damping resistor Rd in series with Cd = n C across C.

    Rd_opt = R0 sqrt( (2 + n)(4 + 3n) / (2 n^2 (4 + n)) )
    ||Zo||_mm = R0 sqrt( 2 (2 + n) / n^2 )      with R0 = sqrt(L / C)
    """
    n = cd / c
    r0 = np.sqrt(l_cable / c)
    rd = r0 * np.sqrt((2 + n) * (4 + 3 * n) / (2 * n ** 2 * (4 + n)))
    zmm = r0 * np.sqrt(2 * (2 + n) / n ** 2)
    return rd, zmm, n
