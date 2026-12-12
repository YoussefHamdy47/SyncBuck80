"""Build docs/calculations.md and docs/calculations.html from the syncbuck package.

Every number in the report is computed here from the parameter set
(``spec_rev11()`` or ``primary_parts()``), so the document cannot drift from the
code.  Run from the repository root or from calculations/:

    python calculations/build_report.py

Outputs
  docs/calculations.md    GitHub-flavoured Markdown, math in $...$ / $$...$$
  docs/calculations.html  self-contained page (inline SVG circuits, embedded
                          PNG plots, MathJax for the math)
  docs/figures/*.svg      circuit diagrams (schemdraw)
"""
from __future__ import annotations

import base64
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from syncbuck import circuits, losses, loops as lp, powerstage as ps, review as rv  # noqa: E402
from syncbuck import schematic as sc  # noqa: E402
from syncbuck import plots, sim  # noqa: E402
from syncbuck import primary_parts, spec_rev11  # noqa: E402
from syncbuck.caps import cin_cer_eff, cin_eff, cout_eff, ceramic_ceff  # noqa: E402
from syncbuck.sweep import envelope_extremes, sweep  # noqa: E402

DOCS = ROOT / "docs"
FIG = DOCS / "figures"
RES = ROOT / "results" / "phase1"


# ---------------------------------------------------------------- helpers
def g(x, n=3):
    """Format with n significant digits, no exponent for normal magnitudes."""
    x = float(x)
    if x == 0 or not np.isfinite(x):
        return f"{x:g}"
    return f"{x:.{n}g}" if 1e-3 <= abs(x) < 1e5 else f"{x:.{n}e}"


def u(x, scale, n=3):
    return g(float(x) * scale, n)


