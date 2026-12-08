"""Phase-1 figures, saved to results/phase1/ (PNG + SVG)."""
from __future__ import annotations

import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import os as _os
_os.environ.setdefault("SOURCE_DATE_EPOCH", "1796601600")  # reproducible SVG date
import matplotlib as _mpl
_mpl.rcParams["svg.hashsalt"] = "syncbuck"  # reproducible SVG ids
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from . import loops as lp  # noqa: E402
from . import review as rv  # noqa: E402
from . import sim  # noqa: E402
from .losses import loss_breakdown, spec_loss_table  # noqa: E402
from .params import Design  # noqa: E402
from .sweep import sweep  # noqa: E402

# categorical order (fixed, never cycled)
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK = "#191919"
INK2 = "#666666"
GRID = "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 9.5,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "axes.titlesize": 10.5,
    "axes.titleweight": "bold", "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2.0,
    "xtick.color": INK2, "ytick.color": INK2, "legend.frameon": False,
})


def outdir(path=None) -> Path:
    if path is None:
        path = Path(__file__).resolve().parents[2] / "results" / "phase1"
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _save(fig, name, out):
    fig.tight_layout()
    paths = []
    for ext in ("png", "svg"):
        p = out / f"{name}.{ext}"
        fig.savefig(p, metadata={"Date": None} if ext == "svg" else None)
        paths.append(p)
    plt.close(fig)
    return paths[0]


def _vin_lines(ax, x, ys, vins, fmt="Vin = {:g} V", **kw):
    for k, (vi, y) in enumerate(zip(vins, ys)):
        ax.plot(x, y, color=C[k], label=fmt.format(vi), **kw)


# --------------------------------------------------------------------- sweep
def plot_ripple_peak(d: Design, s, out):
    g = s["grid"]
    k4 = -1  # Iout = 4 A
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    _vin_lines(ax[0], g.vout, s["di"][:, :, k4], g.vin)
    ax[0].axhline(d.ripple_target * d.iout_max, color=INK2, ls="--", lw=1)
    ax[0].text(1, d.ripple_target * d.iout_max + 0.02, "30 % of 4 A target", color=INK2, fontsize=8)
    ax[0].set(xlabel="Vout (V)", ylabel="ripple dI_L p-p (A)", title="Inductor ripple (L = %.0f uH)" % (d.L * 1e6))
    ax[0].legend()
    _vin_lines(ax[1], g.vout, s["ipk"][:, :, k4], g.vin)
    ax[1].axhline(d.i_trip, color=C[7], ls="--", lw=1)
    ax[1].text(1, d.i_trip - 0.12, "6 A hardware OCP trip", color=INK2, fontsize=8)
    ax[1].set(xlabel="Vout (V)", ylabel="peak I_L (A)", title="Peak inductor current at Iout = 4 A",
              ylim=(4, 6.3))
    return _save(fig, "01_ripple_and_peak_current", out)


def plot_duty(d: Design, s, out):
    g = s["grid"]
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.6))
    _vin_lines(ax[0], g.vout, s["D_real"][:, :, -1], g.vin)
    ax[0].axhline(d.d_max_fw, color=C[7], ls="--", lw=1)
    ax[0].text(1, d.d_max_fw + 0.01, "firmware cap D = 0.94", color=INK2, fontsize=8)
    ax[0].set(xlabel="Vout (V)", ylabel="D", title="Duty cycle at 4 A (with resistive drops)")
    ax[0].legend()
    _vin_lines(ax[1], g.vout, s["t_on"][:, :, -1] * 1e9, g.vin)
    ax[1].set(xlabel="Vout (V)", ylabel="t_on (ns)", title="On-time", yscale="log")
    ax[1].axhline(100, color=INK2, ls=":", lw=1)
    ax[1].text(1.2, 110, "100 ns", color=INK2, fontsize=8)
    toff = (1 - s["D_real"][:, :, -1]) / d.fs
    _vin_lines(ax[2], g.vout, toff * 1e9, g.vin)
    ax[2].axhline(300, color=C[7], ls="--", lw=1)
    ax[2].text(1, 320, "min off-time 0.3 us (bootstrap)", color=INK2, fontsize=8)
    ax[2].set(xlabel="Vout (V)", ylabel="t_off (ns)", title="Off-time at 4 A", yscale="log")
    return _save(fig, "02_duty_and_min_on_off_time", out)


