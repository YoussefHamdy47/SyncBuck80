"""Circuit diagrams for docs/calculations.md (schemdraw -> SVG)."""
from __future__ import annotations

from pathlib import Path

import os as _os
_os.environ.setdefault("SOURCE_DATE_EPOCH", "1796601600")  # reproducible SVG date
import matplotlib as _mpl
_mpl.rcParams["svg.hashsalt"] = "syncbuck"  # reproducible SVG ids
import schemdraw
import schemdraw.dsp as dsp
import schemdraw.elements as elm
import schemdraw.flow as flow

schemdraw.config(fontsize=11, lw=1.3)
BLUE = "#257de0"
RED = "#ec4647"
GRAY = "#666666"


def _save(d: schemdraw.Drawing, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(path))
    return path


def power_stage(out: Path):
    with schemdraw.Drawing(show=False) as d:
        d.config(unit=2.4)
        vin = elm.SourceV().up().label("$V_{in}$\n22-28 V", loc="top", ofst=0.2)
        elm.Fuse().right().label("F1 6.3 A")
        tv = elm.Dot()
        elm.Diode().down().reverse().label("TVS", loc="bottom").at(tv.end)
        elm.Ground()
        elm.Line().right(2.6).at(tv.end).label("ideal-diode FET\n(LM74700 + $Q_{RP}$)", loc="top")
        n1 = elm.Dot()
        elm.Capacitor(polar=True).down().label("$C_{bulk}$", loc="bottom").at(n1.end)
        elm.Ground()
        elm.Line().right(2.2).at(n1.end)
        n2 = elm.Dot()
        elm.Capacitor().down().label("$C_{in}$", loc="bottom").at(n2.end)
        elm.Ground()
        elm.Line().right(2.2).at(n2.end)
        top = elm.Dot()
        hs = elm.NFet().anchor("drain").at(top.end).label("$Q_{HS}$", loc="right")
        sw = elm.Dot().at(hs.source)
        ls = elm.NFet().anchor("drain").at(sw.end).label("$Q_{LS}$", loc="right")
        elm.Ground().at(ls.source)
        elm.Line().right(2.0).at(sw.end).label("SW", loc="bottom")
        elm.Inductor2(loops=3).right().label("L 33 µH")
        elm.ResistorIEC().right().label("$R_{sh}$ 5 mΩ")
        n3 = elm.Dot()
        elm.Capacitor(polar=True).down().label("$C_{poly}$", loc="bottom").at(n3.end)
        elm.Ground()
        elm.Line().right(2.0).at(n3.end)
        n4 = elm.Dot()
        elm.Capacitor().down().label("$C_{cer}$", loc="bottom").at(n4.end)
        elm.Ground()
        elm.Line().right(1.4).at(n4.end)
        elm.Dot(open=True).label("$V_{out}$ 1-20 V", loc="right")
        elm.Ground().at(vin.start)
    return _save(d, out)


def ocp_path(out: Path):
    with schemdraw.Drawing(show=False) as d:
        d.config(unit=2.0, fontsize=10)
        sh = elm.ResistorIEC().right().label("$R_{sh}$ 5 mΩ", loc="top")
        amp = flow.Box(w=2.6, h=1.6).anchor("W").at((sh.end[0] + 1.0, sh.end[1] - 2.2)).label(
            "INA296A3\nG = 50 V/V\nBW 1.1 MHz")
        # Kelvin sense leads: IN+ from the inductor side, IN- from the output side
        elm.Wire("|-").at(sh.start).to((amp.W[0], amp.W[1] + 0.4)).color(GRAY)
        elm.Wire("|-").at(sh.end).to((amp.W[0], amp.W[1] - 0.4)).color(GRAY)
        ref = flow.Box(w=2.4, h=1.0).anchor("N").at((amp.S[0], amp.S[1] - 1.0)).label("REF buffer\n0.825 V")
        elm.Line().up(1.0).at(ref.N).to(amp.S)
        elm.Line().right(0.8).at(amp.E)
        elm.Resistor().right().label("$R_b$", loc="top")
        nb = elm.Dot()
        elm.Capacitor().down().at(nb.end).label("$C_b$\nblanking", loc="bottom")
        elm.Ground()
        elm.Line().right(0.8).at(nb.end)
        comp = elm.Opamp(leads=True).anchor("in1").label("TLV3201", loc="center", ofst=(0.6, 0))
        elm.Line().down(1.6).at(comp.in2)
        elm.Line().right(0.6)
        elm.Dot(open=True).label("$V_{trip}$ 2.325 V", loc="right")
        elm.Line().right(0.8).at(comp.out)
        latch = flow.Box(w=2.4, h=1.6).anchor("W").label("SN74LVC1G74\nfault latch\n($\\overline{PRE}$, active-low)")
        elm.Line().right(0.8).at(latch.E)
        gate = flow.Box(w=2.4, h=1.6).anchor("W").label("SN74LVC2G08\nAND on\nHI and LI")
        elm.Line().right(0.8).at(gate.E)
        drv = flow.Box(w=2.4, h=1.6).anchor("W").label("UCC27282\nHI/LI → HO/LO\n30 ns max")
        elm.Line().up(1.4).at(latch.N).color(RED)
        elm.Label().label("FAULT → HRTIM FLT1 (PA12), LED", color=RED)
        elm.Line().down(1.4).at(gate.S).color(BLUE)
        elm.Label().label("PWM_H / PWM_L from HRTIM CHA1/CHA2", color=BLUE)
    return _save(d, out)