def compute():
    d, p = spec_rev11(), primary_parts()
    v = {}

    # ---------------------------------------------------------- capacitances
    v["cout20"] = u(cout_eff(d, 20), 1e6)
    v["cout5"] = u(cout_eff(d, 5), 1e6)
    v["cout1"] = u(cout_eff(d, 1), 1e6)
    v["c10_20"] = u(ceramic_ceff(d.cout_cer, 20), 1e6)
    v["cin_cer24"] = u(cin_cer_eff(d, 24), 1e6)
    v["c47_24"] = u(ceramic_ceff(d.cin_cer, 24), 1e6)
    v["cin24"] = u(cin_eff(d, 24), 1e6)

    # ---------------------------------------------------------- duty, timing
    v["dmax"] = g(ps.duty_ideal(22, 20))
    v["dmax_real"] = g(ps.duty_real(d, 22, 20, 4))
    v["dmax_real_p"] = g(ps.duty_real(p, 22, 20, 4))
    v["dmin"] = g(ps.duty_ideal(28, 1))
    v["ton_min"] = u(ps.on_time(d, 28, 1), 1e9)
    v["toff_min"] = u(ps.off_time(d, 22, 20), 1e6)
    v["toff_min_real"] = u((1 - ps.duty_real(d, 22, 20, 4)) / d.fs, 1e9)

    # ---------------------------------------------------------- inductor
    v["lreq"] = u(ps.l_required(d), 1e6)
    v["di_max"] = g(ps.ripple_current(d, 28, 14))
    v["di_frac"] = g(100 * ps.ripple_current(d, 28, 14) / 4, 3)
    v["ipk_max"] = g(ps.peak_current(d, 28, 14, 4))
    v["irms_l"] = g(ps.inductor_rms(d, 28, 14, 4))
    v["di_24_20"] = g(ps.ripple_current(d, 24, 20))
    v["di_22_20"] = g(ps.ripple_current(d, 22, 20))
    v["ipk_24_20"] = g(ps.peak_current(d, 24, 20, 4))
    v["ipk_22_20"] = g(ps.peak_current(d, 22, 20, 4))
    v["di_lowL"] = g(ps.ripple_current(d, 28, 14, L=d.L * (1 - d.L_tol)))

    # ---------------------------------------------------------- output caps
    dvc, dvesr = ps.output_ripple(d, 28, 14, C=460e-6)
    v["dvc"] = u(dvc, 1e3)
    v["dvesr"] = u(dvesr, 1e3)
    dvc14, _ = ps.output_ripple(d, 28, 14)
    v["dvc_der"] = u(dvc14, 1e3)
    v["cout14"] = u(cout_eff(d, 14), 1e6)
    v["esr_par"] = u(ps.cout_esr(d), 1e3)
    v["esr_one"] = u(d.cout_bulk_esr, 1e3)
    v["n_bulk"] = d.n_cout_bulk
    v["f_lc"] = g(ps.lc_pole(d, C=460e-6))
    v["f_lc1"] = g(ps.lc_pole(d, C=cout_eff(d, 1)))
    v["f_esr"] = u(ps.esr_zero(d), 1e-3)
    v["dv_step"] = g(ps.load_step_deviation(d, 2.5, C=460e-6))
    v["e_out"] = u(ps.output_energy(d, 20, C=460e-6), 1e3)

    # ---------------------------------------------------------- input caps
    v["icin"] = g(ps.cin_rms(4, 0.5))
    v["icin_rip"] = g(ps.cin_rms(4, 0.5, di=ps.ripple_current(d, 24, 12)))
    v["dvin"] = g(ps.input_ripple(d, 4, 0.5, C=12e-6))
    env = envelope_extremes(d)
    v["icin_env"] = g(env["icin_max"])

    # ---------------------------------------------------------- switch node etc.
    v["f_ring"] = u(ps.ring_frequency(d), 1e-6)
    v["z_ring"] = g(ps.ring_z0(d))
    v["v_ring"] = g(ps.ring_overshoot(d, 4))
    v["f_ring_p"] = u(ps.ring_frequency(p), 1e-6)
    v["v_ring_p"] = g(ps.ring_overshoot(p, 4.5))
    v["p_snub"] = g(ps.snubber_loss(d, 24))
    v["c_bst"] = u(ps.bootstrap_cmin(d), 1e9)
    v["c_bst_p"] = u(ps.bootstrap_cmin(p), 1e9)
    v["didt_short"] = u(ps.short_di_dt(d, 24), 1e-6)
    v["iin_fl"] = g(ps.input_current_full_load(d))
    v["rin"] = g(ps.converter_input_resistance(22, 85))
    ratio, rth, fp = ps.feedback_divider(d)
    v["k_div"] = g(ratio, 4)
    v["v_adc20"] = g(ratio * 20, 3)
    v["r_th"] = u(rth, 1e-3)
    v["f_fb"] = u(fp, 1e-3)
    v["ph_fb"] = g(np.degrees(np.arctan(2e3 / fp)))
    v["ph_delay"] = g(ps.delay_phase_deg(10e3, 1.5 / d.fs))

    # ---------------------------------------------------------- losses
    t = losses.spec_loss_table(d)
    ref = losses.loss_breakdown(d, 24, 20, 4, snubber=True)
    pri = losses.loss_breakdown(p, 24, 20, 4, snubber=True)
    rows = []
    for k in losses.LOSS_ORDER:
        rows.append(f"| {k} | {t[k]:.3f} | {float(ref[k]):.3f} | {float(pri[k]):.3f} |")
    s_t, s_r, s_p = sum(t.values()), sum(float(x) for x in ref.values()), sum(float(x) for x in pri.values())
    rows.append(f"| **Total** | **{s_t:.2f}** | **{s_r:.2f}** | **{s_p:.2f}** |")
    rows.append(f"| **Efficiency at 80 W** | **{100 * 80 / (80 + s_t):.2f} %** | "
                f"**{100 * 80 / (80 + s_r):.2f} %** | **{100 * 80 / (80 + s_p):.2f} %** |")
    v["loss_table"] = "\n".join(rows)
    eta_d, pt_d, _ = losses.efficiency(d, 24, 20, 4)
    eta_p, pt_p, _ = losses.efficiency(p, 24, 20, 4)
    v["eta_d"] = f"{100 * eta_d:.2f}"
    v["eta_p"] = f"{100 * eta_p:.2f}"
    v["pt_p"] = f"{pt_p:.2f}"
    eta_l, _, _ = losses.efficiency(p, 24, 5, 1)
    v["eta_5_1"] = f"{100 * float(eta_l):.1f}"
    eta_l2, _, _ = losses.efficiency(p, 28, 1, 4)
    v["eta_1_4"] = f"{100 * float(eta_l2):.1f}"
    sw = sweep(p)
    v["eta_max_p"] = f"{100 * np.nanmax(sw['eta']):.2f}"

    # ---------------------------------------------------------- D.1
    e = rv.d1_energy_spec(d)
    v["d1_e"] = u(e, 1e3)
    v["d1_e_der"] = u(rv.d1_energy_derated(d), 1e3)
    v["d1_v24"] = g(rv.d1_vin_unlimited(24, e, cin_eff(d, 24)))
    v["d1_v28"] = g(rv.d1_vin_unlimited(28, e, cin_eff(d, 24)))
    v["d1_b24"] = u(rv.d1_buffer_energy(d, 24), 1e3)
    v["d1_b28"] = u(rv.d1_buffer_energy(d, 28), 1e3)
    v["d1_drain"] = u(rv.d1_drain_time_bound(d, e), 1e3)
    v["d1_slew"] = u(rv.d1_slew_at_ineg(d), 1e-3)
    lm = sc.lm74800(primary_parts())
    for key, name in (("ov_lo", "ov_lo"), ("ov", "ov_nom"), ("ov_hi", "ov_hi"), ("ov_fall", "ov_fall")):
        v[name] = g(lm[key], 3)
    sims = {}
    for v0 in (24.0, 28.0):
        for fb in (True, False):
            sims[(v0, fb)] = rv.d1_simulate(d, v0=v0, foldback=fb)
    v["d1_pk24f"] = g(sims[(24.0, True)].vin_peak, 4)
    v["d1_pk28f"] = g(sims[(28.0, True)].vin_peak, 4)
    v["d1_pk24n"] = g(sims[(24.0, False)].vin_peak, 3)
    v["d1_pk28n"] = g(sims[(28.0, False)].vin_peak, 3)
    v["d1_ts24f"] = u(sims[(24.0, True)].t_settle, 1e3)
    v["d1_ts28f"] = u(sims[(28.0, True)].t_settle, 1e3)
    v["d1_ts24n"] = u(sims[(24.0, False)].t_settle, 1e3)

    # ---------------------------------------------------------- D.2
    def chain_table(dd):
        out = []
        for n_, t_, b_ in rv.d2_chain(dd):
            out.append(f"| {n_} | {t_ * 1e9:.0f} | {b_} |")
        out.append(f"| **Total** | **{rv.d2_total_delay(dd) * 1e9:.0f}** | |")
        return "\n".join(out)

    en = d.with_(ocp_chain=tuple((n_, 1.5e-6 if n_.startswith("Driver") else t_, b_)
                                 for n_, t_, b_ in d.ocp_chain))
    v["d2_tab_spec"] = chain_table(d)
    v["d2_tab_p"] = chain_table(p)
    pk, didt, trip = rv.d2_worst_peak(d)
    v["d2_tau"] = u(rv.csa_tau(d), 1e9)
    v["d2_tau_p"] = u(rv.csa_tau(p), 1e9)
    v["d2_didt"] = u(didt, 1e-6)
    v["d2_trip"] = g(trip)
    v["d2_t"] = u(rv.d2_total_delay(d), 1e6)
    v["d2_pk"] = g(pk)
    v["d2_t_en"] = u(rv.d2_total_delay(en), 1e6)
    v["d2_pk_en"] = g(rv.d2_worst_peak(en)[0])
    v["d2_t_p"] = u(rv.d2_total_delay(p), 1e6)
    v["d2_pk_p"] = g(rv.d2_worst_peak(p)[0])
    v["d2_ramp"] = u(rv.d2_amp_ramp_rate(d), 1e-6)
    pk_sim, t_sim = rv.d2_simulate(d)
    v["d2_pk_sim"] = g(pk_sim)
    v["d2_t_sim"] = u(t_sim, 1e6)

    # ---------------------------------------------------------- D.3
    dt3, f3 = rv.d3_ring_time(1e-6, 12e-6, 24, 24)
    dt0, _ = rv.d3_ring_time(1e-6, 12e-6, 0, 24)
    v["d3_f"] = u(f3, 1e-3)
    v["d3_dt"] = u(dt3, 1e6)
    v["d3_dt0"] = u(dt0, 1e6)
    st, dyn = rv.d3_margins(d)
    v["d3_static"] = g(100 * st)
    v["d3_dyn"] = g(dyn)

    # ---------------------------------------------------------- D.4
    a = rv.d4_range(20, 1.65)
    b = rv.d4_range(50, 0.825)
    bw = rv.d4_range(50, 0.825, headroom=0.2)
    for key, r in (("a", a), ("b", b)):
        v[f"d4{key}_k"] = g(r["k"])
        v[f"d4{key}_min"] = g(r["i_min"])
        v[f"d4{key}_max"] = g(r["i_max"])
        v[f"d4{key}_lsb"] = u(r["lsb"], 1e3)
        v[f"d4{key}_trip"] = g(r["v_trip"], 4)
        v[f"d4{key}_sw"] = g(r["swing_to_trip"])
    v["d4_max_wc"] = g(bw["i_max"])
    v["d4_off"] = u(rv.d4_offset_current(d), 1e3)
    v["d4_off_p"] = u(rv.d4_offset_current(p), 1e3)

    # ---------------------------------------------------------- D.5
    pts = [(28, 14, "longer"), (24, 12, "longer"), (24, 20, "longer"), (24, 5, "longer"),
           (24, 5, "on")]
    rows = []
    for vi, vo, rule in pts:
        fo = rv.d5_error_first_order(d, vi, vo, rule)
        ex = rv.d5_error_exact(d, vi, vo, rule=rule)
        cp = rv.d5_error_exact(d, vi, vo, rule=rule, compensate=True)
        interval = rv.d5_interval(vi, vo, rule)
        rows.append(f"| {vi} → {vo} V | {rule} ({interval}-time) | {1e3 * float(fo):+.0f} | "
                    f"{1e3 * ex:+.0f} | {1e3 * cp:+.1f} |")
    v["d5_table"] = "\n".join(rows)
    vin_g = np.linspace(22, 28, 13)
    vout_g = np.linspace(1, 20, 39)
    v["d5_max_on"] = u(np.nanmax(np.abs(rv.d5_grid(d, vin_g, vout_g, rule="on"))), 1e3)
    v["d5_max_lg"] = u(np.nanmax(np.abs(rv.d5_grid(d, vin_g, vout_g, rule="longer"))), 1e3)
    v["d5_max_fo"] = u(np.nanmax(np.abs(rv.d5_error_first_order(
        d, vin_g[:, None], vout_g[None, :], "longer")[vout_g[None, :] < vin_g[:, None]])), 1e3)
    v["d5_max_cp"] = u(np.nanmax(np.abs(rv.d5_grid(d, vin_g, vout_g, rule="longer",
                                                   compensate=True))), 1e3, 2)
    tau = rv.csa_tau(d)
    v["d5_max_cp10"] = u(np.nanmax(np.abs(rv.d5_grid(d, vin_g, vout_g, rule="longer",
                                                     compensate=True, tau_assumed=1.1 * tau))), 1e3, 2)
    v["d5_tau10"] = u((28 - 14) / d.L * 0.1 * tau, 1e3, 2)
    v["d5_ton_tau"] = g(5 / 24 / d.fs / tau, 2)

    # ---------------------------------------------------------- D.6
    a6 = rv.d6_budget(d)
    b6 = rv.d6_budget(d, external=True)
    x6 = rv.d6_budget(d, exact_divider=True)
    p6 = rv.d6_budget(p, external=False)          # primary parts on VREFINT (50 ppm max)
    q6 = rv.d6_budget(p)                          # Rev A: REF35250 on VREF+ (D-26)
    v["d6_e20q"] = u(rv.d6_meets(q6, 20)[0], 1e3)
    v["d6_e5q"] = u(rv.d6_meets(q6, 5)[0], 1e3)
    v["d6_adc_q"] = g(q6["adc_mV"])
    v["d6_div"] = g(a6["divider_pct"])
    v["d6_ref"] = g(a6["ref_pct"])
    v["d6_adc"] = g(a6["adc_mV"])
    v["d6_rss"] = g(a6["rss_pct"])
    v["d6_rss_ext"] = g(b6["rss_pct"])
    v["d6_div_ext"] = g(b6["divider_pct"])
    v["d6_ref_ext"] = g(b6["ref_pct"])
    v["d6_div_exact"] = g(x6["divider_pct"])
    v["d6_ref_p"] = g(p6["ref_pct"])
    v["d6_rss_p"] = g(p6["rss_pct"])
    e20, al20 = rv.d6_meets(a6, 20)
    e5, al5 = rv.d6_meets(a6, 5)
    e20p, _ = rv.d6_meets(p6, 20)
    e20x, _ = rv.d6_meets(b6, 20)
    v["d6_e20"] = u(e20, 1e3)
    v["d6_al20"] = u(al20, 1e3)
    v["d6_e5"] = u(e5, 1e3)
    v["d6_al5"] = u(al5, 1e3)
    v["d6_e20p"] = u(e20p, 1e3)
    v["d6_e20x"] = u(e20x, 1e3)
    v["d6_shunt"] = g(rv.d6_shunt_drift(d))
    v["d6_shunt_p"] = g(rv.d6_shunt_drift(p))

    # ---------------------------------------------------------- D.7
    rin = rv.d7_rin()
    v["d7_rin"] = g(rin)
    f0, z0, q, pk7 = rv.d7_simple(1e-6, 12e-6, 30e-3)
    v["d7_f0"] = u(f0, 1e-3)
    v["d7_z0"] = g(z0)
    v["d7_q"] = g(q)
    v["d7_pk_simple"] = g(pk7)
    f0b, z0b, _, _ = rv.d7_simple(1e-6, 232e-6)
    v["d7_f0b"] = u(f0b, 1e-3)
    v["d7_z0b"] = g(z0b)
    rows = []
    cases = [("ceramics only", dict(bulk=False)), ("bulk, ESR 10 mΩ", dict(esr=0.01)),
             ("bulk, ESR 0.1 Ω", dict(esr=0.1)), ("bulk, ESR 0.3 Ω", dict(esr=0.3)),
             ("bulk, ESR 0.5 Ω", dict(esr=0.5)), ("bulk, ESR 1.5 Ω", dict(esr=1.5))]
    for name, kw in cases:
        cells = []
        for m in (1, 2):
            pkz, fpk = rv.d7_peak(d, cable_m=m, **kw)
            cells.append(f"{pkz:.3f} Ω @ {fpk / 1e3:.0f} kHz | {20 * np.log10(abs(rin) / pkz):.1f} dB")
        rows.append(f"| {name} | " + " | ".join(cells) + " |")
    v["d7_table"] = "\n".join(rows)
    rd, zmm, n = rv.middlebrook_optimum(1e-6, cin_cer_eff(d, 24), d.cin_bulk)
    rd2, zmm2, _ = rv.middlebrook_optimum(2e-6, cin_cer_eff(d, 24), d.cin_bulk)
    v["d7_n"] = g(n)
    v["d7_rd"] = u(rd, 1e3)
    v["d7_zmm"] = u(zmm, 1e3)
    v["d7_rd2"] = u(rd2, 1e3)
    v["d7_zmm2"] = u(zmm2, 1e3)
    # sensitivity: a low-resistance cable and a low-ESR bulk part
    lo = d.with_(r_cable_per_m=5e-3)
    pk_lo, f_lo = rv.d7_peak(lo, esr=0.01)
    v["d7_lo_pk"] = g(pk_lo)
    v["d7_lo_db"] = g(20 * np.log10(abs(rin) / pk_lo))
    pk_lo3, _ = rv.d7_peak(lo, esr=0.3)
    v["d7_lo_pk3"] = g(pk_lo3)
    pk_lo0, _ = rv.d7_peak(lo, bulk=False)
    v["d7_lo_pk0"] = g(pk_lo0)
    # bulk ESR at which the 1 m margin falls to 15 dB (bisection)
    lo_e, hi_e = 0.5, 10.0
    for _ in range(40):
        mid = 0.5 * (lo_e + hi_e)
        if 20 * np.log10(abs(rin) / rv.d7_peak(d, esr=mid)[0]) > 15:
            lo_e = mid
        else:
            hi_e = mid
    v["d7_esr15"] = g(lo_e, 2)

    # ---------------------------------------------------------- input current (D-30)
    ii = sc.iin_sense(p)
    mb = sc.input_shunt_middlebrook(p)
    er, ec = sc.eta_error(p), sc.eta_error(p, calibrated=True)
    v["iin_lo"] = g(ii["at_vin_min"]["i_in"])
    v["iin_hi"] = g(ii["at_vin_max"]["i_in"])
    v["iin_vlo"] = g(ii["at_vin_min"]["v_pin"])
    v["iin_vhi"] = g(ii["at_vin_max"]["v_pin"])
    v["iin_v0"] = g(ii["v_zero"])
    v["iin_k"] = g(ii["volts_per_amp"])
    v["iin_clo"] = g(ii["clip_lo"])
    v["iin_chi"] = g(ii["clip_hi"])
    v["iin_chis"] = g(ii["clip_hi_shunt_hi"])
    v["iin_mb"] = f"{mb['with']['margin_db']:.2f}"
    v["iin_mb0"] = f"{mb['without']['margin_db']:.2f}"
    v["iin_iref"] = g(sc.vref_drive(p)["i_load"] * 1e3)
    v["iin_eta_table"] = "\n".join(
        f"| {n} | {er['parts'][key] * 100:.2f} % | {ec['parts'][key] * 100:.2f} % |"
        for n, key in (("V_OUT", "v_out"), ("I_OUT", "i_out"), ("V_IN", "v_in"), ("I_IN", "i_in")))
    for tag, e in (("raw", er), ("cal", ec)):
        v[f"iin_{tag}_rss"] = f"{e['rss'] * 100:.1f}"
        v[f"iin_{tag}_worst"] = f"{e['worst'] * 100:.1f}"

    # ------------------------------------------------- time-domain simulation
    res = sim.summary(p)
    plots.plot_sim(p, res, plots.outdir())
    rows = []
    for key, name in (("startup", "soft start to 12 V (after the ramp)"),
                      ("up12", "12 V, 1 → 4 A"), ("down12", "12 V, 4 → 1 A"),
                      ("up20", "20 V, 1 → 4 A"), ("down20", "20 V, 4 → 1 A"),
                      ("line", "12 V, 2 A, Vin 24 → 30 V"),
                      ("cc_on", "CV → CC: 6 Ω → 2 Ω at I_set 4 A (to 8 V, from 5 ms after)"),
                      ("cc_off", "CC → CV: 2 Ω → 6 Ω, V_ref ramps 8 → 12 V (settling = ramp)")):
        m = res[key][1]
        st = "in band" if m.t_settle == 0 else f"{m.t_settle * 1e3:.2f} ms"
        # CC -> CV starts from the 8 V CC point: "undershoot" there is the start, not a dip
        un = "— (ramp start)" if key == "cc_off" else f"{m.under_mv:.0f} mV"
        rows.append(f"| {name} | {m.over_mv:.0f} mV | {un} | {st} | "
                    f"{m.ss_err_mv:+.1f} mV | {m.ripple_mv:.1f} mV |")
    v["sim_table"] = "\n".join(rows)
    c = sim.pm_check(p)
    v["sim_pm"] = f"{c['pm']:.1f}"
    v["sim_gm"] = f"{c['gm_db']:.1f}"
    v["sim_fc"] = f"{c['fc'] / 1e3:.2f}"
    v["sim_gm_sim"] = f"{c['gm_sim_db']:.1f}"
    v["sim_os"] = f"{c['os_sim'] * 100:.1f}"
    v["sim_os_lin"] = f"{c['os_lin'] * 100:.1f}"
    v["sim_dip"] = f"{c['dip_sim'] * 1e3:.0f}"
    v["sim_dip_lin"] = f"{c['dip_lin'] * 1e3:.0f}"
    tr = sim.load_step(p, i_set=p.iout_max)
    m = sim.metrics(tr, 12.0, sim.T_UP, sim.T_DOWN)
    v["sim_iset4_err"] = f"{m.ss_err_mv:+.1f}"
    v["sim_iset4_ts"] = f"{m.t_settle * 1e3:.2f}"
    v["sim_icc_min"] = f"{tr.icc.min():.2f}"
    b = sim.current_limit_budget(p, res["cc_on"][0])
    v["sim_irefmax"] = f"{p.i_ref_max:g}"
    v["sim_fcc"] = f"{p.fc_cc:g}"
    v["sim_vtrack"] = f"{p.v_cc_track:g}"
    v["sim_il_pk"] = f"{b['il_avg_pk']:.2f}"
    v["sim_rip2"] = f"{b['ripple_half']:.2f}"
    v["sim_ipk"] = f"{b['i_peak']:.2f}"
    v["sim_trip_min"] = f"{b['trip_min']:.2f}"
    v["sim_clamp_margin"] = f"{b['margin']:.2f}"
    v["sim_gm_nc"] = f"{c['gm_nc_db']:.1f}"
    v["sim_adc"] = f"{p.adc_bits} bit, {p.v_adc_fs:g} V"
    v["sim_pwm"] = f"{p.t_pwm_res * 1e12:.0f}"
    v["sim_iset"] = f"{p.iout_max:g}"
    v["sim_tvin"] = f"{p.t_vin_step * 1e6:.0f}"

    # ---------------------------------------------------------- loops
    f = lp.freq_axis()
    rows = []
    mi = lp.margins(f, lp.current_loop(d, f))
    mi_nc = lp.margins(f, lp.current_loop(d, f, comp_trigger=False))
    mi_lo = lp.margins(f, lp.current_loop(d, f, L=d.L * 0.8, vin=28, kp_vin=24))
    mi_p = lp.margins(f, lp.current_loop(p, f))
    for name, m in (("current, spec (trigger compensation on)", mi),
                    ("current, no trigger compensation", mi_nc),
                    ("current, L −20 %, Vin 28 V (Kp designed at 24 V, nominal L)", mi_lo),
                    ("current, primary parts (INA296)", mi_p)):
        rows.append(f"| {name} | {m.fc / 1e3:.2f} kHz | {m.pm:.1f}° | {m.gm_db:.1f} dB |")
    for r_, vo in ((5.0, 12.0), (1e6, 20.0), (0.25, 1.0)):
        m = lp.margins(f, lp.voltage_loop(d, f, r_load=r_, vout=vo))
        lab = "no load" if r_ > 1e3 else f"{r_:g} Ω"
        rows.append(f"| voltage, {vo:g} V, {lab} | {m.fc / 1e3:.2f} kHz | {m.pm:.1f}° | {m.gm_db:.1f} dB |")
    m4 = lp.margins(f, lp.voltage_loop(d, f, 5.0, 12.0, decimation=4))
    rows.append(f"| voltage, 12 V, 5 Ω, PI every 4th ISR (spec §13) | {m4.fc / 1e3:.2f} kHz | "
                f"**{m4.pm:.1f}°** | {m4.gm_db:.1f} dB |")
    v["loop_table"] = "\n".join(rows)
    v["kp_i"] = g(2 * np.pi * d.fc_i * d.L / 24)
    v["ki_i"] = g(2 * np.pi * d.fc_i * d.L / 24 * 2 * np.pi * d.fc_i / 10)
    v["kv"] = g(2 * np.pi * d.fc_v * cout_eff(d, 12))
    v["kv_i"] = g(2 * np.pi * d.fc_v * cout_eff(d, 12) * 2 * np.pi * d.fc_v / 5)
    bud = lp.phase_budget_current(d)
    v["phase_budget"] = "\n".join(f"| {k} | {val:.1f}° |" for k, val in bud.items())
    v["phase_total"] = g(sum(bud.values()))
    v["pm_budget"] = g(180 - sum(bud.values()))
    v["mi_pm"] = g(mi.pm)
    v["m4_pm"] = g(m4.pm)
    v["mi_lo_pm"] = g(mi_lo.pm)
    v["mi_lo_fc"] = u(mi_lo.fc, 1e-3)
    return v, d, p