def plot_cin_rms(d: Design, s, out):
    g = s["grid"]
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    i24 = list(g.vin).index(24.0)
    im = ax[0].contourf(g.vout, g.iout, s["icin"][i24].T, levels=np.linspace(0, 2.1, 15), cmap="Blues")
    cs = ax[0].contour(g.vout, g.iout, s["icin"][i24].T, levels=[0.5, 1.0, 1.5, 2.0], colors=INK, linewidths=0.8)
    ax[0].clabel(cs, fmt="%.1f A", fontsize=8)
    fig.colorbar(im, ax=ax[0], label="I_Cin,rms (A)")
    ax[0].set(xlabel="Vout (V)", ylabel="Iout (A)", title="Input-capacitor RMS current, Vin = 24 V")
    _vin_lines(ax[1], g.vout, s["icin"][:, :, -1], g.vin)
    ax[1].set(xlabel="Vout (V)", ylabel="I_Cin,rms (A)", title="At Iout = 4 A (ripple included)")
    ax[1].legend()
    return _save(fig, "03_input_cap_rms_current", out)


FOLD = {"Coss": "Other", "Body diode": "Other", "Input cap ESR": "Other",
        "Reverse-polarity FET": "Other", "Input shunt": "Other", "PCB copper": "Other", "Snubber": "Other",
        "LS conduction": "FET conduction", "HS conduction": "FET conduction",
        "Inductor DCR": "Inductor", "Inductor core + AC": "Inductor", "Shunt": "Other",
        "HS switching overlap": "Switching (overlap + Qrr)", "Reverse recovery": "Switching (overlap + Qrr)",
        "Gate drive": "Gate drive", "Auxiliary": "Auxiliary"}
GROUPS = ["FET conduction", "Switching (overlap + Qrr)", "Inductor", "Gate drive", "Auxiliary", "Other"]


def _group(losses):
    out = {k: 0.0 for k in GROUPS}
    for k, v in losses.items():
        out[FOLD[k]] += float(np.asarray(v))
    return out


def plot_loss_breakdown(d: Design, out, d_alt: Design | None = None):
    pts = [("spec table\n24->20 V 4 A", None), ("24->20 V\n4 A", (24, 20, 4)),
           ("28->14 V\n4 A", (28, 14, 4)), ("24->12 V\n4 A", (24, 12, 4)),
           ("24->5 V\n4 A", (24, 5, 4)), ("24->5 V\n0.5 A", (24, 5, 0.5))]
    rows = []
    for name, op in pts:
        if op is None:
            rows.append(_group(spec_loss_table(d)))
        else:
            rows.append(_group(loss_breakdown(d, *op)))
    fig, ax = plt.subplots(figsize=(10, 4.2))
    x = np.arange(len(pts))
    bottom = np.zeros(len(pts))
    for k, gname in enumerate(GROUPS):
        v = np.array([r[gname] for r in rows])
        ax.bar(x, v, bottom=bottom, color=C[k], width=0.6, label=gname, edgecolor="white", linewidth=1.5)
        bottom += v
    for xi, tot, op in zip(x, bottom, pts):
        pout = 80.0 if op[1] is None else op[1][1] * op[1][2]
        ax.text(xi, tot + 0.05, "%.2f W\neta %.1f %%" % (tot, 100 * pout / (pout + tot)),
                ha="center", fontsize=8, color=INK)
    ax.set_xticks(x, [p[0] for p in pts])
    ax.set(ylabel="loss (W)", title="Loss breakdown (%s)" % d.name, ylim=(0, bottom.max() * 1.25))
    ax.legend(ncol=3, loc="upper right")
    return _save(fig, "04_loss_breakdown" + ("" if d.name.startswith("spec") else "_primary"), out)


