"""Hand layouts per sheet (see layout.py).  Units: 50 mil grid (1.27 mm), y down.

Each passive sits at the pin it serves; signal flows left to right; rails at the top,
ground at the bottom.  Wires inside a block; labels only where a net leaves the sheet,
between blocks, plus one local label per named net (the netlist test checks IC pins by
net name).  Every number in a note is computed by calculations/syncbuck.
"""
from __future__ import annotations

import functools
import sys
from pathlib import Path
from types import SimpleNamespace

from layout import Layout

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "calculations"))
from syncbuck import powerstage as ps            # noqa: E402
from syncbuck import review as rv                # noqa: E402
from syncbuck import schematic as sc             # noqa: E402
from syncbuck.params import primary_parts        # noqa: E402

OHM, MU, DEG, TIMES, ARROW, MINUS, TAU = "Ω", "µ", "°", "×", "→", "−", "τ"


@functools.lru_cache(maxsize=None)
def calc():
    d = primary_parts()
    return SimpleNamespace(d=d, csa_ref=sc.csa_ref(d), ocp=sc.ocp_threshold(d), stack=sc.trip_tolerance_stack(d),
                           ovp=sc.ovp_fixed(d), ovp_tol=sc.ovp_tolerance(d), vin=sc.vin_sense(d), bst=sc.bootstrap(d),
                           gate=sc.gate_peak_currents(d), aux12=sc.aux12(d), ntc=sc.ntc_isolation(d),
                           vref=sc.vref_drive(d), ratings=sc.input_ratings(d), por=sc.por_node(d),
                           t_por=sc.por_delay(d), snub=sc.snubber_r(d), fb=ps.feedback_divider(d),
                           t_isns=sc.isns_tau(d), iin=sc.iin_sense(d), t_blank=sc.blanking_tau(d), d2_peak=sc.ocp_peak_revA(d),
                           d2_delay=rv.d2_total_delay(d), adc=sc.adc_ranges(d))


def k(r):
    """Resistance for a note: 28.0k, 4.99k, 100k, 150 Ohm."""
    if r >= 1e3:
        v = r / 1e3
        return f"{v:.3g}k" if v < 100 else f"{v:.0f}k"
    return f"{r:.3g} {OHM}"


def dn(L, p, drop=2):
    """GND pin: short wire down to a ground symbol."""
    L.gnd(*p, drop)


def decap(L, ref, p, rail, dx=10, rise=10, tap=7, lab=None):
    """Supply pin p (pointing up): wire to the rail symbol, decoupling cap dx to the side."""
    px, py = p
    L.wire(p, (px, py - tap), (px, py - rise))
    L.power(rail, px, py - rise)
    cx = px + dx
    L.wire((px, py - tap), (cx, py - tap))
    L.cap_gnd(ref, cx, py - tap, lab=lab or ("R" if dx > 0 else "L"))


def gin(L, net, p, length=6, kind="input"):
    """Global label `length` to the left of point p, wired to it."""
    x, y = p
    L.wire((x - length, y), p)
    L.label(net, x - length, y, 180, kind)


def gout(L, net, p, length=6, kind="output"):
    x, y = p
    L.wire(p, (x + length, y))
    L.label(net, x + length, y, 0, kind)


def supply_unit(L, ref, unit, x, y, rail, cap, dx=8):
    """Power unit of a multi-unit IC, its decoupling cap beside it."""
    L.part(ref, x, y, unit=unit, lab="IL", dx=-2, dy=-1)
    off = L.offsets(ref, unit)
    vcc = min(off, key=lambda n: off[n][1])
    gnd = max(off, key=lambda n: off[n][1])
    decap(L, cap, L.pin(ref, vcc), rail, dx=dx, rise=8, tap=5)
    dn(L, L.pin(ref, gnd))