# ---------------------------------------------------------------- template
TEMPLATE = r"""# SyncBuck-80 — Phase 1 calculations

> **Generated file.** Do not edit by hand: change `calculations/syncbuck/params.py`
> (or a model) and run `python calculations/build_report.py`. Every number below is
> computed by the `syncbuck` package from one parameter set, and the same values are
> asserted by `calculations/tests/`.
>
> Two parameter sets are used:
> * **spec** — `spec_rev11()`: the values assumed in specification Rev 1.1. Used to
>   reproduce Appendix A and D.
> * **primary** — `primary_parts()`: datasheet values of the primary parts in
>   `docs/parts-shortlist.md`.
>
> Notation: $V_{in}$ input, $V_o$ output, $D$ duty, $f_s = 200$ kHz, $T_s = 1/f_s = 5$ µs,
> $L = 33$ µH, $I_o$ load current. A rendered copy with the same content is in
> `docs/calculations.html`.

## Contents

1. [Circuits](#1-circuits)
2. [Capacitor DC-bias derating](#2-capacitor-dc-bias-derating)
3. [Power stage (Appendix A)](#3-power-stage-appendix-a)
4. [Losses and efficiency (§5.1)](#4-losses-and-efficiency-51)
5. [Review D.1 – D.7](#5-review-d1--d7)
6. [Control loops (§8)](#6-control-loops-8)
7. [Findings](#7-findings)
8. [Assumptions and unverified inputs](#8-assumptions-and-unverified-inputs)

---

## 1. Circuits

**Power stage.** Bench supply → fuse → TVS → ideal-diode reverse-polarity FET → input
bulk (damped electrolytic) and ceramics → synchronous half-bridge → 33 µH inductor →
5 mΩ shunt → polymer + ceramic output capacitors.

![Power stage](figures/power_stage.svg)

**Overcurrent path (D.2).** Shunt → INA296A3 (50 V/V, REF 0.825 V) → blanking RC →
TLV3201 comparator (output low above $V_{trip}$) → SN74LVC1G74 latch via active-low
PRE → SN74LVC2G08 AND gates that force HI and LI of the UCC27282 low. The driver EN pin
is **not** in the fast path (see D.2).

![OCP path](figures/ocp_path.svg)

**Output voltage sense (§7.2).**

![Feedback divider](figures/feedback_divider.svg)

**Input network seen by the converter (D.7).**

![Input network](figures/input_network.svg)

**Cascaded control (§8).** Outer voltage PI sets the inductor-current reference,
clamped between the foldback limit $I_{neg}(V_{in})$ and the ceiling
$\min(I_{cc}, I_{ref,max})$, where $I_{cc}$ comes from the slower CC loop on the user's
$I_{set}$ (D-32); inner current PI drives the duty.

![Control loops](figures/control_loops.svg)

---

## 2. Capacitor DC-bias derating

Class-II ceramics lose capacitance with DC bias. The package models one part as

$$C(V) = \frac{C_{nom}}{1 + \left(V / V_{half}\right)^{n}}, \qquad n = 1.5$$

$V_{half}$ is the bias at which half the nominal value is left. It was fitted so the
model reproduces the spec's own effective values (**UNVERIFIED** against the Murata
SimSurfing / TDK curves — see `WINTER-BREAK-REVIEW.md`):

| Part | $V_{half}$ | Effective at bias | Spec assumption |
|---|---|---|---|
| 10 µF 50 V X7R 1210 (output) | 20 V | «c10_20» µF at 20 V | 5 µF each → 460 µF total |
| 4.7 µF 50 V X7R 1210 (input) | 19.7 V | «c47_24» µF at 24 V | ≈2 µF each → ≈12 µF |

Results: $C_{out,eff}$ = «cout20» µF at 20 V, «cout5» µF at 5 V, «cout1» µF at 1 V;
$C_{in,cer}$ = «cin_cer24» µF and $C_{in}$ = «cin24» µF (with the 220 µF bulk) at 24 V.
The polymer and electrolytic parts are not derated.

---

## 3. Power stage (Appendix A)

Each row: formula → inputs → result (spec value). Source: specification Rev 1.1 §4 and
Appendix A unless noted.

### 3.1 Duty cycle and timing

$$D = \frac{V_o}{V_{in}} \quad\text{(ideal)}, \qquad
D_{real} = \frac{V_o + I_o\,(R_{DS,hot} + R_{DCR} + R_{sh})}{V_{in}}$$

* Maximum duty, 22 → 20 V: $D$ = «dmax» (0.91). With conduction drops at 4 A:
  «dmax_real» (spec parts), «dmax_real_p» (primary parts). The firmware cap is 0.94.
* Minimum duty, 28 → 1 V: $D$ = «dmin»; $t_{on} = D\,T_s$ = «ton_min» ns (≈180 ns).
  This is the HRTIM minimum pulse requirement; at 184 ps resolution it is ≈ 970 counts.
* Minimum off-time, 22 → 20 V: $(1-D)\,T_s$ = «toff_min» µs ideal, «toff_min_real» ns with
  drops. It must cover bootstrap refresh and the ADC sample window.

![Duty and min on/off time](../results/phase1/02_duty_and_min_on_off_time.svg)

### 3.2 Inductor

$$\Delta I_L = \frac{V_o\,(1 - V_o/V_{in})}{f_s\,L}, \qquad
L_{req} = \frac{V_o\,(1 - V_o/V_{in})}{f_s\,\Delta I_{target}}$$

The ripple is largest where $V_o(1 - V_o/V_{in})$ peaks, i.e. at $V_o = V_{in}/2$ with the
highest $V_{in}$: 28 → 14 V.

* $L_{req}$ for 30 % of 4 A at 28 → 14 V: «lreq» µH (29 µH) → 33 µH chosen.
* $\Delta I_L$(28 → 14 V) = «di_max» A (1.06 A, «di_frac» % of 4 A); with $L$ at −20 %
  tolerance: «di_lowL» A.
* $I_{pk} = I_o + \Delta I_L/2$ = «ipk_max» A (4.53 A). Inductor RMS
  $\sqrt{I_o^2 + \Delta I_L^2/12}$ = «irms_l» A.
* §4.2 table: 24 → 20 V: «di_24_20» A / «ipk_24_20» A; 22 → 20 V: «di_22_20» A / «ipk_22_20» A.

Saturation requirement (spec): $I_{sat} \ge 8$ A, above the worst OCP peak (D.2).
Primary XAL1510-333: $I_{sat}$ = 16.7 A, DCR 18.7/20.0 mΩ typ/max (Coilcraft Doc 947 p1).

![Ripple and peak current](../results/phase1/01_ripple_and_peak_current.svg)

### 3.3 Output capacitors

$$\Delta V_C = \frac{\Delta I_L}{8 f_s C_{out}}, \qquad \Delta V_{ESR} = \Delta I_L\,ESR_\parallel,
\qquad f_{LC} = \frac{1}{2\pi\sqrt{L C_{out}}}, \qquad f_{ESR} = \frac{1}{2\pi\,ESR\,C}$$

* $ESR_\parallel$ = «esr_one» mΩ / «n_bulk» = «esr_par» mΩ (two 220 µF polymers).
* At 28 → 14 V with 460 µF: $\Delta V_C$ = «dvc» mV (1.4 mV), $\Delta V_{ESR}$ = «dvesr» mV (8 mV).
  With the derated value at 14 V («cout14» µF): «dvc_der» mV. ESR dominates.
* $f_{LC}$ = «f_lc» Hz (1.3 kHz) at 460 µF; «f_lc1» Hz at 1 V (more ceramic capacitance).
* $f_{ESR}$ = «f_esr» kHz (48 kHz), above the 2 kHz voltage-loop crossover.
* Load step 2.5 A with the voltage loop at $f_c$ = 2 kHz:
  $\Delta V \approx \Delta I / (2\pi f_c C)$ = «dv_step» V (0.43 V).
* Stored energy at 20 V: $\tfrac12 C V^2$ = «e_out» mJ (92 mJ).

### 3.4 Input capacitors

$$I_{C_{in},rms} = \sqrt{D\left(I_o^2 + \frac{\Delta I_L^2}{12}\right) - (D I_o)^2}
\;\xrightarrow{\Delta I_L \to 0}\; I_o\sqrt{D(1-D)}, \qquad
\Delta V_{in} = \frac{I_o\,D(1-D)}{f_s\,C_{in}}$$

* Worst case at $D$ = 0.5, 4 A: «icin» A (2.0 A); including ripple at 24 → 12 V: «icin_rip» A.
  Envelope maximum over the full sweep: «icin_env» A.
* Ripple on 12 µF ceramics: «dvin» V (0.42 V) — the ceramics carry the switching current;
  the bulk part is there for damping (D.7) and energy (D.1).

![Cin RMS current](../results/phase1/03_input_cap_rms_current.svg)

### 3.5 Switch node, bootstrap and miscellany

$$f_{ring} = \frac{1}{2\pi\sqrt{L_{loop} C_{oss}}}, \qquad Z_0 = \sqrt{L_{loop}/C_{oss}},
\qquad \Delta V_{ring} \approx I\,Z_0, \qquad P_{snub} = C_{snub}\,V_{in}^2 f_s$$

* $L_{loop}$ = 3 nH (layout target), $C_{oss}$ = 400 pF: $f_{ring}$ = «f_ring» MHz (145 MHz),
  $Z_0$ = «z_ring» Ω, overshoot ≈ «v_ring» V at 4 A (11 V). Primary FET ($C_{oss}$ 430 pF
  max): «f_ring_p» MHz, «v_ring_p» V at 4.5 A.
* RC snubber 1.2 nF at 24 V: «p_snub» W (0.14 W), fitted only if T-07 shows ringing.
* Bootstrap (TI SLUA618A eq. 31):
  $C_{bst,min} = \dfrac{Q_g + I_{HB}\,t_{on,max}}{\Delta V_{bst}}$ with 3 V droop:
  «c_bst» nF (≈8 nF) spec, «c_bst_p» nF primary → 100 nF fitted (> 10×).
* Short-circuit $di/dt = V_{in}/L$ = «didt_short» A/µs at 24 V into a shorted output.
* Full-load input current $P_o / (V_{in,min}\,\eta)$ = «iin_fl» A (3.9 A).
* Converter input resistance $R_{in} = -V_{in}^2/P_{in}$ = «rin» Ω at 22 V, 85 W.
* Feedback divider 56 k / 10 k: ratio «k_div», «v_adc20» V at 20 V, Thevenin «r_th» kΩ;
  with 100 Ω + 1 nF the filter pole is $1/(2\pi (R_{th}+R_f) C_f)$ = «f_fb» kHz
  (18.5 kHz), costing «ph_fb»° at 2 kHz.
* Digital delay $1.5\,T_s$: $360° \cdot f_c \cdot 1.5 T_s$ = «ph_delay»° at 10 kHz.

---

## 4. Losses and efficiency (§5.1)

The **spec** column is the §5.1 table exactly as written ($I = I_o$, no ripple,
$D = V_o/V_{in}$, $R_{DS}$ hot = 10 mΩ). The **refined** column, used for the maps,
changes four things:

1. RMS currents include ripple: $I_{HS,rms}^2 = D\,(I_o^2 + \Delta I^2/12)$.
2. Switching overlap uses the actual edge currents: $\tfrac12 V_{in}\,t_{r/f}\,f_s\,(I_{pk} + \max(I_{vl},0))$.
3. Coss and $Q_{rr}$ losses count only if the valley current is positive. In forced CCM
   at light load the current reverses, so the high-side FET turns on into a body
   diode of its own — soft turn-on.
4. Core + AC loss scales as $(\Delta I / \Delta I_{ref})^{2.2}$ from the spec's 0.15 W at
   24 → 20 V (exponent is an **ASSUMPTION**; replace with the Coilcraft loss calculator).

All at 24 → 20 V, 4 A, snubber included, in W:

| Loss | spec (table) | refined (spec parts) | refined (primary parts) |
|---|---|---|---|
«loss_table»

Without the optional snubber: refined η = «eta_d» % (spec parts), «eta_p» % (primary,
«pt_p» W). Other points (primary): 24 → 5 V, 1 A: «eta_5_1» %; 28 → 1 V, 4 A: «eta_1_4» %.
The ≥ 94 % full-load target holds with margin; the 1 V corner is dominated by fixed
losses (0.6 W auxiliary).

![Loss breakdown](../results/phase1/04_loss_breakdown_primary.svg)

![Efficiency map](../results/phase1/05_efficiency_map_primary.svg)

---

## 5. Review D.1 – D.7

Each subsection gives the spec's derivation, an independent re-derivation, and the
finding. Values printed in the spec are in parentheses.

### D.1 Energy return during down-programming

A 20 → 5 V step at no load in forced CCM moves the output energy back to the input:

$$E = \tfrac12 C_{out}\left(V_1^2 - V_2^2\right) = \tfrac12 \cdot 460\,\mu\text{F}\,(20^2 - 5^2)
= «d1_e»\ \text{mJ}\ (86\ \text{mJ})$$

Using the derated $C(V)$ instead: $E = \int_{5}^{20} C(v)\,v\,dv$ = «d1_e_der» mJ (more
ceramic capacitance at low voltage).

If nothing limits the return, it all lands in $C_{in}$ = 232 µF:

$$V_{in,final} = \sqrt{V_0^2 + 2E/C_{in}}$$

→ «d1_v24» V from 24 V (36.3 V) and «d1_v28» V from 28 V (39.1 V). Both exceed the 32 V
hardware OVP and approach the TVS breakdown (36.7 V min), so the fix (C-2) is needed.

**Fix in Rev 1.1:** limit the negative inductor current to −1 A and fold it back to 0 A
as $V_{in}$ goes from 29 → 30 V:

$$I_{neg}(V_{in}) = -1\,\text{A}\cdot \operatorname{clip}\!\left(\frac{30 - V_{in}}{30 - 29}, 0, 1\right)$$

Buffer energy between $V_0$ and 29 V: $\tfrac12 C_{in}(29^2 - V_0^2)$ = «d1_b24» mJ from
24 V (31 mJ), «d1_b28» mJ from 28 V (6.6 mJ). Slew at −1 A: $I/C$ = «d1_slew» V/ms
(2.2 V/ms). Drain-time bound $E / P_{aux}$ = «d1_drain» ms (144 ms).

**Time-domain check (independent).** An average model, solved with `scipy.solve_ivp`
(LSODA), with these assumptions:

* ideal current loop, $I_L = I_{ref}$;
* $I_{ref} = C\,\dot V_{ref} + K_v (V_{ref} - V_o)$, clamped to $[I_{neg}(V_{in}), I_{out,max}]$;
* 10 ms reference ramp;
* the bench supply sources but cannot sink;
* aux load 0.6 W plus the converter's own losses;
* derated capacitances.

| Start $V_{in}$ | Foldback | Peak $V_{in}$ | Time to 5 V |
|---|---|---|---|
| 24 V | yes | «d1_pk24f» V | «d1_ts24f» ms |
| 28 V | yes | «d1_pk28f» V | «d1_ts28f» ms |
| 24 V | no (−4 A) | «d1_pk24n» V | «d1_ts24n» ms |
| 28 V | no (−4 A) | «d1_pk28n» V | — |

**Finding:** with foldback, $V_{in}$ is held just under 30 V. That is below the 31 V firmware
OVP, so the ladder in §2.1 holds.

**Input-voltage ladder** (D-34):

| Level | V |
|---|---|
| Maximum operating input | 28 |
| Energy-return foldback | 29 → 30 |
| Firmware input OVP | 31 |
| MCU comparator trip (COMP7) | 32 |
| U1 disconnect, R55/R56 (worst low / nominal / worst high) | «ov_lo» / «ov_nom» / «ov_hi» |
| U1 reconnect (typ) | «ov_fall» |
| TVS minimum breakdown | 36.7 |

U1 senses VIN_CD (SW taps VSNS), which board-side energy return reaches through Q4. Its
worst-case low stays above the 30 V foldback end.
 The step completes within the 200 ms target
(T-19). Without foldback, the model reproduces the spec's ≈36 / 39 V (slightly lower
because of losses).

![D.1](../results/phase1/06_D1_down_programming.svg)

### D.2 Overcurrent delay and worst-case peak

$$I_{pk} = I_{trip}(1 + \text{tol}) + \frac{V_{in,max} - V_o}{L_{min}}\,t_{total}, \qquad
\tau_{amp} = \frac{1}{2\pi\,BW}$$

With $I_{trip}$ = 6 A + 3 % = «d2_trip» A. The steepest current rise is 28 V into a 14 V
output with $L$ at −20 % = «d2_didt» A/µs. The amplifier lag is a first-order
approximation, which is acceptable because the 0.27 V/µs ramp (=«d2_ramp» V/µs) is far
below the 2 V/µs slew rate.

Spec chain ($\tau$ = «d2_tau» ns for 400 kHz):

| Stage | Delay (ns) | Basis |
|---|---|---|
«d2_tab_spec»

→ $t$ = «d2_t» µs, $I_{pk}$ = «d2_pk» A (0.72 µs, 7.0 A). A time-domain simulation of
the same chain (two cascaded lags plus fixed delays) gives «d2_pk_sim» A at «d2_t_sim» µs.

**Finding (major):** the spec assumes 50 ns for "driver enable → outputs low". The
UCC27282 datasheet (SNVSAQ5B, p5, Electrical Characteristics) gives
$t_{DIS}$ = **1.5 µs typ** from EN low to outputs disabled (EN exists only on the
DRC/VSON-10 package). With that value, the chain is «d2_t_en» µs and $I_{pk}$ =
**«d2_pk_en» A > 8 A**: the inductor saturation requirement is violated.

**Fix (decision D-03):** the latch gates HI and LI through an SN74LVC2G08. The driver
then turns off through its normal input path, $t_{DHFF}$ 30 ns max (p6). Primary chain
(INA296A3, $\tau$ = «d2_tau_p» ns):

| Stage | Delay (ns) | Basis |
|---|---|---|
«d2_tab_p»

→ $t$ = «d2_t_p» µs, $I_{pk}$ = «d2_pk_p» A. The HRTIM also gets the fault on FLT1
(9/20 ns typ/max, DS12288 Table 60 p135) as a second, independent turn-off path.

![D.2](../results/phase1/07_D2_ocp_delay.svg)

### D.3 Hot-plug ringing and TVS timing

Plugging the cable onto the ceramics ($L$ = 1 µH, $C$ = 12 µF) gives an undamped LC step
response:

$$v(t) = V_{start} + V_{step}\,(1 - \cos\omega t), \qquad \omega = 1/\sqrt{LC}$$

$f_0$ = «d3_f» kHz. The time spent between 32 V (OVP) and 37 V (TVS) is «d3_dt» µs for a
24 V step on 24 V (spec ≈0.9 µs), or «d3_dt0» µs for a true hot-plug from 0 V.
**Finding:** the spec's formula label is ambiguous about $V_{start}$; both cases are
under 1 µs, so the conclusion stands that the TVS, not firmware, must handle this.
Static margin $(60 - 53.3)/60$ = «d3_static» % (≈12 %). Dynamic stress
53.3 + 11 = «d3_dyn» V, which is why the 80 V fallback FET is kept (§4.5).

### D.4 Current-sense gain and reference

$$k = G\,R_{sh},\quad I_{min} = -\frac{V_{REF}}{k},\quad
I_{max} = \frac{V_{FS} - V_{hr} - V_{REF}}{k},\quad
\text{LSB} = \frac{V_{FS}}{2^{12} k},\quad V_{trip} = V_{REF} + I_{trip}\,k$$

| | Rev 1.0 (G = 20, REF 1.65 V) | Rev 1.1 (G = 50, REF 0.825 V) |
|---|---|---|
| $k$ (V/A) | «d4a_k» | «d4b_k» |
| Range (A) | «d4a_min» … «d4a_max» | «d4b_min» … «d4b_max» |
| LSB (mA) | «d4a_lsb» | «d4b_lsb» |
| $V_{trip}$ at 6 A (V) | «d4a_trip» | «d4b_trip» |
| Swing used to 6 A (V) | «d4a_sw» | «d4b_sw» |

**Findings.** (1) C-6 says Rev 1.0 used "≈0.7 V of swing"; the swing to the 6 A trip is
«d4a_sw» V (0.7 V corresponds to the 7 A peak). This is wording only. (2) The INA240/INA296
output swing to VS is 50 mV typ but **200 mV max** (SBOS662C p5): the worst-case range
becomes «d4_max_wc» A, still above the 7 A peak. (3) Offset ±25 µV max → «d4_off» mA
(spec), ±10 µV (INA296A3) → «d4_off_p» mA.

### D.5 Current-sampling error

A first-order lag $\tau$ follows a ramp of slope $m$ with a delay $\tau$:
$y(t) \approx x(t - \tau)$, so sampling at the midpoint of a segment reads

$$\varepsilon \approx -m\,\tau, \qquad m_{on} = \frac{V_{in} - V_o}{L},\quad m_{off} = -\frac{V_o}{L}$$

Rev 1.1 samples at the middle of the **longer** interval and delays the trigger by
$\tau$ (compensation). The package also computes the **exact** steady-state response
of the lag to the triangle: piecewise exponentials, iterated six periods. That matters
when an interval is only a few $\tau$ long (24 → 5 V on-time = «d5_ton_tau» $\tau$).

Error in mA at 2 A, $\tau$ = 398 ns:

| Point | Sampled in | first-order | exact | exact, compensated |
|---|---|---|---|---|
«d5_table»

Full range (Vin 22–28 V × Vout 1–20 V), maximum |error|:

* Rev 1.0 rule (mid on-time), uncompensated: «d5_max_on» mA
* Rev 1.1 rule, uncompensated: «d5_max_lg» mA exact («d5_max_fo» mA first-order)
* Rev 1.1 rule, compensated: «d5_max_cp» mA (edge-transient residual)
* Compensated with $\tau$ mis-measured by +10 %: «d5_max_cp10» mA; the spec's
  bound $m\,0.1\tau$ = «d5_tau10» mA (≤ 17 mA)

Budget: ±(0.5 % + 10 mA) = ±30 mA at 4 A.

**Findings.** (1) §7.1 says "up to ≈0.23 A" for the uncompensated Rev 1.1 rule. That
0.23 A is the **Rev 1.0** (mid on-time, 24 → 5 V) number; under Rev 1.1 the maximum is
≈«d5_max_fo» mA first-order / «d5_max_lg» mA exact. (2) The exact response is smaller
than the first-order estimate when the interval is short. (3) Compensation works:
the residual is well inside the budget, but it depends on measuring $\tau$ (T-20). The
INA240 datasheet's 9.6 µs settling time does not fit a pure 400 kHz single pole.

![D.5](../results/phase1/08_D5_sampling_error.svg)

### D.6 ADC accuracy budget

$$\varepsilon_{div} = 2\,TC_R\,\Delta T, \qquad \varepsilon_{ref} = TC_{ref}\,\Delta T, \qquad
\varepsilon_{ADC} = \frac{\text{INL}\cdot V_{FS}/2^{12}}{k_{div}}, \qquad
\varepsilon_{tot} = \sqrt{\varepsilon_{div}^2 + \varepsilon_{ref}^2}\cdot V_o + \varepsilon_{ADC}$$

$\Delta T$ = 40 °C, INL 2 LSB, $k_{div}$ = «k_div».

| | Internal (VREFINT, 25 ppm R) | External (10 ppm ref, 10 ppm R) |
|---|---|---|
| Divider | «d6_div» % | «d6_div_ext» % |
| Reference | «d6_ref» % | «d6_ref_ext» % |
| RSS | «d6_rss» % | «d6_rss_ext» % |
| ADC (INL) | «d6_adc» mV | «d6_adc» mV |
| Total at 20 V vs ±«d6_al20» mV | «d6_e20» mV | «d6_e20x» mV |

**Findings.**

1. With internal VREFINT the budget misses by about 1 mV, and only at the top of the
   range: «d6_e20» mV against «d6_al20» mV at 20 V. At 5 V it meets the target
   («d6_e5» mV against «d6_al5» mV).
2. The exact divider sensitivity is $(1-k)(\delta R_2 - \delta R_1)$, which gives
   «d6_div_exact» %, not 0.20 %.
3. DS12288 Table 20 (p87) gives VREFINT TCoeff 30 typ / **50 max** ppm/°C. At 50 ppm
   the reference term is «d6_ref_p» % and the total at 20 V is «d6_e20p» mV. The external
   reference (C-7) is therefore justified.
4. Rev A (D-24, D-26): VOUT_SNS ratio 0.0991 and VREF+ = REF35250 (12 ppm/°C max), 2.5 V
   full scale. ADC term «d6_adc_q» mV; total «d6_e5q» mV at 5 V (vs 30) and «d6_e20q» mV
   at 20 V (vs 60). The external reference is fitted, not optional.

Shunt drift: «d6_shunt» % at 50 ppm/°C and 60 °C rise (spec). The fitted BVT-I-R005-1.0
(D-39) is 0 ± 50 ppm/K but only over 20–60 °C, so the model keeps ±75 ppm/°C →
«d6_shunt_p» %; calibrate hot.

### D.7 Input-filter stability (Middlebrook)

The converter's negative incremental input resistance is

$$R_{in} = -\frac{V_{in}^2}{P_{in}} = «d7_rin»\ \Omega \quad (22\ \text{V}, 85\ \text{W})$$

The filter output impedance must stay well below $|R_{in}|$ (spec: ≥ 15 dB margin). The
model is

$$Z_{out} = (R_c + sL_c)\ \|\ \left(ESR_{cer} + \tfrac{1}{sC_{cer}}\right)\ \|\
\left(ESR_b + sESL_b + \tfrac{1}{sC_b}\right)$$

with 1 µH/m and 30 mΩ/m per metre of cable (both **ASSUMPTIONS**; measure the bench
leads in T-06).

Spec method, ceramics only: $f_0$ = «d7_f0» kHz, $Z_0 = \sqrt{L/C}$ = «d7_z0» Ω,
$Q = Z_0/R$ = «d7_q», peak ≈ $Z_0 Q$ = «d7_pk_simple» Ω. With the 220 µF bulk:
$f_0$ = «d7_f0b» kHz, $Z_0$ = «d7_z0b» Ω.

Full impedance, peak and margin $20\log_{10}(|R_{in}|/|Z|_{pk})$:

| Case | 1 m cable | margin | 2 m cable | margin |
|---|---|---|---|---|
«d7_table»

Optimum damping (Erickson & Maksimović, *Fundamentals of Power Electronics*, 2nd ed.,
§10.4.1), with a series $R_d$–$C_d$ branch, $n = C_d/C$ = «d7_n»:

$$R_{d,opt} = R_0\sqrt{\frac{(2+n)(4+3n)}{2n^2(4+n)}}, \qquad
\lVert Z_o\rVert_{mm} = R_0\sqrt{\frac{2(2+n)}{n^2}}, \qquad R_0 = \sqrt{L/C}$$

→ $R_{d,opt}$ = «d7_rd» mΩ, $\lVert Z\rVert_{mm}$ = «d7_zmm» mΩ (1 m); «d7_rd2» mΩ /
«d7_zmm2» mΩ (2 m).

**Findings.**

1. Ceramics only, the margin is ≈ 6 dB. The bulk part is required, as the spec says.
2. With bulk ESR in the 0.1–0.5 Ω window, the peak is the ceramic resonance
   (≈ 47 kHz with 1 m, ≈ 34 kHz with 2 m), damped by the bulk branch. It is not the
   10 kHz cable–bulk resonance; that one only dominates with a very low-ESR bulk part.
3. The whole 0.1–0.5 Ω window passes with ≥ 20 dB margin.
4. The spec's warning not to fit low-ESR polymer is **not supported by this model**.
   With 30 mΩ/m a 10 mΩ part passes with > 30 dB. Even with a 5 mΩ/m cable the peak is
   «d7_lo_pk» Ω with 10 mΩ ESR («d7_lo_db» dB) against «d7_lo_pk3» Ω with 0.3 Ω ESR;
   ceramics alone reach «d7_lo_pk0» Ω. The 220 µF bulk *capacitance* is what keeps
   $|Z|$ far below $|R_{in}|$; its ESR hardly matters below ≈ 1 Ω. A damping resistor
   is therefore optional: fit a footprint and decide after T-06.
5. Above ≈ «d7_esr15» Ω ESR the 15 dB margin is lost. A cold electrolytic has a much
   higher ESR, so check the ESR at 0 °C.

![D.7](../results/phase1/09_D7_input_filter_impedance.svg)

### Input current sensing (D-30, Rev A parts)

R53 (5 mΩ) sits after Q3 and ahead of every VIN capacitor:
ISNS_IN = «iin_v0» V + «iin_k» V/A × I_in. Range «iin_clo» to +«iin_chi» A at 2.5 V full
scale (+«iin_chis» A with the shunt high).

* Full load (20 V, 4 A): «iin_lo» A at 22 V in («iin_vlo» V at the pin), «iin_hi» A at
  28 V in («iin_vhi» V). No clipping.
* Middlebrook, 1 m cable: «iin_mb» dB with the shunt in the source path, «iin_mb0» dB without.
* REF35250 load: unchanged at «iin_iref» mA (CSA_REF is driven by U5).

Measured efficiency = (V_OUT I_OUT) / (V_IN I_IN) at 24 V → 20 V, 4 A. The reference
cancels in the ratio. Pin is taken at VIN, so F1, Q3 and R53 losses are outside it.

| Channel | Uncalibrated | Gain and zero calibrated |
|---|---|---|
«iin_eta_table»
| **Efficiency, RSS** | **«iin_raw_rss» %** | **«iin_cal_rss» %** |
| Efficiency, worst-case sum | «iin_raw_worst» % | «iin_cal_worst» % |

Errors are relative to the reading. The ADC term uses the datasheet total unadjusted
error (6.6 LSB) in both columns. This is a trend indicator; quote efficiency from bench meters.

---

## 6. Control loops (§8)

**Current loop.** Inductor current to duty: $G_{id}(s) = V_{in}/(sL)$ (an integrator
above the LC pole, because the output impedance is low compared with $sL$ at 10 kHz).
The loop includes:

$$T_i(s) = \underbrace{K_p\left(1 + \frac{\omega_z}{s}\right)}_{PI}\cdot
\frac{V_{in}}{sL}\cdot\underbrace{\frac{1}{1 + s\tau_a}}_{\text{amplifier}}\cdot
\underbrace{e^{-s(1.5T_s + \tau_a)}}_{\text{delay + trigger comp.}}$$

$K_p = \omega_c L / V_{in}$ = «kp_i» (duty/A) for $f_c$ = 10 kHz, $\omega_z = \omega_c/10$
→ $K_i = K_p\omega_z$ = «ki_i» /s. Analytic phase budget at 10 kHz:

| Term | Lag |
|---|---|
«phase_budget»
| **Total** | **«phase_total»°** → PM ≈ «pm_budget»° |

**Voltage loop.** The closed current loop drives the output impedance:

$$T_v(s) = K_v\left(1 + \frac{\omega_{zv}}{s}\right)\cdot \frac{T_i}{1 + T_i}\cdot Z_o(s)\cdot
\frac{1}{1 + s/\omega_{fb}}\cdot e^{-s\,(N-1)T_s/2}$$

Here $Z_o = R \parallel (ESR + 1/sC_b) \parallel 1/(sC_{cer})$ and
$K_v = \omega_{cv} C_{out}$ = «kv» A/V for $f_{cv}$ = 2 kHz, with $\omega_{zv} = \omega_{cv}/5$.
$N$ is the decimation (1 = the voltage PI runs every ISR). Both PIs run in the same
ISR, so the 1.5 $T_s$ sample-compute-PWM delay is already inside $T_i$; decimation adds
only the hold of $I_{ref}$ over $N$ periods (D-32; the model used to add 1.5 $N T_s$).
Margins are found
numerically (`loops.margins`, first unity crossing, first −180° crossing above it):

| Loop | $f_c$ | PM | GM |
|---|---|---|---|
«loop_table»

**Finding (current loop):** the §8.2 feed-forward is *additive*
($D_{ff} = V_o/V_{in}$); it does not normalise the loop gain. The loop gain therefore
scales with $V_{in}/L$. If the loop is designed at 24 V with nominal $L$, then at 28 V
with $L$ at −20 % the crossover moves to «mi_lo_fc» kHz and the PM falls to
«mi_lo_pm»° (< 45°). Fix: design $K_p$ at $V_{in,max}$, $L_{min}$, or scale $K_p$ by
$1/V_{in}$ measured (gain scheduling, one multiply per ISR).

**Finding (voltage loop), corrected by D-32:** running the voltage PI every 4th ISR (as
spec Rev 1.0 §13 did) adds only the 1.5 $T_s$ hold of $I_{ref}$: PM «m4_pm»°, not
42°. The PI still runs every ISR (a few multiply-adds); the decimated option is
acceptable.

![Current loop Bode](../results/phase1/10_bode_current_loop.svg)

![Voltage loop Bode](../results/phase1/11_bode_voltage_loop.svg)

### Time-domain simulation (primary parts)

`syncbuck.sim` is a cycle-averaged simulation of the controller `loops.py` models:
**cascaded average current mode** (not voltage mode), both PIs every ISR, one period of
computation plus the PWM hold, ADC quantisation («sim_adc»), PWM resolution
«sim_pwm» ps (HRTIM; datasheet page UNVERIFIED), $K_{p,i} \propto 1/V_{in}$ measured and
$K_v \propto C_{out}(V_{set})$ (D-08), plus the spec §8.1 feed-forward, current clamp and
anti-windup, and the D-32 current limiting (inner clamp «sim_irefmax» A, CC loop at
«sim_fcc» Hz, $V_{ref}$ held «sim_vtrack» V above $V_{out}$ while limited, then ramped
back at the soft-start slew). Assumptions: $I_{set}$ = «sim_iset» A, ideal load edges, «sim_tvin» µs
input rise time. Switching ripple, dead time, ADC noise and INL are not modelled, so the
steady-state error shows only quantisation, not accuracy (see D.6). Settling is to ±1 %.

| Event | Overshoot | Undershoot | Settling | Steady-state error | Limit cycle p-p |
|---|---|---|---|---|---|
«sim_table»

Against the linear model (12 V): `loops.py` gives PM «sim_pm»°, GM «sim_gm» dB at
«sim_fc» kHz.

| Check | Simulation | `loops.py` model |
|---|---|---|
| 100 mV reference-step overshoot, 5 Ω | «sim_os» % | «sim_os_lin» % |
| 1 → 4 A dip | «sim_dip» mV | «sim_dip_lin» mV |
| Gain margin | «sim_gm_sim» dB | «sim_gm» dB («sim_gm_nc» dB without the trigger shift, which the simulation does not model) |

The overshoot (unquantised; 0.1 V is only 12 ADC LSBs) is what ≈ 66° of phase margin
with a PI zero at $f_c/5$ gives. Before D-32 `loops.voltage_loop` added a second 1.5 $T_s$
delay to the outer loop and gave 12.2 dB; with it removed the two agree within 0.5 dB,
also with the voltage PI every 4th ISR.

**Current limit (D-32).** Before D-32 the $I_{ref}$ clamp was $I_{set}$ itself: with
$I_{set}$ = 4 A and a 4 A load, no current was left to recharge $C_{out}$ after a step
and $V_{out}$ stayed ≈ 360 mV low. Now the clamp is fixed at «sim_irefmax» A and
$I_{set}$ acts through the CC loop: the same 1 → 4 A step at $I_{set}$ = 4 A settles in
«sim_iset4_ts» ms with «sim_iset4_err» mV steady-state error, and the CC ceiling dips
only to «sim_icc_min» A. Clamp against the OCP trip: peak average $I_L$ in the CV → CC
transient «sim_il_pk» A + half the worst ripple «sim_rip2» A (28 V, D = 0.5, L −20 %)
= «sim_ipk» A, against the lowest trip «sim_trip_min» A: margin «sim_clamp_margin» A.

![Soft start](../results/phase1/12_sim_startup.svg)

![Load steps](../results/phase1/13_sim_load_step.svg)

![Line step](../results/phase1/14_sim_line_step.svg)

![Simulation against the linear model](../results/phase1/15_sim_vs_linear.svg)

---

## 7. Findings

| # | Item | Spec says | Independent result | Severity |
|---|---|---|---|---|
| F1 | D.2 driver EN delay | 0.05 µs | 1.5 µs typ (UCC27282 p5) → «d2_pk_en» A > 8 A | **major**, fixed by gating HI/LI |
| F2 | §13 voltage-PI decimation | every 4th ISR | PM «m4_pm»° (corrected by D-32; was 42.4°) | none |
| F3 | §7.1 uncompensated sampling error | ≈0.23 A | ≈«d5_max_fo» mA (Rev 1.1 rule) | wording |
| F4 | D.6 internal reference | fails the target | misses only at 20 V by ~1 mV; VREFINT 50 ppm max → «d6_e20p» mV | low, keeps C-7 |
| F5 | D.6 divider term | 0.20 % | «d6_div_exact» % exact | low |
| F6 | D.4 C-6 wording | ≈0.7 V | «d4a_sw» V to the 6 A trip | wording |
| F7 | D.4 swing | VS − 50 mV | VS − 200 mV max → «d4_max_wc» A | low |
| F8 | D.7 peak location | ≈10 kHz | ≈34–47 kHz (ceramic resonance) for ESR in the window | low |
| F9 | D.3 formula label | — | 0.88 µs (24 V on 24 V) vs 0.81 µs (from 0 V) | wording |
| F10 | Nucleo VREF+ | 3.3 V regulator | JP8 default: TL1431 shunt reference (UM2505 §7.6.3 p24) | medium |
| F11 | Bulk cap ESR window | 0.1–0.5 Ω needed | any ESR from 10 mΩ to ≈ 1.6 Ω keeps ≥ 15 dB (model); window not required, $R_d$ optional | low |
| F13 | §8.2 current-loop gain vs $V_{in}$, $L$ tolerance | PM ≥ 45° | «mi_lo_pm»° at 28 V, $L$ −20 % (designed at 24 V) | medium |
| F12 | Shunt TC | ≤ 50 ppm/°C | BVT-I-R005 0 ± 50 ppm/K (20–60 °C only), 75 ppm modelled (D-39) | low |

---

## 8. Assumptions and unverified inputs

* Ceramic derating parameters ($V_{half}$, $n$): fitted to the spec's assumptions — **UNVERIFIED**.
* $R_{DS(on)}$ hot = 1.5 × max at 25 °C for the primary FET — **ASSUMPTION** (read the
  datasheet's normalised $R_{DS(on)}$ vs $T_j$ diagram).
* Core-loss exponent 2.2 on ripple — **ASSUMPTION**.
* Cable 1 µH/m, 30 mΩ/m — **ASSUMPTION**, measure.
* Bulk electrolytic ESL 15 nH — **ASSUMPTION**.
* Current loop treated as ideal in D.1 (10 kHz ≫ 10–100 ms events).
* Amplifier modelled as a single pole of the datasheet bandwidth (typ, no min given).
* Comparator delay includes ~75 ns for 20 mV overdrive at 0.27 V/µs — **ASSUMPTION**,
  measure in T-09.
* Every datasheet value and page is in `docs/parts-shortlist.md`.
"""