def plot_efficiency_map(d: Design, s, out):
    g = s["grid"]
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.9), sharey=True)
    lev = [0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.92, 0.94, 0.95, 0.96, 0.97]
    for ax, vi in zip(axs, [22.0, 24.0, 28.0]):
        i = list(g.vin).index(vi)
        e = np.where(s["IOUT"][i] > 0, s["eta"][i], np.nan)
        p = s["VOUT"][i] * s["IOUT"][i]
        e = np.where(p <= 80.01, e, np.nan)
        im = ax.contourf(g.vout, g.iout[1:], e[:, 1:].T, levels=np.linspace(0.4, 1.0, 25), cmap="Blues")
        cs = ax.contour(g.vout, g.iout[1:], e[:, 1:].T, levels=lev, colors=INK, linewidths=0.7)
        ax.clabel(cs, fmt=lambda v: "%g %%" % (100 * v), fontsize=7)
        ax.set(xlabel="Vout (V)", title="Efficiency, Vin = %g V" % vi)
    axs[0].set_ylabel("Iout (A)")
    fig.colorbar(im, ax=axs, label="efficiency", shrink=0.9)
    paths = []
    for ext in ("png", "svg"):
        p = out / ("05_efficiency_map%s.%s" % ("" if d.name.startswith("spec") else "_primary", ext))
        fig.savefig(p, bbox_inches="tight", metadata={"Date": None} if ext == "svg" else None)
        paths.append(p)
    plt.close(fig)
    return paths[0]


# -------------------------------------------------------------------- D.1-D.7
def plot_d1(d: Design, out, runs=None):
    runs = runs or {
        (24, True): rv.d1_simulate(d, v0=24, foldback=True),
        (28, True): rv.d1_simulate(d, v0=28, foldback=True),
        (24, False): rv.d1_simulate(d, v0=24, foldback=False),
        (28, False): rv.d1_simulate(d, v0=28, foldback=False),
    }
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    style = {(24, True): (C[0], "-"), (28, True): (C[1], "-"), (24, False): (C[0], "--"), (28, False): (C[1], "--")}
    for key, r in runs.items():
        col, ls = style[key]
        lab = "Vin0 = %d V, %s" % (key[0], "with -1 A foldback" if key[1] else "no foldback")
        ax[0].plot(r.t * 1e3, r.vin, color=col, ls=ls, label=lab)
        ax[1].plot(r.t * 1e3, r.vout, color=col, ls=ls, label=lab)
    for v, txt in [(d.v_fold_end, "foldback end 30 V"), (d.v_ovp_fw, "FW OVP 31 V"),
                   (d.v_ovp_hw, "HW trip 32 V"), (d.v_tvs_br_min, "TVS VBR,min 36.7 V")]:
        ax[0].axhline(v, color=INK2, lw=0.8, ls=":")
        ax[0].text(400, v + 0.15, txt, ha="right", fontsize=7.5, color=INK2)
    ax[0].set(xlabel="time (ms)", ylabel="Vin (V)", title="Input voltage, 20 -> 5 V at no load", xlim=(0, 400))
    ax[1].set(xlabel="time (ms)", ylabel="Vout (V)", title="Output voltage", xlim=(0, 200))
    ax[1].axhline(5, color=INK2, lw=0.8, ls=":")
    ax[1].legend(fontsize=8)
    return _save(fig, "06_D1_down_programming", out), runs


def plot_d2(d: Design, out, variants):
    """variants: list of (label, Design)."""
    fig, ax = plt.subplots(figsize=(8, 4))
    for k, (lab, dv) in enumerate(variants):
        peak, didt, trip = rv.d2_worst_peak(dv)
        t_tot = rv.d2_total_delay(dv)
        t_cross = 0.0
        t = np.linspace(-1.0e-6, t_tot + 0.6e-6, 400)
        i = np.where(t <= t_tot, trip + didt * t, peak)
        ax.plot(t * 1e6, i, color=C[k], label="%s: %.2f us -> %.2f A" % (lab, t_tot * 1e6, peak))
        ax.plot([t_tot * 1e6], [peak], "o", color=C[k], ms=6, mec="white", mew=1.5)
    ax.axhline(8.0, color=C[7], ls="--", lw=1)
    ax.text(-0.95, 8.05, "8 A Isat requirement (spec 4.2)", fontsize=8, color=INK2)
    ax.axhline(d.i_trip * (1 + d.trip_tol), color=INK2, ls=":", lw=1)
    ax.text(-0.95, 6.22, "trip +3 % = 6.18 A", fontsize=8, color=INK2)
    ax.set(xlabel="time after I_L crosses the trip (us)", ylabel="I_L (A)",
           title="D.2 worst case: 28 V, L - 20 %, trip + 3 %", ylim=(5, 9))
    ax.legend(fontsize=8, loc="lower right")
    return _save(fig, "07_D2_ocp_delay", out)