# ===================================================================== §1 input
def input_protection(sh):
    c = calc()
    L = Layout(sh, paper="A4")
    L.part("J1", 20, 50, mirror="y", lab="IL", dx=-2, dy=-4)
    j1, j1g = L.pin("J1", "1"), L.pin("J1", "2")
    L.wire(j1g, (27, j1g[1]), (27, j1g[1] + 3))
    L.power("GND", 27, j1g[1] + 3)
    L.wire(j1, (33, 50))
    L.label("VIN_CONN", 25, 50)
    f1r = L.hpart("F1", 33, 50)
    # D-33: Q3 (ideal diode, DGATE) and Q4 (load disconnect, HGATE), common drain VIN_CD
    L.part("Q3", 68, 52, rot=90, mirror="y", lab="IR", dx=-4, dy=-9)
    L.part("Q4", 84, 52, rot=90, lab="IR", dx=-2, dy=-9)
    L.part("U1", 76, 96, lab="IR", dx=16, dy=6)
    s3, d3, g3 = L.pin("Q3", "1"), L.pin("Q3", "5"), L.pin("Q3", "4")
    d4, s4, g4 = L.pin("Q4", "5"), L.pin("Q4", "1"), L.pin("Q4", "4")
    u = {n: L.pin("U1", n) for n in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12")}
    L.wire((f1r, 50), (42, 50), (46, 50), (52, 50), s3)
    L.label("VIN_FUSED", 52, 50)
    L.flag("VIN_FUSED", 46, 50)
    L.part("D1", 42, 56, rot=270, lab="L")
    L.wire((42, 50), L.pin("D1", "1"))
    dn(L, L.pin("D1", "2"))
    L.wire(u["2"], s3)                                   # A at Q3 source
    L.wire(u["1"], g3)                                   # DGATE
    L.label("Q3_GATE", g3[0], 64, 90)
    L.wire(d3, (74, 50), (76, 50), (78, 50), d4)         # VIN_CD, common drain
    L.label("VIN_CD", 76, 50)
    L.wire(u["12"], (74, 50))                            # C
    L.wire(u["10"], (76, 50))                            # VS
    L.wire(u["11"], (u["11"][0], u["11"][1] - 2))        # CAP; C1 is drawn at the right
    L.label("LM_VCAP", u["11"][0], u["11"][1] - 2, 90)
    # U1 capacitors, drawn clear of the pin fan-out
    L.label("VIN_CD", 112, 90, 90)
    L.wire((112, 90), (112, 92))
    c1b = L.vpart("C1", 112, 92, flip=True)
    L.wire((112, c1b), (112, c1b + 2))
    L.label("LM_VCAP", 112, c1b + 2, 270)
    L.label("VIN_CD", 132, 90, 90)
    L.wire((132, 90), (132, 92))
    L.cap_gnd("C62", 132, 92)
    L.label("Q4_GATE", 152, 90, 90)
    L.wire((152, 90), (152, 92))
    r59b = L.vpart("R59", 152, 92)
    L.wire((152, r59b), (152, r59b + 2), (152, r59b + 4))
    L.label("C63_R", 152, r59b + 2)
    L.cap_gnd("C63", 152, r59b + 4)
    L.label("VIN_FUSED", 172, 90, 90)                    # D-35: A-pin capacitor
    L.wire((172, 90), (172, 92))
    L.cap_gnd("C64", 172, 92)
    L.wire(u["8"], g4)                                   # HGATE
    L.label("Q4_GATE", g4[0], 70, 90)
    L.wire(u["9"], s4)                                   # OUT
    L.label("VIN_RP", s4[0], 70, 90)
    # UVLO ladder from VIN_CD, OV ladder from SW (D-33)
    y6, y3, y4, y5 = (u[n][1] for n in ("6", "3", "4", "5"))
    L.wire((36, y6 - 8), (36, y6 - 6))
    L.label("VIN_CD", 36, y6 - 8, 90)
    r57b = L.vpart("R57", 36, y6 - 6, lab="L")
    L.wire(u["6"], (36, r57b), (36, r57b + 2))
    L.label("LM_EN", 42, r57b)
    L.cap_gnd("R58", 36, r57b + 2, lab="L")
    L.wire(u["3"], (56, y3))
    L.label("VIN_CD", 56, y3, 180)
    L.wire(u["4"], (48, y4))
    L.label("LM_SW", 50, y4)
    r55b = L.vpart("R55", 48, y4, lab="L")
    L.wire(u["5"], (58, y5), (58, r55b), (48, r55b), (48, r55b + 2))
    L.label("LM_OV", 50, r55b)
    L.cap_gnd("R56", 48, r55b + 2, lab="L")
    ug = u["7"]
    L.wire(ug, (ug[0], ug[1] + 4), (ug[0] - 4, ug[1] + 4))
    L.power("GND", ug[0], ug[1] + 4)
    L.flag("GND", ug[0] - 4, ug[1] + 4)
    L.wire(s4, (92, 50), (96, 50))
    r53 = L.hpart("R53", 96, 50)
    L.wire((r53, 50), (108, 50), (118, 50), (124, 50), (136, 50))
    # Kelvin taps: net ties at R53's pads (D-30)
    for ref, x, end, y, net in (("NT4", 92, 96, 57, "ISNS_IN_P"), ("NT5", 108, 112, 57, "ISNS_IN_N")):
        L.wire((x, 50), (x, 52))
        L.part(ref, x, 54, rot=270, lab="L" if ref == "NT4" else "R")
        L.wire((x, 56), (x, y), (end, y))
        L.label(net, end, y, 0, "output")
    L.flag("VIN", 124, 50)
    L.rail("VIN", 136, 50, rise=3)
    L.wire((118, 50), (118, 62))
    r1b = L.vpart("R1", 118, 62)
    L.wire((118, r1b), (118, r1b + 3))
    L.label("C2_RD", 118, r1b + 2)
    L.cap_gnd("C2", 118, r1b + 3)
    r, lm = c.ratings, sc.lm74800(c.d)
    L.note(f"INPUT PROTECTION\n"
           f"F1 fuse; D1 TVS clamps at {r['clamp']:.1f} V (D-16); U1 LM74800: Q3 ideal diode blocks reverse input,\n"
           f"Q4 disconnects above {lm['ov']:.1f} V (OV, R55/R56) and below {lm['uv_fall']:.1f} V "
           f"(UVLO on at {lm['uv']:.1f} V, R57/R58)\n"
           f"C63 (with R59) ramps VIN at {lm['slew'][1]:.0f} V/s typ: inrush {lm['i_inrush_max'] * 1e3:.0f} mA max; "
           f"Q4 SOA margin {lm['soa']['margin']:.1f}x at T_C 75 C (D-35)\n"
           f"C64 on the A pin (SNOSD95C p4)\n"
           f"Every capacitor on VIN is rated {min(r['ratings'].values()):.0f} V or more, "
           f"{r['min_margin']:.1f} V above the clamp (D-25)\n"
           f"C2 bulk through R1 (0 {OHM}, damping option, D-06); C3-C8 are drawn at the half bridge\n"
           f"R53: input shunt upstream of all VIN capacitors, sensed by U15 through NT4 / NT5 (D-30)", 20, 128)
    return L


# ===================================================================== §2.1 power stage
def power_stage(sh):
    c = calc()
    d = c.d
    L = Layout(sh, paper="A3")
    # half bridge: VIN -> Q1 -> SW -> Q2 -> GND
    L.part("Q1", 40, 34, lab="IL", dx=-6, dy=-5)
    L.part("Q2", 40, 56, lab="IL", dx=-6, dy=-5)
    q1d, q1s, q1g = L.pin("Q1", "5"), L.pin("Q1", "1"), L.pin("Q1", "4")
    q2d, q2s, q2g = L.pin("Q2", "5"), L.pin("Q2", "1"), L.pin("Q2", "4")
    L.rail("VIN", *q1d, rise=4)
    sw = (q1s[0], 45)
    L.wire(q1s, sw, q2d)
    dn(L, q2s)
    gin(L, "Q1_G", q1g, 8)
    gin(L, "Q2_G", q2g, 8)
    gin(L, "SW", sw, 12, kind="bidirectional")
    # SW -> L1 -> L_SH -> R10 (shunt) -> VOUT
    L.wire(sw, (50, 45), (60, 45))
    l1r = L.hpart("L1", 60, 45)
    L.wire((l1r, 45), (72, 45), (74, 45))
    L.label("L_SH", 68, 45)
    r10r = L.hpart("R10", 74, 45)
    vout = [r10r, 82, 84, 96, 116, 136, 152, 168, 184, 198]
    L.wire(*[(x, 45) for x in vout])
    # Kelvin taps: net ties at R10's pads (D-29)
    for ref, x, end, ang, net in (("NT1", 72, 66, 180, "ISNS_P"), ("NT2", 82, 84, 0, "ISNS_N")):
        L.wire((x, 45), (x, 49))
        L.part(ref, x, 51, rot=270, lab="L" if ang == 180 else "R")
        L.wire((x, 53), (x, 57), (end, 57))
        L.label(net, end, 57, ang, "output")
    L.wire((84, 45), (84, 39), (88, 39))
    L.label("VOUT", 88, 39, 0, "output")
    # snubber (DNP) from SW
    L.wire((50, 45), (50, 48))
    rb = L.vpart("R9", 50, 48)
    L.wire((50, rb), (50, rb + 3))
    L.label("SNUB", 50, rb + 2)
    L.cap_gnd("C13", 50, rb + 3)
    # output capacitors and connector
    for ref, x in zip(("C15", "C16", "C17", "C18", "C19", "C20"), (96, 116, 136, 152, 168, 184)):
        L.wire((x, 45), (x, 48))
        L.cap_gnd(ref, x, 48)
    L.part("J2", 210, 45, lab="IR", dx=-2, dy=-5)
    j2v, j2g = L.pin("J2", "1"), L.pin("J2", "2")
    L.wire((198, 45), (200, 45), j2v)
    L.wire(j2g, (j2g[0] - 3, j2g[1]), (j2g[0] - 3, j2g[1] + 4))
    L.power("GND", j2g[0] - 3, j2g[1] + 4)
    L.note(f"SYNCHRONOUS BUCK\n"
           f"VIN {ARROW} Q1 {ARROW} SW {ARROW} L1 {d.L * 1e6:.0f} {MU}H {ARROW} R10 {d.r_shunt * 1e3:.0f} m{OHM} "
           f"{ARROW} VOUT; Q2 from SW to GND; fs = {d.fs / 1e3:.0f} kHz\n"
           f"ISNS_P / ISNS_N: Kelvin sense to U4, tied only at R10's pads by NT1 / NT2 (D-12, D-29)\n"
           f"R9/C13 snubber not fitted ({c.snub:.2f} {OHM} calculated)", 20, 14)
    # hot-loop input ceramics beside the half bridge (nets VIN / GND only)
    xs = [24 + 17 * i for i in range(6)]
    L.wire(*[(x, 76) for x in xs])
    L.rail("VIN", xs[0], 76, rise=3)
    for i, x in enumerate(xs):
        L.wire((x, 76), (x, 78))
        L.cap_gnd(f"C{3 + i}", x, 78)
    L.note("HOT LOOP: C3-C8, input ceramics\n"
           "PLACEMENT: directly against Q1 drain and Q2 source, minimum VIN - Q1 - Q2 - GND loop area\n"
           "(spec 6.2); C2 bulk and input protection are on sheet 1", 20, 92)
    # VOUT_SNS: divider at the output posts, RC, U13 follower, RC to the ADC
    x0 = 198
    L.wire((200, 45), (200, 52))                     # NT3 at the J2 post (D-29)
    L.part("NT3", 200, 54, rot=270, lab="L")
    L.wire((200, 56), (200, 62), (x0, 62), (x0, 70))
    L.label("VOUT_KS", x0, 66)
    L.vpart("R11", x0, 70)
    L.wire((x0, 76), (x0, 78), (x0, 80))
    L.cap_gnd("R12", x0, 80, lab="L")
    L.wire((x0, 78), (x0 + 12, 78))
    L.label("VOUT_DIV", x0 + 1, 78)
    r13 = L.hpart("R13", x0 + 12, 78)
    L.part("U13", x0 + 42, 76, lab="IR", dx=2, dy=5)
    m, p, o = L.pin("U13", "4"), L.pin("U13", "3"), L.pin("U13", "1")
    L.wire((r13, 78), (x0 + 24, 78), p)
    L.label("VOUT_SNS_F", x0 + 25, 78)
    L.wire((x0 + 24, 78), (x0 + 24, 80))
    L.cap_gnd("C21", x0 + 24, 80, lab="L")
    L.wire(o, (o[0] + 2, o[1]), (o[0] + 8, o[1]))
    L.wire((o[0] + 2, o[1]), (o[0] + 2, o[1] - 6), (m[0] - 2, o[1] - 6), (m[0] - 2, m[1]), m)
    L.label("U13_OUT", m[0] + 1, o[1] - 6)
    r47 = L.hpart("R47", o[0] + 8, o[1])
    L.wire((r47, o[1]), (r47 + 6, o[1]), (r47 + 14, o[1]))
    L.wire((r47 + 6, o[1]), (r47 + 6, o[1] + 2))
    L.cap_gnd("C55", r47 + 6, o[1] + 2)
    L.label("VOUT_SNS", r47 + 14, o[1], 0, "output")
    supply_unit(L, "U13", 2, x0 + 58, 104, "+3V3A", "C54")
    ratio, rth, fp = c.fb
    L.note(f"VOUT SENSE\n"
           f"NT3 at the J2 post, then R11/R12: ratio {ratio:.4f} (D-24), sense pole {fp / 1e3:.1f} kHz\n"
           f"U13 buffers the divider for the ADC; R47/C55 at the pin (D-20)\n"
           f"VOUT_SNS clips at VOUT = {c.adc['vout_sns']['clip']:.1f} V", 150, 96)
    return L


# ===================================================================== §2.2 gate driver
def gate_driver(sh):
    c = calc()
    L = Layout(sh, paper="A3")
    L.part("U2", 140, 80, lab="IL", dx=-8, dy=-11)
    pin = lambda n: L.pin("U2", n)                     # noqa: E731
    en, vdd, hi, li = pin("6"), pin("1"), pin("7"), pin("8")
    hb, hs, ho, lo, vss, ep = pin("3"), pin("5"), pin("4"), pin("10"), pin("9"), pin("11")
    # supply and enable
    decap(L, "C10", vdd, "+12V", dx=6, rise=18, tap=12)
    L.wire(en, (en[0], 62), (124, 62), (90, 62))
    L.label("POR_N", 90, 62, 180, "input")
    L.wire((124, 62), (124, 64))
    L.cap_gnd("C12", 124, 64, lab="L")
    dn(L, vss, 4)
    L.wire(ep, (ep[0], ep[1] + 2), (vss[0], ep[1] + 2))
    # bootstrap C9 between HB and HS; HS is the switch node
    L.wire(hb, (152, hb[1]), (152, 68), (156, 68), (156, 70))
    L.label("HB", 153, 68)
    L.vpart("C9", 156, 70)
    L.wire((156, 76), (156, hs[1]))
    L.wire(hs, (156, hs[1]), (174, hs[1]), (174, 72), (188, 72), (196, 72))
    L.label("SW", 196, 72, 0, "bidirectional")
    # high-side gate: HO -> R2 -> Q1_G; turn-off D2 + R3; R6 from Q1_G to SW
    L.wire(ho, (158, ho[1]), (162, ho[1]))
    L.label("HO", ho[0] + 1, ho[1])
    r2 = L.hpart("R2", 162, 80, lab="B")
    L.wire((r2, 80), (180, 80), (188, 80), (196, 80))
    L.label("Q1_G", 196, 80, 0, "output")
    L.wire((158, 80), (158, 88), (160, 88))
    d2 = L.hpart("D2", 160, 88, lab="B")
    L.wire((d2, 88), (172, 88))
    L.label("Q1_OFF", d2 + 1, 88)
    r3 = L.hpart("R3", 172, 88, lab="B")
    L.wire((r3, 88), (180, 88), (180, 80))
    L.vpart("R6", 188, 72, flip=True)
    L.wire((188, 78), (188, 80))
    # low-side gate
    L.wire(lo, (152, lo[1]), (152, 100), (158, 100), (162, 100))
    L.label("LO", lo[0] + 1, lo[1])
    r4 = L.hpart("R4", 162, 100, lab="B")
    L.wire((r4, 100), (180, 100), (188, 100), (196, 100))
    L.label("Q2_G", 196, 100, 0, "output")
    L.wire((158, 100), (158, 108), (160, 108))
    d3 = L.hpart("D3", 160, 108, lab="B")
    L.wire((d3, 108), (172, 108))
    L.label("Q2_OFF", d3 + 1, 108)
    r5 = L.hpart("R5", 172, 108, lab="B")
    L.wire((r5, 108), (180, 108), (180, 100))
    L.cap_gnd("R7", 188, 100)
    # input gating: HI = PWM_H_IN . EN_PWM, LI = PWM_L_IN . EN_PWM
    L.part("U3", 110, 80, unit=1, lab="IR", dx=-4, dy=-8)
    L.part("U3", 110, 92, unit=2, mirror="x", lab="IR", dx=-4, dy=6)
    a1, b1, y1 = L.pin("U3", "1"), L.pin("U3", "2"), L.pin("U3", "7")
    a2, b2, y2 = L.pin("U3", "5"), L.pin("U3", "6"), L.pin("U3", "3")
    L.wire(y1, hi)
    L.label("HI", y1[0] + 1, y1[1])
    L.wire(y2, (126, y2[1]), (126, li[1]), li)
    L.label("LI", y2[0] + 1, y2[1])
    L.wire(b1, (94, b1[1]), (94, b2[1]), b2)
    L.wire((90, 86), (94, 86))
    L.label("EN_PWM", 90, 86, 180, "input")
    for net, ri, rp, a in (("PWM_H", "R14", "R16", a1), ("PWM_L", "R15", "R17", a2)):
        y = a[1]
        gin(L, net, (62, y), 6)
        rr = L.hpart(ri, 62, y)
        L.wire((rr, y), (70, y), a)
        L.label(f"{net}_IN", 72, y)
        L.wire((70, y), (70, y + 2))
        L.cap_gnd(rp, 70, y + 2, lab="L")
    supply_unit(L, "U3", 3, 112, 120, "+3V3", "C22")
    b, g = c.bst, c.gate
    L.note(f"GATE DRIVER UCC27282\n"
           f"Bootstrap C9 {b['c_bst'] * 1e9:.0f} nF: {b['margin']:.0f} {TIMES} the {b['c_min'] * 1e9:.1f} nF minimum, "
           f"droop {b['droop']:.2f} V\n"
           f"Turn-on through R2/R4: {g['i_on']:.1f} A peak; turn-off through D2/D3 + R3/R5: {g['i_off']:.0f} A peak\n"
           f"R6/R7 hold the gates off without drive; EN = POR_N with C12", 140, 120)
    L.note(f"INPUT GATING\nHI = PWM_H {TIMES} EN_PWM, LI = PWM_L {TIMES} EN_PWM (U3, D-23)\n"
           f"R16/R17 hold the inputs low while the Nucleo is absent", 40, 108)
    return L


# ===================================================================== §3 current sense
def current_sense(sh):
    c = calc()
    d = c.d
    L = Layout(sh, paper="A3")
    # ---------------------------------------------------------------- U4 INA296 (CSA)
    L.part("U4", 90, 70, lab="IL", dx=-2, dy=-9)
    L.label("ISNS_P", 50, 68, 180, "input")
    L.wire((50, 68), (82, 68))                       # IN+  (8)  shunt, inductor side
    L.label("ISNS_N", 50, 72, 180, "input")
    L.wire((50, 72), (82, 72))                       # IN-  (1)  shunt, output side
    decap(L, "C23", (90, 62), "+3V3A", dx=12, rise=12, tap=9)
    L.wire((94, 80), (94, 86))                       # GND  (2)
    L.wire((92, 80), (92, 83), (94, 83))             # NC   (4)  tied to GND
    L.power("GND", 94, 86)
    L.wire((88, 80), (88, 84), (86, 84))             # REF2 (3)
    L.wire((86, 80), (86, 100))                      # REF1 (7)  <- CSA_REF from U5
    L.note(f"CURRENT-SENSE AMPLIFIER\n"
           f"INA296A3, G = {d.csa_gain:.0f} V/V across the {d.r_shunt * 1e3:.0f} m{OHM} shunt R10 (D-04, D-12)\n"
           f"ISNS_RAW = CSA_REF + {d.csa_gain * d.r_shunt:.2f} V/A {TIMES} I_L", 26, 38)
    # ---------------------------------------------------------------- U5 CSA_REF buffer
    L.part("U5", 70, 100, lab="IR", dx=2, dy=4.5)
    m, p, o = L.pin("U5", "4"), L.pin("U5", "3"), L.pin("U5", "1")
    L.label("VREF_TH", 34, 90, 180, "input")
    L.wire((34, 90), (40, 90), (40, 93))
    L.vpart("R18", 40, 93)
    L.wire((40, 99), (40, 102), (40, 105))
    L.wire((40, 102), (50, 102), p)                  # CSA_REF_DIV -> +IN (3)
    L.label("CSA_REF_DIV", 51, 102)
    L.cap_gnd("R19", 40, 105, lab="L")
    L.wire((50, 102), (50, 105))
    L.cap_gnd("C24", 50, 105, lab="L")
    L.wire(o, (78, 100), (86, 100))                  # OUT (1) = CSA_REF
    L.label("CSA_REF", 79, 100)
    L.wire((78, 100), (78, 95), (62, 95), (62, m[1]), m)   # -IN (4): unity-gain follower, over the top
    supply_unit(L, "U5", 2, 96, 112, "+3V3A", "C25")
    rpar = d.r_ref_top * d.r_ref_bot / (d.r_ref_top + d.r_ref_bot)
    L.note(f"CSA REFERENCE\n"
           f"VREF_TH {TIMES} {k(d.r_ref_bot)} / ({k(d.r_ref_top)} + {k(d.r_ref_bot)}) = {c.csa_ref:.3f} V (D-21)\n"
           f"Buffered by U5; C24 filter {TAU} = {rpar * 100e-9 * 1e3:.2f} ms", 26, 118)
    # ---------------------------------------------------------------- filters
    L.wire((98, 70), (106, 70), (110, 70))           # OUT (5) = ISNS_RAW
    L.label("ISNS_RAW", 98, 70)
    L.part("R21", 113, 70, rot=90)
    L.wire((116, 70), (126, 70), (164, 70))          # ISNS_BLK -> U6 IN- (4)
    L.label("ISNS_BLK", 134, 70)
    L.part("C27", 126, 73)
    L.wire((126, 76), (126, 79))
    L.power("GND", 126, 79)
    L.wire((106, 70), (106, 90), (110, 90))          # ADC branch
    L.part("R20", 113, 90, rot=90)
    L.wire((116, 90), (122, 90), (136, 90))
    L.part("C26", 122, 93)
    L.wire((122, 96), (122, 99))
    L.power("GND", 122, 99)
    L.label("ISNS", 136, 90, 0, "output")
    L.note(f"FILTERS\n"
           f"R21/C27: blanking {TAU} = {c.t_blank * 1e6:.2f} {MU}s (D.2 chain)\n"
           f"R20/C26: {TAU} = {c.t_isns * 1e9:.0f} ns to the ADC / COMP1", 108, 104)
    # ---------------------------------------------------------------- U6 OCP comparator
    L.part("U6", 170, 68, lab="IR", dx=2, dy=4.5)
    L.label("VREF_TH", 139, 30, 180, "input")
    L.wire((139, 30), (145, 30), (145, 33))
    L.vpart("R22", 145, 33)
    L.wire((145, 39), (145, 42), (145, 45))
    L.wire((145, 42), (153, 42), (160, 42), (160, 66), (164, 66))   # VTRIP -> IN+ (3)
    L.label("VTRIP", 155, 42)
    L.cap_gnd("R23", 145, 45, lab="L")
    L.wire((153, 42), (153, 45))
    L.cap_gnd("C28", 153, 45)
    decap(L, "C29", (168, 62), "+3V3A", dx=10, rise=12, tap=9)
    dn(L, (168, 74), 4)
    L.wire((176, 68), (196, 68))                     # OUT (1)
    L.label("OCP_N", 196, 68, 0, "output")
    s = c.stack
    L.note(f"OCP COMPARATOR\n"
           f"VTRIP = VREF_TH {TIMES} {k(d.r_trip_bot)} / ({k(d.r_trip_top)} + {k(d.r_trip_bot)}) = {c.ocp['v_trip']:.3f} V\n"
           f"OCP trip ({c.ocp['v_trip']:.3f} {MINUS} {c.csa_ref:.3f}) / {d.csa_gain * d.r_shunt:.2f} = "
           f"{c.ocp['i_trip']:.2f} A, {s['i_max']:.2f} A worst (D-19, D-21)\n"
           f"OCP_N low on overcurrent {ARROW} fault logic", 152, 82)
    # ---------------------------------------------------------------- U15 input current (D-30)
    L.part("U15", 90, 160, lab="IL", dx=-2, dy=-9)
    for net, y in (("ISNS_IN_P", 158), ("ISNS_IN_N", 162)):
        L.label(net, 50, y, 180, "input")
        L.wire((50, y), (82, y))
    decap(L, "C61", (90, 152), "+3V3A", dx=12, rise=12, tap=9)
    L.wire((94, 170), (94, 176))
    L.wire((92, 170), (92, 173), (94, 173))
    L.power("GND", 94, 176)
    L.wire((88, 170), (88, 174), (86, 174))
    L.wire((86, 170), (86, 180), (74, 180))
    L.label("CSA_REF", 74, 180, 180)
    L.wire((98, 160), (110, 160))
    L.label("ISNS_IN_RAW", 98, 160)
    L.part("R54", 113, 160, rot=90)
    L.wire((116, 160), (122, 160), (136, 160))
    L.part("C60", 122, 163)
    L.wire((122, 166), (122, 169))
    L.power("GND", 122, 169)
    L.label("ISNS_IN", 136, 160, 0, "output")
    i = c.iin
    L.note(f"INPUT CURRENT (D-30)\n"
           f"INA296A3 across R53 {d.r_shunt_in * 1e3:.0f} m{OHM}; ISNS_IN = {i['v_zero']:.3f} V + "
           f"{i['volts_per_amp']:.2f} V/A {TIMES} I_in, range {i['clip_lo']:.1f} to +{i['clip_hi']:.1f} A\n"
           f"Full load: {i['at_vin_min']['i_in']:.2f} A at {d.vin_min:.0f} V in, "
           f"{i['at_vin_max']['i_in']:.2f} A at {d.vin_max:.0f} V in; R54/C60 = R20/C26", 26, 190)
    return L


# ===================================================================== §3 fault logic
def fault_logic(sh):
    c = calc()
    d = c.d
    L = Layout(sh, paper="A3")
    # ---------------------------------------------------------------- fault OR
    L.part("U7", 70, 60, unit=1, mirror="x", lab="IR", dx=-4, dy=-6)
    L.part("U7", 110, 64, unit=2, mirror="x", lab="IR", dx=-4, dy=-6)
    por, ovp, y1 = L.pin("U7", "2"), L.pin("U7", "1"), L.pin("U7", "7")
    slow, ocp, y2 = L.pin("U7", "6"), L.pin("U7", "5"), L.pin("U7", "3")
    L.wire((30, por[1]), (36, por[1]), (44, por[1]), por)
    L.label("POR_N", 30, por[1], 180, "bidirectional")
    L.vpart("R27", 44, por[1] - 6)
    L.rail("+3V3", 44, por[1] - 6, rise=2)
    L.wire((36, por[1]), (36, por[1] + 2))
    L.cap_gnd("C32", 36, por[1] + 2, lab="L")
    gin(L, "OVP_N", ovp, 8)
    L.wire(y1, (94, y1[1]), (94, slow[1]), slow)
    L.label("SLOW_FLT_N", y1[0] + 1, y1[1])
    L.wire((52, 70), (96, 70), (96, ocp[1]), ocp)
    L.label("OCP_N", 52, 70, 180, "input")
    L.wire(y2, (128, y2[1]))
    L.label("PRE_N", 128, y2[1])
    L.note(f"FAULT OR\nPRE_N goes low when OCP_N, OVP_N or POR_N is low (D-14, D-23)\n"
           f"POR delay R27/C32 {k(d.r_por)} / {d.c_por * 1e6:.0f} {MU}F: {c.t_por * 1e3:.1f} ms, "
           f"node settles at {c.por['v_high']:.2f} V (D-22)", 26, 80)
    # ---------------------------------------------------------------- latch
    L.part("U8", 160, 64, lab="IL", dx=-7, dy=-9)
    dd, clk, pre, clr = L.pin("U8", "2"), L.pin("U8", "1"), L.pin("U8", "7"), L.pin("U8", "6")
    q, qn, vcc, gnd = L.pin("U8", "5"), L.pin("U8", "3"), L.pin("U8", "8"), L.pin("U8", "4")
    L.wire(pre, (pre[0], 50), (152, 50))
    L.label("PRE_N", 152, 50, 180)
    decap(L, "C31", vcc, "+3V3", dx=8, rise=12, tap=7)
    L.wire(dd, (144, dd[1]), (144, clk[1]), (144, clk[1] + 2))
    L.wire(clk, (144, clk[1]))
    L.power("GND", 144, clk[1] + 2)
    dn(L, gnd)
    L.wire(clr, (clr[0], 86), (152, 86), (140, 86))
    L.label("LATCH_CLR_N", 140, 86, 180, "input")
    L.wire((152, 86), (152, 84))
    L.vpart("R24", 152, 78)
    L.rail("+3V3", 152, 78, rise=2)
    L.wire(qn, (178, qn[1]))
    L.label("LATCH_QN", 178, qn[1], 180)
    L.wire(q, (184, q[1]), (196, q[1]))
    L.label("FAULT", q[0] + 1, q[1])
    r25 = L.hpart("R25", 196, q[1])
    gout(L, "FAULT_NUC", (r25, q[1]), 8)
    L.wire((184, q[1]), (184, q[1] + 2))
    rb = L.vpart("R26", 184, q[1] + 2)
    L.wire((184, rb), (184, rb + 3))
    L.label("FAULT_LED", 184, rb + 2)
    L.part("D4", 184, rb + 6, rot=90)
    dn(L, L.pin("D4", "1"))
    L.note("LATCH\nU8 powers up set; PRE_N low sets it, LATCH_CLR_N from the MCU clears it (D-03, D-14)\n"
           "FAULT drives the MCU input through R25 and the red LED D4", 128, 92)
    # ---------------------------------------------------------------- EN gate
    L.part("U14", 250, 64, unit=1, lab="IR", dx=-4, dy=-6)
    a1, b1, ey = L.pin("U14", "1"), L.pin("U14", "2"), L.pin("U14", "7")
    L.wire((a1[0] - 8, a1[1]), a1)
    L.label("LATCH_QN", a1[0] - 8, a1[1], 180)
    L.wire((b1[0] - 8, b1[1]), b1)
    L.label("PRE_N", b1[0] - 8, b1[1], 180)
    gout(L, "EN_PWM", ey, 8)
    L.note(f"EN GATE\nEN_PWM = ~{{Q}} {TIMES} PRE_N: PWM stops in the same\n"
           f"cycle as the fault, before the latch (D-23)", 228, 46)
    # ---------------------------------------------------------------- REF_EN gate
    L.part("U14", 250, 100, unit=2, mirror="x", lab="IR", dx=-4, dy=6)
    b2, a2, ry = L.pin("U14", "6"), L.pin("U14", "5"), L.pin("U14", "3")
    gin(L, "NUC_3V3", (212, a2[1]), 6)
    r48 = L.hpart("R48", 212, a2[1])
    L.wire((r48, a2[1]), (226, a2[1]), a2)
    L.label("NUC_3V3_SNS", 227, a2[1])
    L.wire((226, a2[1]), (226, a2[1] + 2))
    L.cap_gnd("R49", 226, a2[1] + 2, lab="L")
    L.wire(b2, (b2[0] - 4, b2[1]), (b2[0] - 4, b2[1] - 2))
    L.power("+3V3", b2[0] - 4, b2[1] - 2)
    gout(L, "REF_EN", ry, 8)
    L.note(f"REF_EN GATE\nREF_EN = NUC_3V3 {TIMES} +3V3: the REF35250 stays off while the\n"
           "Nucleo is unpowered, so VREF+ never exceeds VDDA (D-26)", 206, 116)
    # ---------------------------------------------------------------- supplies
    supply_unit(L, "U7", 3, 40, 132, "+3V3", "C30")
    supply_unit(L, "U14", 3, 80, 132, "+3V3", "C56")
    return L


# ===================================================================== §4 OVP and VIN sense
def ovp_sense(sh):
    c = calc()
    d = c.d
    L = Layout(sh, paper="A4")
    L.part("U9", 100, 70, lab="IR", dx=2, dy=4.5)
    inp, inn, out = L.pin("U9", "3"), L.pin("U9", "4"), L.pin("U9", "1")
    # VOUT divider -> IN-
    L.label("VOUT", 34, 60, 180, "input")
    L.wire((34, 60), (40, 60), (40, 63))
    L.vpart("R28", 40, 63)
    L.wire((40, 69), (40, 72), (40, 75))
    L.cap_gnd("R29", 40, 75, lab="L")
    L.wire((40, 72), (48, 72), (60, 72), inn)
    L.wire((48, 72), (48, 75))
    L.cap_gnd("C33", 48, 75)
    L.wire((60, 72), (60, 82), (64, 82))
    L.label("VOUT_OVP", 64, 82, 0, "output")
    # threshold divider -> IN+
    gin(L, "VREF_TH", (78, 42), 4)
    L.wire((78, 42), (78, 44))
    L.vpart("R30", 78, 44)
    L.wire((78, 50), (78, 53), (78, 56))
    L.cap_gnd("R31", 78, 56, lab="L")
    L.wire((78, 53), (86, 53), (90, 53), (90, inp[1]), inp)
    L.label("OVP_THR", 79, 53)
    L.wire((86, 53), (86, 56))
    L.cap_gnd("C34", 86, 56, lab="L")
    decap(L, "C35", L.pin("U9", "5"), "+3V3A", dx=10, rise=10, tap=7)
    dn(L, L.pin("U9", "2"), 3)
    # open-drain output, R32 pull-up
    L.wire(out, (116, out[1]), (124, out[1]))
    L.vpart("R32", 116, out[1] - 6)
    L.rail("+3V3", 116, out[1] - 6, rise=2)
    L.label("OVP_N", 124, out[1], 0, "output")
    o = c.ovp
    L.note(f"OUTPUT OVP\n"
           f"VOUT_OVP = VOUT {TIMES} {o['ratio']:.4f}; threshold {k(d.r_ovthr_top)} / {k(d.r_ovthr_bot)} from "
           f"VREF_TH = {o['v_thr']:.3f} V (D-28)\n"
           f"Trip at VOUT = {o['v_trip']:.1f} V +/-{c.ovp_tol['rel'] * 100:.1f} %; OVP_N open drain, low on overvoltage", 26, 94)
    # VIN sense
    L.rail("VIN", 160, 44, rise=2)
    L.vpart("R33", 160, 44)
    L.wire((160, 50), (160, 53), (160, 56))
    L.cap_gnd("R34", 160, 56, lab="L")
    L.wire((160, 53), (168, 53), (180, 53))
    L.wire((168, 53), (168, 56))
    L.cap_gnd("C36", 168, 56)
    L.label("VIN_SNS", 180, 53, 0, "output")
    v = c.vin
    L.note(f"VIN SENSE\nVIN_SNS = VIN {TIMES} {v['ratio']:.4f} into the ADC / COMP7\n"
           f"{v['r_th']:.0f} {OHM} source, pole {v['f_pole'] / 1e3:.1f} kHz; clips at VIN = {v['vin_fs_ext_ref']:.1f} V",
           142, 72)
    return L


# ===================================================================== §5 aux supplies
def ntc_column(L, x, tag, rt, rfix, cfil, riso, ciso):
    L.label("VREF_TH", x - 6, 100, 180, "input")
    L.wire((x - 6, 100), (x, 100), (x, 102))
    L.vpart(riso, x, 102)
    L.wire((x, 108), (x, 110), (x, 112))
    L.label(f"NTC_TOP_{tag}", x, 111)
    L.wire((x, 110), (x - 8, 110), (x - 8, 112))
    L.cap_gnd(ciso, x - 8, 112, lab="L")
    L.vpart(rt, x, 112)
    L.wire((x, 118), (x, 122), (x, 124))
    L.cap_gnd(rfix, x, 124, lab="L")
    L.wire((x, 122), (x + 8, 122), (x + 20, 122))
    L.wire((x + 8, 122), (x + 8, 124))
    L.cap_gnd(cfil, x + 8, 124)
    L.label(f"NTC_{tag}", x + 20, 122, 0, "output")


def aux_supplies(sh):
    c = calc()
    d = c.d
    L = Layout(sh, paper="A3")
    # ---------------------------------------------------------------- 12 V buck
    L.part("U10", 70, 60, lab="IR", dx=4, dy=12)
    pin = lambda n: L.pin("U10", n)                    # noqa: E731
    vin, en, vcc, pg, ag = pin("2"), pin("9"), pin("5"), pin("1"), pin("6")
    boot, sw, fb, nc = pin("4"), pin("12"), pin("7"), pin("3")
    L.wire((18, 48), (26, 48), (44, 48), (58, 48), (58, vin[1]), vin)
    L.power("VIN", 18, 48)
    L.wire(en, (en[0] - 2, en[1]))
    L.label("U10_EN", en[0] - 2, en[1], 180)
    L.power("VIN", 34, 22)
    L.wire((34, 22), (34, 24))
    L.vpart("R60", 34, 24)
    L.wire((34, 30), (34, 32), (34, 34))
    L.cap_gnd("R61", 34, 34)
    L.label("U10_EN", 34, 32)
    for ref, x in (("C40", 26), ("C41", 44)):
        L.wire((x, 48), (x, 50))
        L.cap_gnd(ref, x, 50, lab="L")
    L.wire(vcc, (52, vcc[1]), (52, vcc[1] + 2))
    L.label("U10_VCC", 53, vcc[1])
    L.cap_gnd("C43", 52, vcc[1] + 2, lab="L")
    L.wire(ag, (ag[0], ag[1] + 3), (pg[0], ag[1] + 3))
    dn(L, pg, 5)
    L.wire(boot, (82, boot[1]), (82, 48), (90, 48), (90, 50))
    L.label("U10_BOOT", 82, 48)
    L.vpart("C42", 90, 50)
    L.wire((90, 56), (90, sw[1]))
    L.wire(sw, (86, sw[1]), (90, sw[1]), (94, sw[1]))
    L.wire(nc, (86, nc[1]), (86, sw[1]))            # pin 3 tied to SW (doc pin table)
    L.label("SW_12", sw[0] + 1, sw[1])
    l2 = L.hpart("L2", 94, sw[1])
    y12 = sw[1]
    L.wire((l2, y12), (108, y12), (112, y12), (122, y12), (136, y12), (146, y12))
    L.rail("+12V", 146, y12, rise=3)
    L.flag("+12V", 112, y12)
    L.wire((108, y12), (108, y12 + 2))
    L.vpart("R40", 108, y12 + 2)
    L.wire((108, y12 + 8), (108, y12 + 10), (108, y12 + 12))
    L.cap_gnd("R41", 108, y12 + 12)
    L.wire(fb, (84, fb[1]), (84, y12 + 10), (108, y12 + 10))
    L.label("U10_FB", 85, y12 + 10)
    for ref, x in (("C44", 122), ("C45", 136)):
        L.wire((x, y12), (x, y12 + 2))
        L.cap_gnd(ref, x, y12 + 2)
    a = c.aux12
    L.note(f"12 V AUX (LMR36015, D-17)\nfs = {d.aux12_fsw / 1e6:.1f} MHz; FB {k(d.aux12_r_fb_top)} / {k(d.aux12_r_fb_bot)} "
           f"{ARROW} {a['vout']:.1f} V\nL2 ripple {a['ripple']:.2f} A p-p", 20, 82)
    # ---------------------------------------------------------------- 3.3 V buck and bead
    L.part("U11", 190, 64, lab="IR", dx=0, dy=-10)
    pin = lambda n: L.pin("U11", n)                    # noqa: E731
    vin, en, pg = pin("2"), pin("3"), pin("8")
    pgnd, agnd, pad, fb, vos, sw = pin("1"), pin("4"), pin("9"), pin("5"), pin("6"), pin("7")
    L.wire((176, 50), (176, 54), (176, vin[1]), vin)
    L.power("+12V", 176, 50)
    L.wire((176, vin[1]), (176, en[1]), en)
    L.wire((176, 54), (170, 54), (170, 56))
    L.cap_gnd("C46", 170, 56, lab="L")
    L.wire(pg, (178, pg[1]), (178, pg[1] + 4), (172, pg[1] + 4))
    L.label("POR_N", 172, pg[1] + 4, 180, "output")
    L.wire(pad, (pad[0], pad[1] + 2), (pgnd[0], pad[1] + 2), (agnd[0], agnd[1] + 2), agnd)
    L.wire(pgnd, (pgnd[0], pgnd[1] + 2), (pgnd[0], pgnd[1] + 4))
    L.power("GND", pgnd[0], pgnd[1] + 4)
    L.wire(fb, (200, fb[1]), (200, fb[1] + 3))
    L.power("GND", 200, fb[1] + 3)
    L.wire(sw, (204, sw[1]))
    L.label("SW_3V3", sw[0] + 1, sw[1])
    y3 = sw[1]
    L.part("L3", 207, y3, rot=90, lab="A")
    L.wire((210, y3), (214, y3), (220, y3), (226, y3), (230, y3))
    L.wire(vos, (214, vos[1]), (214, y3))
    L.wire((220, y3), (220, y3 + 2))
    L.cap_gnd("C47", 220, y3 + 2)
    L.wire((226, y3), (226, y3 - 3))
    L.power("+3V3", 226, y3 - 3)
    L.flag("+3V3", 214, y3)
    fbr = L.hpart("FB1", 230, y3)
    L.wire((fbr, y3), (fbr + 4, y3), (fbr + 8, y3), (fbr + 14, y3))
    L.flag("+3V3A", fbr + 8, y3)
    L.wire((fbr + 8, y3), (fbr + 8, y3 + 2))
    L.cap_gnd("C48", fbr + 8, y3 + 2)
    L.wire((fbr + 14, y3), (fbr + 14, y3 - 3))
    L.power("+3V3A", fbr + 14, y3 - 3)
    L.note("3.3 V (TPS62162, fixed output, D-15)\nPG drives POR_N (pull-up R27 on the fault-logic sheet, D-22)\n"
           "FB1 + C48 make +3V3A for the analog parts", 166, 82)
    # power LED
    L.wire((280, 100), (280, 102))
    L.power("+3V3", 280, 100)
    rb = L.vpart("R42", 280, 102)
    L.wire((280, rb), (280, rb + 3))
    L.label("PWR_LED", 280, rb + 2)
    L.part("D5", 280, rb + 6, rot=90)
    dn(L, L.pin("D5", "1"))
    # ---------------------------------------------------------------- NTCs
    for x, args in ((40, ("HS", "RT1", "R43", "C49", "R50", "C57")), (100, ("LS", "RT2", "R44", "C50", "R51", "C58")),
                    (160, ("L", "RT3", "R45", "C51", "R52", "C59"))):
        ntc_column(L, x, *args)
    n = c.ntc
    L.note(f"NTC DIVIDERS (high-side FET, low-side FET, inductor)\n"
           f"Each fed from VREF_TH through {k(d.r_ntc_iso)} / {d.c_ntc_iso * 1e6:.0f} {MU}F (D-27): "
           f"corner {n['f_corner']:.0f} Hz, start-up {n['i_startup'] * 1e3:.2f} mA\n"
           f"NTC_x = {n['v_at_25']:.2f} V at 25 {DEG}C, ratiometric to the ADC reference", 20, 140)
    return L


# ===================================================================== §6 Nucleo
def nucleo(sh):
    from design import CN7, CN10
    c = calc()
    L = Layout(sh, paper="A3")
    for ref, x, table, lgnd, rgnd_x in (("J3", 60, CN7, 50, 86), ("J4", 220, CN10, 196, 246)):
        L.part(ref, x, 80, lab="IR", dx=-4, dy=-23)
        lg, rg = [], []
        for num, net in sorted(table.items()):
            pp = L.pin(ref, str(num))
            left = num % 2 == 1
            if net == "GND":
                (lg if left else rg).append(pp)
            elif net != "VREF_EXT":
                (gin if left else gout)(L, net, pp, 4, "passive")
        for pp in lg:
            L.wire(pp, (lgnd, pp[1]), (lgnd, pp[1] + 3))
            L.power("GND", lgnd, pp[1] + 3)
        for pp in rg:
            L.wire(pp, (rgnd_x, pp[1]))
        ys = sorted(pp[1] for pp in rg)
        L.wire(*[(rgnd_x, y) for y in ys], (rgnd_x, ys[-1] + 4))
        L.power("GND", rgnd_x, ys[-1] + 4)
    L.note("NUCLEO-G474RE MORPHO (D-10)\nCN7 = J3, CN10 = J4, pin numbers as on the board\n"
           "Unused pins are left open", 40, 116)
    # REF35250 and VREF_EXT
    L.part("U12", 140, 70, lab="IR", dx=4, dy=-8)
    vin, en, gnd, vref = L.pin("U12", "4"), L.pin("U12", "3"), L.pin("U12", "1"), L.pin("U12", "6")
    decap(L, "C52", vin, "+3V3A", dx=-10, rise=10, tap=7)
    gin(L, "REF_EN", en, 10)
    dn(L, gnd, 3)
    L.wire(vref, (150, vref[1]), (156, vref[1]), (166, vref[1]))
    L.wire((150, vref[1]), (150, vref[1] + 2))
    L.cap_gnd("C53", 150, vref[1] + 2)
    L.wire((156, vref[1]), (156, 64), (162, 64))
    L.label("VREF_TH", 162, 64, 0, "output")
    r46 = L.hpart("R46", 166, vref[1])
    j7 = L.pin("J4", "7")
    L.wire((r46, vref[1]), (180, vref[1]), (180, j7[1]), j7)
    L.label("VREF_EXT", 181, j7[1])
    v = c.vref
    L.note(f"ADC / THRESHOLD REFERENCE\nREF35250 2.5 V (D-21); R46 fitted, so VREF+ = VREF_TH (D-26)\n"
           f"Load {v['i_load'] * 1e3:.2f} mA ({v['il_margin']:.1f} {TIMES} margin), "
           f"{v['c_total'] * 1e6:.1f} {MU}F on VREF_TH; enabled by REF_EN", 110, 92)
    return L


LAYOUTS = {"input_protection.kicad_sch": input_protection, "power_stage.kicad_sch": power_stage,
           "gate_driver.kicad_sch": gate_driver, "current_sense.kicad_sch": current_sense,
           "fault_logic.kicad_sch": fault_logic, "ovp_sense.kicad_sch": ovp_sense,
           "aux_supplies.kicad_sch": aux_supplies, "nucleo.kicad_sch": nucleo}