def render(v):
    def rep(m):
        k = m.group(1)
        if k not in v:
            raise KeyError(k)
        return str(v[k])
    return re.sub(r"«(\w+)»", rep, TEMPLATE)


# ---------------------------------------------------------------- HTML
CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;max-width:980px;
margin:2rem auto;padding:0 1.2rem;line-height:1.55;color:#1d1d1f;background:#fff}
h1{border-bottom:2px solid #257de0;padding-bottom:.3rem}
h2{border-bottom:1px solid #ddd;padding-bottom:.2rem;margin-top:2.4rem}
table{border-collapse:collapse;margin:1rem 0;font-size:.92rem}
th,td{border:1px solid #d0d0d0;padding:.35rem .6rem;text-align:left;vertical-align:top}
th{background:#f3f6fa}
blockquote{border-left:4px solid #257de0;margin:1rem 0;padding:.4rem 1rem;background:#f6f9fd}
code{background:#f2f2f2;padding:.05rem .3rem;border-radius:3px}
figure{margin:1.2rem 0;text-align:center} figure svg,figure img{max-width:100%;height:auto}
.MathJax{font-size:1.02em!important}
"""


def to_html(md_text: str) -> str:
    import markdown

    def fig(m):
        alt, path = m.group(1), m.group(2)
        f = (DOCS / path).resolve()
        if f.suffix == ".svg" and f.parent == FIG.resolve():
            svg = f.read_text(encoding="utf-8")
            svg = svg[svg.index("<svg"):]
            return f'<figure>{svg}<figcaption>{alt}</figcaption></figure>'
        png = f.with_suffix(".png")
        data = base64.b64encode(png.read_bytes()).decode()
        return (f'<figure><img alt="{alt}" src="data:image/png;base64,{data}">'
                f'<figcaption>{alt}</figcaption></figure>')

    md_text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", fig, md_text)
    body = markdown.markdown(
        md_text, extensions=["tables", "toc", "pymdownx.arithmatex"],
        extension_configs={"pymdownx.arithmatex": {"generic": True}})
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SyncBuck-80 — Phase 1 calculations</title>
<style>{CSS}</style>
<script>window.MathJax={{tex:{{inlineMath:[['\\\\(','\\\\)']],displayMath:[['\\\\[','\\\\]']]}},
options:{{processHtmlClass:'arithmatex'}}}};</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"
integrity="sha384-KKWa9jJ1MZvssLeOoXG6FiOAZfAgmzsIIfw8BXwI9+kYm0lPCbC6yTQPBC00F1/L" crossorigin="anonymous"></script>
</head><body>
{body}
</body></html>
"""


def main():
    circuits.make_all(FIG)
    v, d, p = compute()
    md = render(v)
    (DOCS / "calculations.md").write_text(md, encoding="utf-8", newline="\n")
    (DOCS / "calculations.html").write_text(to_html(md), encoding="utf-8", newline="\n")
    print("wrote", DOCS / "calculations.md", "and", DOCS / "calculations.html")


if __name__ == "__main__":
    main()