def plot_d5(d: Design, out, vin=None, vout=None):
    vin = np.linspace(22, 28, 13) if vin is None else vin
    vout = np.linspace(1, 20, 39) if vout is None else vout
    cases = [("Rev 1.0 rule:\nmid on-time, no delay", dict(rule="on")),
             ("Rev 1.1 rule:\nlonger interval, no delay", dict(rule="longer")),
             ("Rev 1.1 rule:\nlonger interval + tau delay", dict(rule="longer", compensate=True)),
             ("Rev 1.1 + tau delay,\ntau mis-measured +10 %",
              dict(rule="longer", compensate=True, tau_assumed=1.1 * rv.csa_tau(d)))]
    grids = {}
    fig, axs = plt.subplots(1, 4, figsize=(15, 4.2), sharey=True)
    vmax = 250
    for ax, (lab, kw) in zip(axs, cases):
        e = rv.d5_grid(d, vin, vout, iout=4.0, **kw) * 1e3
        grids[lab] = e
        im = ax.pcolormesh(vout, vin, np.abs(e), cmap="Blues", vmin=0, vmax=vmax, shading="nearest")
        cs = ax.contour(vout, vin, np.abs(e), levels=[30], colors=C[7], linewidths=1.2)
        ax.clabel(cs, fmt="30 mA budget", fontsize=7)
        ax.set(xlabel="Vout (V)", title="%s\nmax |err| = %.0f mA" % (lab, np.nanmax(np.abs(e))))
        ax.title.set_fontsize(8.5)
    axs[0].set_ylabel("Vin (V)")
    fig.colorbar(im, ax=axs, label="|sample error| (mA)", shrink=0.9)
    p = out / "08_D5_sampling_error.png"
    fig.savefig(p, bbox_inches="tight")
    fig.savefig(out / "08_D5_sampling_error.svg", bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)
    return p, grids


def plot_d7(d: Design, out):
    f = np.logspace(2.5, 6, 3000)
    rin = abs(rv.d7_rin(d.vin_min, d.p_in_worst))
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    k = 0
    for m in (1, 2):
        for bulk in (False, True):
            z = np.abs(rv.d7_zout(d, f, cable_m=m, bulk=bulk))
            ax[0].loglog(f, z, color=C[k], ls="-" if bulk else "--",
                         label="%d m cable, %s (peak %.2f Ohm)" % (m, "with bulk" if bulk else "ceramics only", z.max()))
            k += 1
    ax[0].axhline(rin, color=C[7], lw=1.2)
    ax[0].text(400, rin * 1.1, "|Rin| = %.1f Ohm (22 V, 85 W)" % rin, fontsize=8, color=INK2)
    ax[0].axhline(rin / 10 ** (15 / 20), color=INK2, lw=0.8, ls=":")
    ax[0].text(400, rin / 10 ** (15 / 20) * 1.1, "15 dB below |Rin|", fontsize=8, color=INK2)
    ax[0].set(xlabel="f (Hz)", ylabel="|Z_out| (Ohm)", title="D.7 input-network output impedance (bulk ESR %.2f Ohm)" % d.cin_bulk_esr,
              ylim=(5e-3, 20))
    ax[0].legend(fontsize=7.5, loc="lower left")
    esr = np.logspace(-3, 0.5, 120)
    for k, m in enumerate((1, 2)):
        pk = [rv.d7_peak(d, f, cable_m=m, esr=e)[0] for e in esr]
        ax[1].loglog(esr, pk, color=C[k], label="%d m cable" % m)
        rd, zmm, _ = rv.middlebrook_optimum(d.l_cable_per_m * m, float(rv.cin_eff(d, 24, bulk=False)), d.cin_bulk)
        ax[1].plot([rd], [zmm], "o", color=C[k], ms=7, mec="white", mew=1.5)
    ax[1].axvspan(0.1, 0.5, color=C[2], alpha=0.12, lw=0)
    ax[1].text(0.11, 3.5, "spec window\n0.1-0.5 Ohm", fontsize=8, color=INK2)
    ax[1].axhline(rin / 10 ** (15 / 20), color=INK2, lw=0.8, ls=":")
    ax[1].axhline(rin, color=C[7], lw=1.2)
    ax[1].set(xlabel="bulk-capacitor ESR (Ohm)", ylabel="peak |Z_out| (Ohm)",
              title="Peak impedance vs bulk ESR (dots: Middlebrook optimum)")
    ax[1].legend(fontsize=8)
    return _save(fig, "09_D7_input_filter_impedance", out)


