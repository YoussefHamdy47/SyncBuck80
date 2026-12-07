"""Create calculations/phase1.ipynb and execute it end to end.

    python calculations/make_notebook.py            # build + execute
    python calculations/make_notebook.py --no-run   # build only

The notebook only calls the syncbuck package; edit the package, not the notebook.
"""
import sys
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent
NB = HERE / "phase1.ipynb"

md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell

cells = [
    md("# SyncBuck-80 — Phase 1 calculations\n\n"
       "One parameter set (`syncbuck.params`) drives every number and plot. "
       "`spec_rev11()` reproduces specification Rev 1.1; `primary_parts()` uses the "
       "datasheet values of the parts in `docs/parts-shortlist.md`. To swap a part, edit "
       "`primary_parts()` and rerun this notebook. The written derivations are in "
       "`docs/calculations.md`; the tests in `calculations/tests` assert the same values."),
    code("import sys, pathlib\n"
         "HERE = pathlib.Path.cwd()\n"
         "if (HERE / 'syncbuck').is_dir():\n"
         "    sys.path.insert(0, str(HERE))\n"
         "elif (HERE / 'calculations' / 'syncbuck').is_dir():\n"
         "    sys.path.insert(0, str(HERE / 'calculations'))\n"
         "ROOT = pathlib.Path(sys.path[0]).parent\n"
         "import numpy as np\n"
         "from syncbuck import spec_rev11, primary_parts, powerstage as ps, losses, review as rv, loops as lp, plots\n"
         "from syncbuck.caps import cout_eff, cin_eff, cin_cer_eff\n"
         "from syncbuck.sweep import sweep, envelope_extremes\n"
         "d, p = spec_rev11(), primary_parts()\n"
         "print(d.name, '|', p.name)"),
    md("## Parameter differences between the spec and the primary parts"),
    code("from dataclasses import fields\n"
         "for fl in fields(d):\n"
         "    a, b = getattr(d, fl.name), getattr(p, fl.name)\n"
         "    if fl.name not in ('name', 'notes', 'ocp_chain') and a != b:\n"
         "        print(f'{fl.name:14s} spec={a!r:12} primary={b!r}')\n"
         "print()\n"
         "for k, v in p.notes.items():\n"
         "    print(f'{k}: {v}')"),
    md("## Effective (DC-bias derated) capacitance"),
    code("for v in (1, 5, 12, 20):\n"
         "    print(f'Cout_eff({v:>2} V) = {cout_eff(d, v)*1e6:6.1f} uF')\n"
         "print(f'Cin_cer(24 V) = {cin_cer_eff(d, 24)*1e6:.1f} uF, Cin total = {cin_eff(d, 24)*1e6:.0f} uF')"),
    md("## Appendix A"),
    code("rows = [\n"
         " ('Max duty 22->20 V', ps.duty_ideal(22, 20), '0.91'),\n"
         " ('Min on-time 28->1 V (ns)', ps.on_time(d, 28, 1)*1e9, '180'),\n"
         " ('Min off-time 22->20 V (us)', ps.off_time(d, 22, 20)*1e6, '0.45'),\n"
         " ('L required (uH)', ps.l_required(d)*1e6, '29'),\n"
         " ('Worst ripple 28->14 V (A)', ps.ripple_current(d, 28, 14), '1.06'),\n"
         " ('Peak current (A)', ps.peak_current(d, 28, 14, 4), '4.53'),\n"
         " ('Output ripple C (mV)', ps.output_ripple(d, 28, 14, C=460e-6)[0]*1e3, '1.4'),\n"
         " ('Output ripple ESR (mV)', ps.output_ripple(d, 28, 14, C=460e-6)[1]*1e3, '8'),\n"
         " ('LC pole (Hz)', ps.lc_pole(d, C=460e-6), '1.3k'),\n"
         " ('ESR zero (kHz)', ps.esr_zero(d)/1e3, '48'),\n"
         " ('Load-step deviation (V)', ps.load_step_deviation(d, 2.5, C=460e-6), '0.43'),\n"
         " ('Stored energy 20 V (mJ)', ps.output_energy(d, 20, C=460e-6)*1e3, '92'),\n"
         " ('Cin RMS (A)', ps.cin_rms(4, 0.5), '2.0'),\n"
         " ('Cin ripple (V)', ps.input_ripple(d, 4, 0.5, C=12e-6), '0.42'),\n"
         " ('Ring frequency (MHz)', ps.ring_frequency(d)/1e6, '145'),\n"
         " ('Ring overshoot (V)', ps.ring_overshoot(d, 4), '11'),\n"
         " ('Snubber loss (W)', ps.snubber_loss(d, 24), '0.14'),\n"
         " ('Bootstrap Cmin (nF)', ps.bootstrap_cmin(d)*1e9, '8'),\n"
         " ('Short di/dt (A/us)', ps.short_di_dt(d, 24)/1e6, '0.73'),\n"
         " ('Full-load input current (A)', ps.input_current_full_load(d), '3.9'),\n"
         " ('Energy returned 20->5 V (mJ)', rv.d1_energy_spec(d)*1e3, '86'),\n"
         " ('OCP delay (us)', rv.d2_total_delay(d)*1e6, '0.72'),\n"
         " ('OCP peak (A)', rv.d2_worst_peak(d)[0], '7.0'),\n"
         " ('Feedback filter pole (kHz)', ps.feedback_divider(d)[2]/1e3, '18.5'),\n"
         " ('Converter Rin 22 V 85 W (ohm)', ps.converter_input_resistance(22, 85), '-5.7'),\n"
         "]\n"
         "for name, val, spec in rows:\n"
         "    print(f'{name:32s} {float(val):10.4g}   spec {spec}')"),
    md("## Losses (§5.1)"),
    code("t = losses.spec_loss_table(d)\n"
         "r = losses.loss_breakdown(d, 24, 20, 4, snubber=True)\n"
         "q = losses.loss_breakdown(p, 24, 20, 4, snubber=True)\n"
         "print(f\"{'loss':24s}{'spec':>8}{'refined':>9}{'primary':>9}\")\n"
         "for k in losses.LOSS_ORDER:\n"
         "    print(f'{k:24s}{t[k]:8.3f}{float(r[k]):9.3f}{float(q[k]):9.3f}')\n"
         "for dd in (d, p):\n"
         "    eta, pt, _ = losses.efficiency(dd, 24, 20, 4)\n"
         "    print(f'{dd.name}: eta = {100*eta:.2f} %, loss = {pt:.2f} W (no snubber)')"),
    md("## Sweep Vin 22–28 V × Vout 1–20 V × Iout 0–4 A"),
    code("s = sweep(d)\n"
         "e = envelope_extremes(d, s)\n"
         "for k, v in e.items():\n"
         "    print(f'{k:12s} {v:.4g}')\n"
         "sp = sweep(p)\n"
         "print('primary: max eta', np.nanmax(sp['eta']))"),
    md("## D.1 – D.7"),
    code("E = rv.d1_energy_spec(d)\n"
         "print(f'D.1 E = {E*1e3:.2f} mJ (derated {rv.d1_energy_derated(d)*1e3:.2f} mJ); '\n"
         "      f'Vin unlimited: {rv.d1_vin_unlimited(24, E, cin_eff(d, 24)):.2f} / {rv.d1_vin_unlimited(28, E, cin_eff(d, 24)):.2f} V')\n"
         "for v0 in (24.0, 28.0):\n"
         "    for fb in (True, False):\n"
         "        r1 = rv.d1_simulate(d, v0=v0, foldback=fb)\n"
         "        print(f'    start {v0:.0f} V foldback={fb!s:5}: Vin peak {r1.vin_peak:.2f} V, Vout at 5 V after {r1.t_settle*1e3:.1f} ms')\n"
         "en = d.with_(ocp_chain=tuple((n, 1.5e-6 if n.startswith('Driver') else t_, b) for n, t_, b in d.ocp_chain))\n"
         "for name, dd in (('spec', d), ('real UCC27282 EN', en), ('primary (gated HI/LI)', p)):\n"
         "    print(f'D.2 {name:22s}: {rv.d2_total_delay(dd)*1e6:.3f} us -> peak {rv.d2_worst_peak(dd)[0]:.2f} A')\n"
         "print('D.3 ring time 24 V on 24 V: %.2f us, from 0 V: %.2f us' % (rv.d3_ring_time(1e-6, 12e-6, 24, 24)[0]*1e6, rv.d3_ring_time(1e-6, 12e-6, 0, 24)[0]*1e6))\n"
         "print('D.4', {k: round(float(v), 4) for k, v in rv.d4_range(50, 0.825).items()})\n"
         "print('    worst-case swing (VS-0.2 V): i_max = %.2f A' % rv.d4_range(50, 0.825, headroom=0.2)['i_max'])\n"
         "vi, vo = np.linspace(22, 28, 13), np.linspace(1, 20, 39)\n"
         "for lab, kw in (('Rev 1.0 rule', dict(rule='on')), ('Rev 1.1 rule', dict(rule='longer')),\n"
         "                ('Rev 1.1 compensated', dict(rule='longer', compensate=True)),\n"
         "                ('compensated, tau +10 %', dict(rule='longer', compensate=True, tau_assumed=1.1*rv.csa_tau(d)))):\n"
         "    print(f'D.5 {lab:24s}: max |error| = {1e3*np.nanmax(np.abs(rv.d5_grid(d, vi, vo, **kw))):.1f} mA')\n"
         "for lab, b in (('internal', rv.d6_budget(d)), ('external', rv.d6_budget(d, external=True)), ('VREFINT 50 ppm', rv.d6_budget(p))):\n"
         "    err, al = rv.d6_meets(b, 20)\n"
         "    print(f'D.6 {lab:15s}: RSS {b[\"rss_pct\"]:.3f} %, error at 20 V {err*1e3:.1f} mV vs {al*1e3:.0f} mV')\n"
         "for m in (1, 2):\n"
         "    for lab, kw in (('ceramics only', dict(bulk=False)), ('bulk ESR 0.3', dict(esr=0.3))):\n"
         "        pk, fpk = rv.d7_peak(d, cable_m=m, **kw)\n"
         "        print(f'D.7 {m} m {lab:14s}: |Z|pk {pk:.3f} ohm at {fpk/1e3:.0f} kHz, margin {20*np.log10(abs(rv.d7_rin())/pk):.1f} dB')"),
    md("## Control loops"),
    code("f = lp.freq_axis()\n"
         "print('current', lp.margins(f, lp.current_loop(d, f)))\n"
         "print('current, 28 V, L-20 %', lp.margins(f, lp.current_loop(d, f, L=0.8*d.L, vin=28, kp_vin=24)))\n"
         "for r_, vo_ in ((5.0, 12.0), (1e6, 20.0), (0.25, 1.0)):\n"
         "    print('voltage', r_, vo_, lp.margins(f, lp.voltage_loop(d, f, r_load=r_, vout=vo_)))\n"
         "print('voltage, every 4th ISR', lp.margins(f, lp.voltage_loop(d, f, 5.0, 12.0, decimation=4)))"),
    md("## Plots → results/phase1/"),
    code("out = ROOT / 'results' / 'phase1'\n"
         "files = plots.make_all(d, p, out)\n"
         "print(len(files), 'files written to', out)"),
    code("from IPython.display import Image, display\n"
         "for name in ('05_efficiency_map_primary', '06_D1_down_programming', '07_D2_ocp_delay',\n"
         "             '08_D5_sampling_error', '09_D7_input_filter_impedance', '10_bode_current_loop',\n"
         "             '11_bode_voltage_loop'):\n"
         "    display(Image(filename=str(out / f'{name}.png'), width=760))"),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={
    "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
    "language_info": {"name": "python"}})
nbf.write(nb, NB)
print("wrote", NB)

if "--no-run" not in sys.argv:
    from nbclient import NotebookClient
    nb = nbf.read(NB, as_version=4)
    NotebookClient(nb, timeout=600, kernel_name="python3",
                   resources={"metadata": {"path": str(HERE)}}).execute()
    nbf.write(nb, NB)
    print("executed OK")
