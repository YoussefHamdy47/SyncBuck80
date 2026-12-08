"""Cycle-averaged time-domain simulation of the digital control loop (spec 8.1).

The controller is the one :mod:`syncbuck.loops` models: **cascaded average
current mode** (voltage PI -> I_ref -> current PI -> duty), not voltage mode.
Gains, zeros and delay match ``loops.current_loop`` / ``loops.voltage_loop``.

One step = one switching period T_s:

* samples at t_k (V_out through the divider filter, I_L through the CSA pole),
  quantised by the ADC (``adc_bits`` over ``v_adc_fs``); both PIs run
  (backward Euler); the duty applies during [t_k+1, t_k+2), i.e. one period of
  computation plus the PWM hold = the 1.5 T_s of ``delay_periods``;
* duty is clamped to [0, d_max_fw] and quantised to ``t_pwm_res``;
* gain scheduling as ``loops.py`` assumes it (D-08): Kp_i = w_ci L / V_in
  (measured) and K_v = w_cv C_out(V_set);
* from spec 8.1, not in ``loops.py``: additive feed-forward V_out/V_in, I_ref
  clamp [I_neg(V_in), min(I_cc, I_ref,max)] and anti-windup (conditional
  integration, integrator held at or below the ceiling);
* current limiting (D-32): a fixed inner clamp ``i_ref_max`` above the rated
  current, and the user limit I_set as a slow outer CC loop: an integrator at
  ``fc_cc`` on (I_set - I_L measured) that sets the ceiling I_cc.  While the
  ceiling limits I_ref, V_ref is held ``v_cc_track`` above V_out; after CC it
  ramps back to V_set at the soft-start slew (smooth CC -> CV handover);
* V_in is measured through the VIN_SNS RC and converted at ``f_vin_sample_max``;
* the power stage between samples is solved exactly (matrix exponential).

Not modelled: switching ripple, dead time, the ADC trigger shift that cancels
the amplifier lag, ADC noise and INL, and input-source impedance.

Both PIs run in the same ISR, so the outer loop has one 1.5 T_s delay in total,
as ``loops.voltage_loop`` now models it (D-32).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.linalg import expm

from . import loops as lp
from .caps import ceramic_ceff, cout_eff
from .params import Design
from .powerstage import TWO_PI, cout_esr, feedback_divider, ripple_current
from .review import csa_tau, i_neg_limit

ZFAC_I, ZFAC_V = 10.0, 5.0       # PI zeros, as in loops.py


@dataclass
class Trace:
    t: np.ndarray
    vout: np.ndarray
    il: np.ndarray
    vin: np.ndarray
    duty: np.ndarray
    vref: np.ndarray
    iload: np.ndarray
    iref: np.ndarray
    icc: np.ndarray


@dataclass
class Metrics:
    over_mv: float      # largest excursion above the target after t0
    under_mv: float     # largest excursion below the target after t0
    t_settle: float     # last time outside the band, measured from t0 (s)
    ss_err_mv: float    # mean error over the last 1 ms
    ripple_mv: float    # peak-to-peak of the last 1 ms (limit cycling)


def _matrices(d: Design, c_cer, g_load, ts):
    """Exact one-period update x+ = A x + B [d*Vin, i_load].

    x = [i_L, v_out (ceramic node), v_bulk, CSA-filtered i_L, divider-filtered v_out]
    """
    r_s = d.rds_on_hot + d.dcr + d.r_shunt
    esr, c_b = cout_esr(d), d.n_cout_bulk * d.cout_bulk
    tau_a = csa_tau(d)
    w_fb = TWO_PI * feedback_divider(d)[2]
    M = np.zeros((7, 7))
    M[0, 0], M[0, 1], M[0, 5] = -r_s / d.L, -1 / d.L, 1 / d.L
    M[1, 0] = 1 / c_cer
    M[1, 1] = -(g_load + 1 / esr) / c_cer
    M[1, 2], M[1, 6] = 1 / (esr * c_cer), -1 / c_cer
    M[2, 1], M[2, 2] = 1 / (esr * c_b), -1 / (esr * c_b)
    M[3, 0], M[3, 3] = 1 / tau_a, -1 / tau_a
    M[4, 1], M[4, 4] = w_fb, -w_fb
    E = expm(M * ts)
    return E[:5, :5], E[:5, 5:]


def _quantise(v, d: Design):
    lsb = d.v_adc_fs / 2 ** d.adc_bits
    return min(max(round(v / lsb), 0), 2 ** d.adc_bits - 1) * lsb


def simulate(d: Design, t_end, vset=12.0, vin=24.0, iload=0.0, r_load=None,
             soft_start=False, quantise=True, kv_scale=1.0, i_set=None) -> Trace:
    """Run the closed loop.  vset, vin, iload: constants or functions of time.

    r_load: resistive load in parallel with the current sink (None = no
    resistor); a constant or a function of time.
    i_set: user current limit (outer CC loop); default ``iout_max``.
    soft_start: start from zero and ramp V_ref over ``t_softstart``; otherwise
    start in steady state at t = 0.
    """
    fun = lambda x: x if callable(x) else (lambda t, _x=float(x): _x)
    vset_f, vin_f, iload_f = fun(vset), fun(vin), fun(iload)
    i_set = d.iout_max if i_set is None else i_set
    ts = 1 / d.fs
    n = int(round(t_end / ts))
    r_f = (lambda t: None) if r_load is None else fun(r_load)
    g_f = lambda t: 0.0 if r_f(t) is None else 1 / r_f(t)
    g_load = g_f(0.0)
    ki_cc = TWO_PI * d.fc_cc
    ratio = feedback_divider(d)[0]
    ratio_in = d.r_vin_bot / (d.r_vin_top + d.r_vin_bot)
    k_csa = d.csa_gain * d.r_shunt
    tau_vin = d.r_vin_top * ratio_in * d.c_vin_filt
    a_vin = np.exp(-ts / tau_vin)
    n_vin = max(1, int(round(d.fs / d.f_vin_sample_max)))
    wci, wcv = TWO_PI * d.fc_i, TWO_PI * d.fc_v
    d_lsb = d.t_pwm_res * d.fs
    r_s = d.rds_on_hot + d.dcr + d.r_shunt
    q = (lambda v: _quantise(v, d)) if quantise else (lambda v: v)

    vin0 = vin_f(0.0)
    if soft_start:
        x = np.zeros(5)
        int_v = int_i = duty = 0.0
    else:
        v0 = vset_f(0.0)
        i0 = iload_f(0.0) + v0 * g_load
        x = np.array([i0, v0, v0, i0, v0])
        int_v, int_i = i0, i0 * r_s / vin0
        duty = (v0 + i0 * r_s) / vin0
    vin_rc = vin0
    vin_meas = q(vin0 * ratio_in) / ratio_in
    iref = int_v
    icc = d.i_ref_max
    vref_eff, recovering = (0.0 if soft_start else vset_f(0.0)), False
    cache = {}
    out = np.zeros((8, n))
    kv_c = None
    for k in range(n):
        t = k * ts
        vi, vs, il_load = vin_f(t), vset_f(t), iload_f(t)
        vref = vs * min(1.0, t / d.t_softstart) if soft_start else vs
        out[:, k] = x[1], x[0], vi, duty, vref_eff, il_load, iref, icc

        # ---- ISR: sample at t_k, result applies in the next period
        if k % n_vin == 0:
            vin_meas = max(q(vin_rc * ratio_in) / ratio_in, 1.0)
        v_meas = q(x[4] * ratio) / ratio
        i_meas = (q(d.v_ref_csa + k_csa * x[3]) - d.v_ref_csa) / k_csa
        # outer CC loop (D-32): integrator on the user limit sets the I_ref ceiling
        icc = min(max(icc + ki_cc * (i_set - i_meas) * ts, 0.0), d.i_ref_max)
        if k % d.v_loop_decimation == 0:
            if kv_c is None or kv_c[0] != vs:
                kv_c = (vs, wcv * float(cout_eff(d, vs)))
            kv = kv_c[1] * kv_scale
            if recovering:          # CC -> CV: ramp V_ref back at the soft-start slew
                vref_eff = min(vref, vref_eff + vs / d.t_softstart * ts * d.v_loop_decimation)
                recovering = vref_eff < vref
            else:
                vref_eff = vref
            ev = vref_eff - v_meas
            new_int = int_v + kv * wcv / ZFAC_V * ev * ts * d.v_loop_decimation
            u = kv * ev + new_int
            iref = min(max(u, float(i_neg_limit(d, vin_meas))), icc)
            if u == iref or (u - iref) * ev < 0:
                int_v = new_int
            int_v = min(int_v, icc)
            if u > icc:             # current limited: hold V_ref just above V_out
                vref_eff = min(vref_eff, v_meas + d.v_cc_track)
                recovering = True
        kp = wci * d.L / vin_meas
        ei = iref - i_meas
        new_int = int_i + kp * wci / ZFAC_I * ei * ts
        u = v_meas / vin_meas + kp * ei + new_int
        d_next = min(max(u, 0.0), d.d_max_fw)
        if u == d_next or (u - d_next) * ei < 0:
            int_i = new_int
        if quantise:
            d_next = round(d_next / d_lsb) * d_lsb

        # ---- plant over [t_k, t_k+1) with the duty computed one ISR earlier
        c_cer = round(float(d.n_cout_cer * ceramic_ceff(d.cout_cer, x[1])) * 1e7) / 1e7
        g_load = g_f(t)
        if (c_cer, g_load) not in cache:
            cache[c_cer, g_load] = _matrices(d, c_cer, g_load, ts)
        A, B = cache[c_cer, g_load]
        x = A @ x + B @ np.array([duty * vi, il_load])
        vin_rc = vi + (vin_rc - vi) * a_vin
        duty = d_next
    return Trace(np.arange(n) * ts, *out)


def metrics(tr: Trace, target, t0=0.0, t1=None, band=0.01) -> Metrics:
    """Excursions, settling (band as a fraction of target) over [t0, t1)."""
    t1 = tr.t[-1] + 1 if t1 is None else t1
    sel = (tr.t >= t0) & (tr.t < t1)
    t, e = tr.t[sel], tr.vout[sel] - target
    outside = np.nonzero(np.abs(e) > band * target)[0]
    ts = 0.0 if outside.size == 0 else float(t[outside[-1]] - t0)
    tail = e[t >= t[-1] - 1e-3]
    return Metrics(max(0.0, float(e.max())) * 1e3, max(0.0, -float(e.min())) * 1e3, ts,
                   float(tail.mean()) * 1e3, float(np.ptp(tail)) * 1e3)


# ----------------------------------------------------------------- scenarios
T_UP, T_DOWN, T_END_LOAD = 2e-3, 7e-3, 12e-3
T_LINE, T_END_LINE = 2e-3, 8e-3
T_REF, T_END_REF = 1e-3, 6e-3


def startup(d: Design, vset=12.0, iout=1.0, **kw) -> Trace:
    return simulate(d, d.t_softstart + 5e-3, vset=vset, r_load=vset / iout,
                    soft_start=True, **kw)


def load_step(d: Design, vset=12.0, lo=1.0, hi=4.0, vin=24.0, **kw) -> Trace:
    return simulate(d, T_END_LOAD, vset=vset, vin=vin,
                    iload=lambda t: hi if T_UP <= t < T_DOWN else lo, **kw)


def line_step(d: Design, vset=12.0, v0=24.0, v1=30.0, iout=2.0, **kw) -> Trace:
    vin = lambda t: v0 + (v1 - v0) * min(max((t - T_LINE) / d.t_vin_step, 0.0), 1.0)
    return simulate(d, T_END_LINE, vset=vset, vin=vin, iload=iout, **kw)


T_CC_ON, T_CC_OFF, T_END_CC = 2e-3, 12e-3, 22e-3


def cc_handover(d: Design, vset=12.0, r_cv=6.0, r_cc=2.0, i_set=None, **kw) -> Trace:
    """CV -> CC -> CV: the load resistor drops from r_cv to r_cc (demand above I_set)
    over [T_CC_ON, T_CC_OFF), then returns."""
    return simulate(d, T_END_CC, vset=vset, i_set=i_set,
                    r_load=lambda t: r_cc if T_CC_ON <= t < T_CC_OFF else r_cv, **kw)


def current_limit_budget(d: Design, tr: Trace | None = None):
    """Inner clamp against the OCP trip (D-32): peak I_L (averaged, from the CC
    handover transient) plus half the worst ripple (V_in max, D = 0.5, L at -L_tol)
    must stay below the lowest trip, I_trip (1 - trip_tol)."""
    tr = cc_handover(d) if tr is None else tr
    di = float(np.max(ripple_current(d, d.vin_max, np.linspace(0.5, d.vin_max, 200),
                                     L=d.L * (1 - d.L_tol))))
    il_pk = float(tr.il.max())
    trip_min = d.i_trip * (1 - d.trip_tol)
    return dict(i_ref_max=d.i_ref_max, il_avg_pk=il_pk, ripple_half=di / 2,
                i_peak=il_pk + di / 2, trip_min=trip_min,
                margin=trip_min - il_pk - di / 2,
                headroom=d.i_ref_max - d.iout_max)


def ref_step(d: Design, vset=12.0, dv=0.1, r_load=5.0, **kw) -> Trace:
    return simulate(d, T_END_REF, vset=lambda t: vset + (dv if t >= T_REF else 0.0),
                    r_load=r_load, **kw)


# ------------------------------------------- linear prediction from loops.py
def linear_step(d: Design, kind, vout=12.0, vin=24.0, r_load=1e9, dt=1e-6, n=2 ** 16):
    """Unit-step response of the ``loops.voltage_loop`` model, by inverse FFT.

    kind "ref":  v_out / v_ref = (T / H_fb) / (1 + T)
    kind "load": v_out / i_load = -Z_o / (1 + T)      (V per A drawn)
    Returns (t, y) for the first half of the record.
    """
    f = np.fft.rfftfreq(n, dt)
    f[0] = 1e-3
    T = lp.voltage_loop(d, f, r_load=r_load, vout=vout, vin=vin)
    if kind == "ref":
        h = T * (1 + 1j * f / feedback_divider(d)[2]) / (1 + T)
    else:
        h = -lp.zout(d, f, r_load, vout) / (1 + T)
    u = np.zeros(n)
    u[:n // 2] = 1.0
    y = np.fft.irfft(h * np.fft.rfft(u), n)
    return np.arange(n // 2) * dt, y[:n // 2]


def gain_limit(d: Design, lo=1.0, hi=16.0, steps=7):
    """Extra voltage-loop gain (dB) at which the simulated loop starts to oscillate."""
    def stable(k):
        tr = ref_step(d, kv_scale=k, quantise=False)
        late = tr.vout[tr.t > T_END_REF - 1e-3]
        return np.ptp(late) < 5e-3
    for _ in range(steps):
        mid = np.sqrt(lo * hi)
        lo, hi = (mid, hi) if stable(mid) else (lo, mid)
    return float(20 * np.log10(np.sqrt(lo * hi)))


def summary(d: Design):
    """All scenarios, traces and metrics, used by the report and the tests."""
    res = {}
    tr = startup(d)
    res["startup"] = (tr, metrics(tr, 12.0, t0=d.t_softstart))
    for v in (12.0, 20.0):
        tr = load_step(d, v)
        res[f"up{v:g}"] = (tr, metrics(tr, v, T_UP, T_DOWN))
        res[f"down{v:g}"] = (tr, metrics(tr, v, T_DOWN))
    tr = line_step(d)
    res["line"] = (tr, metrics(tr, 12.0, T_LINE))
    tr = cc_handover(d)
    res["cc_on"] = (tr, metrics(tr, d.iout_max * 2.0, T_CC_ON + 5e-3, T_CC_OFF))
    res["cc_off"] = (tr, metrics(tr, 12.0, T_CC_OFF))
    return res


def pm_check(d: Design):
    """Simulation against the loops.py linear model at the 12 V, 5 Ohm point."""
    f = lp.freq_axis()
    m = lp.margins(f, lp.voltage_loop(d, f, 5.0, 12.0))
    m_nc = lp.margins(f, lp.voltage_loop(d, f, 5.0, 12.0, comp_trigger=False))
    dv = 0.1
    tr = ref_step(d, dv=dv, quantise=False)    # 0.1 V is only 12 ADC LSBs
    tail = tr.vout[tr.t > T_END_REF - 1e-3].mean()
    base = tr.vout[(tr.t > T_REF - 0.5e-3) & (tr.t < T_REF)].mean()
    os_sim = (tr.vout[tr.t >= T_REF].max() - tail) / (tail - base)
    _, y = linear_step(d, "ref", r_load=5.0)
    os_lin = y.max() - 1.0
    up = load_step(d)
    dip_sim = 12.0 - up.vout[(up.t >= T_UP) & (up.t < T_DOWN)].min()
    _, yl = linear_step(d, "load")
    return dict(pm=m.pm, gm_db=m.gm_db, gm_nc_db=m_nc.gm_db, fc=m.fc, os_sim=float(os_sim), os_lin=float(os_lin),
                dip_sim=float(dip_sim), dip_lin=float(-3.0 * yl.min()),
                gm_sim_db=gain_limit(d))