def plot_bode(f, curves, title, name, out):
    fig, ax = plt.subplots(2, 1, figsize=(8, 5.6), sharex=True)
    for k, (lab, T) in enumerate(curves):
        m = lp.margins(f, T)
        ax[0].semilogx(f, 20 * np.log10(np.abs(T)), color=C[k],
                       label="%s: fc %.1f kHz, PM %.0f deg, GM %.1f dB" % (lab, m.fc / 1e3, m.pm, m.gm_db))
        ax[1].semilogx(f, np.degrees(np.unwrap(np.angle(T))), color=C[k])
    ax[0].axhline(0, color=INK2, lw=0.8)
    ax[1].axhline(-180, color=INK2, lw=0.8)
    ax[0].set(ylabel="|T| (dB)", title=title, ylim=(-40, 60))
    ax[1].set(xlabel="f (Hz)", ylabel="phase (deg)", ylim=(-360, 0))
    ax[0].legend(fontsize=7.5)
    return _save(fig, name, out)


def plot_loops(d: Design, out):
    f = lp.freq_axis()
    p1 = plot_bode(f, [
        ("Vin 24 V, trigger comp.", lp.current_loop(d, f, 24)),
        ("Vin 24 V, no trigger comp.", lp.current_loop(d, f, 24, comp_trigger=False)),
        ("L -20 % (26.4 uH)", lp.current_loop(d, f, 24, L=0.8 * d.L)),
        ("Vin 28 V, Kp set for 22 V", lp.current_loop(d, f, 28, kp_vin=22)),
    ], "Current loop T_i(s): PI, 1.5 Ts delay, amplifier pole", "10_bode_current_loop", out)
    p2 = plot_bode(f, [
        ("12 V, 5 Ohm, V-PI every cycle", lp.voltage_loop(d, f, 5.0, 12.0)),
        ("20 V, no load", lp.voltage_loop(d, f, 1e6, 20.0)),
        ("1 V, 4 A (0.25 Ohm)", lp.voltage_loop(d, f, 0.25, 1.0)),
        ("12 V, 5 Ohm, V-PI every 4th cycle", lp.voltage_loop(d, f, 5.0, 12.0, decimation=4)),
    ], "Voltage loop T_v(s): PI, closed current loop, C||R, 18.5 kHz filter", "11_bode_voltage_loop", out)
    return p1, p2