def feedback_divider(out: Path):
    with schemdraw.Drawing(show=False) as d:
        d.config(unit=2.0)
        elm.Dot(open=True).label("$V_{out}$ (Kelvin at posts)", loc="left")
        elm.Resistor().down().label("$R_1$ 56 kΩ", loc="bottom")
        mid = elm.Dot()
        elm.Resistor().down().label("$R_2$ 10 kΩ", loc="bottom")
        elm.Ground()
        elm.Resistor().right().at(mid.end).label("$R_f$ 100 Ω")
        n = elm.Dot()
        elm.Capacitor().down().at(n.end).label("$C_f$ 1 nF", loc="bottom")
        elm.Ground()
        elm.Line().right(1.2).at(n.end)
        elm.Dot(open=True).label("ADC", loc="right")
    return _save(d, out)


def input_network(out: Path):
    with schemdraw.Drawing(show=False) as d:
        d.config(unit=2.0)
        src = elm.SourceV().up().label("bench\nsupply", loc="left")
        elm.Resistor().right().label("$R_{cable}$")
        elm.Inductor2(loops=2).right().label("$L_{cable}$ ≈ 1 µH/m")
        n = elm.Dot()
        elm.Capacitor().down().at(n.end).label("$C_{cer}$\n≈12 µF", loc="bottom")
        elm.Ground()
        elm.Line().right(2.6).at(n.end)
        n2 = elm.Dot()
        elm.Resistor().down(1.6).at(n2.end).label("ESR / $R_d$", loc="bottom")
        elm.Capacitor(polar=True).down(1.6).label("$C_{bulk}$\n220 µF", loc="bottom")
        elm.Ground()
        elm.Line().right(3.4).at(n2.end)
        n3 = elm.Dot()
        elm.ResistorIEC().down().at(n3.end).label("converter\n$R_{in} = -V_{in}^2/P_{in}$", loc="bottom")
        elm.Ground()
        elm.Ground().at(src.start)
        elm.Label().at((n2.end[0] + 1.7, n2.end[1] + 0.6)).label("$Z_{out}$ ←   → $Z_{in}$", color=GRAY)
    return _save(d, out)


def control_loops(out: Path):
    with schemdraw.Drawing(show=False) as d:
        d.config(fontsize=10)
        dsp.Arrow().right(1.0).label("$V_{set}$", loc="top")
        s1 = dsp.SumSigma()
        dsp.Arrow().right(0.8)
        dsp.Box(w=1.8, h=1.0).label("$C_v(s)$\nPI")
        dsp.Arrow().right(0.8)
        dsp.Box(w=1.8, h=1.0).label("clamp\n$[I_{neg}, I_{set}]$")
        dsp.Arrow().right(0.8).label("$I_{ref}$", loc="top")
        s2 = dsp.SumSigma()
        dsp.Arrow().right(0.8)
        dsp.Box(w=1.6, h=1.0).label("$C_i(s)$\nPI")
        dsp.Arrow().right(0.8)
        dsp.Box(w=1.8, h=1.0).label("$e^{-1.5 s T_s}$\ndelay")
        dsp.Arrow().right(0.8).label("d", loc="top")
        dsp.Box(w=1.8, h=1.0).label("$V_{in}/(sL)$\nplant")
        il = dsp.Dot()
        dsp.Arrow().right(0.8).label("$i_L$", loc="top")
        dsp.Box(w=2.0, h=1.0).label("$Z_o = R\\,\\|\\,C$")
        vo = dsp.Dot()
        dsp.Arrow().right(1.0).label("$v_{out}$", loc="top")
        dsp.Line().down(1.6).at(il.end)
        b1 = dsp.Box(w=2.2, h=0.9).left().anchor("E").label("$1/(1+s\\tau_a)$")
        dsp.Line().left().tox(s2.S[0])
        dsp.Arrow().up().to(s2.S).label("−", loc="bottom")
        dsp.Line().down(3.0).at(vo.end)
        dsp.Box(w=2.2, h=0.9).left().anchor("E").label("divider + 18.5 kHz")
        dsp.Line().left().tox(s1.S[0])
        dsp.Arrow().up().to(s1.S).label("−", loc="bottom")
    return _save(d, out)


def make_all(outdir: Path):
    outdir = Path(outdir)
    return [power_stage(outdir / "power_stage.svg"), ocp_path(outdir / "ocp_path.svg"),
            feedback_divider(outdir / "feedback_divider.svg"),
            input_network(outdir / "input_network.svg"), control_loops(outdir / "control_loops.svg")]