def plot_sim(d: Design, res, out):
    """Startup, load steps and line step (syncbuck.sim)."""
    fig, ax = plt.subplots(2, 1, figsize=(8, 5.2), sharex=True)
    tr = res["startup"][0]
    ax[0].plot(tr.t * 1e3, tr.vref, color=INK2, lw=1, ls="--", label="V_ref")
    ax[0].plot(tr.t * 1e3, tr.vout, color=C[0], label="V_out")
    ax[1].plot(tr.t * 1e3, tr.il, color=C[1])
    ax[0].set(ylabel="V", title="Soft start to 12 V, 12 Ohm, Vin 24 V")
    ax[1].set(xlabel="t (ms)", ylabel="i_L (A)")
    ax[0].legend()
    p1 = _save(fig, "12_sim_startup", out)

    fig, ax = plt.subplots(3, 1, figsize=(8, 7), sharex=True)
    for k, v in enumerate((12, 20)):
        tr = res[f"up{v}"][0]
        ax[0].plot(tr.t * 1e3, (tr.vout - v) * 1e3, color=C[k], lw=1.4, label=f"{v} V")
        ax[1].plot(tr.t * 1e3, tr.il, color=C[k], lw=1.4)
        ax[2].plot(tr.t * 1e3, tr.duty, color=C[k], lw=1.4)
    ax[0].set(ylabel="V_out error (mV)", title="Load step 1 -> 4 -> 1 A, Vin 24 V")
    ax[1].set(ylabel="i_L (A)")
    ax[2].set(xlabel="t (ms)", ylabel="duty")
    ax[0].legend()
    p2 = _save(fig, "13_sim_load_step", out)

    fig, ax = plt.subplots(3, 1, figsize=(8, 7), sharex=True)
    tr = res["line"][0]
    for a, y, lab, k in ((ax[0], tr.vin, "Vin (V)", 3), (ax[1], (tr.vout - 12) * 1e3, "V_out error (mV)", 0),
                         (ax[2], tr.duty, "duty", 1)):
        a.plot(tr.t * 1e3, y, color=C[k], lw=1.4)
        a.set(ylabel=lab)
    ax[0].set(title="Line step 24 -> 30 V, 12 V, 2 A")
    ax[2].set(xlabel="t (ms)")
    p3 = _save(fig, "14_sim_line_step", out)

    fig, ax = plt.subplots(2, 1, figsize=(8, 5.6))
    tr = sim.ref_step(d)
    t_l, y_l = sim.linear_step(d, "ref", r_load=5.0)
    base = tr.vout[(tr.t > sim.T_REF - 0.5e-3) & (tr.t < sim.T_REF)].mean()
    ax[0].plot((tr.t - sim.T_REF) * 1e3, (tr.vout - base) * 10, color=C[0], label="simulation")
    ax[0].plot(t_l * 1e3, y_l, color=C[1], ls="--", label="loops.py linear model")
    ax[0].set(xlim=(-0.1, 1.5), ylabel="per unit", title="Reference step 12 -> 12.1 V, 5 Ohm")
    tr = res["up12"][0]
    t_l, y_l = sim.linear_step(d, "load")
    ax[1].plot((tr.t - sim.T_UP) * 1e3, (tr.vout - 12) * 1e3, color=C[0])
    ax[1].plot(t_l * 1e3, 3e3 * y_l, color=C[1], ls="--")
    ax[1].set(xlim=(-0.1, 1.5), xlabel="t after step (ms)", ylabel="mV", title="Load step 1 -> 4 A, 12 V")
    ax[0].legend()
    p4 = _save(fig, "15_sim_vs_linear", out)
    return [p1, p2, p3, p4]


def make_all(d: Design, d_primary: Design | None = None, out=None):
    out = outdir(out)
    s = sweep(d)
    files = [plot_ripple_peak(d, s, out), plot_duty(d, s, out), plot_cin_rms(d, s, out),
             plot_loss_breakdown(d, out), plot_efficiency_map(d, s, out)]
    files.append(plot_d1(d, out)[0])
    en = d.with_(ocp_chain=tuple((n, 1.5e-6 if n.startswith("Driver") else t, b) for n, t, b in d.ocp_chain))
    variants = [("spec budget", d), ("spec chain, real UCC27282 EN delay (1.5 us)", en)]
    if d_primary is not None:
        variants.append(("primary parts, latch gates HI/LI", d_primary))
    files.append(plot_d2(d, out, variants))
    files.append(plot_d5(d, out)[0])
    files.append(plot_d7(d, out))
    files.extend(plot_loops(d, out))
    if d_primary is not None:
        sp = sweep(d_primary)
        files.append(plot_loss_breakdown(d_primary, out))
        files.append(plot_efficiency_map(d_primary, sp, out))
        files.extend(plot_sim(d_primary, sim.summary(d_primary), out))
    return [os.fspath(f) for f in files]
