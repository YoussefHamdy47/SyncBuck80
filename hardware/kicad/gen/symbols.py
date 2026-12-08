"""Project symbols (SyncBuck80.kicad_sym) for parts whose pin numbers no KiCad library
symbol matches.  Pin numbers and names are those of the doc's pin tables; the cited page
is in each symbol's Description.

Each pin: (number, name, electrical type, side 'L'/'R', hidden-stacked).
"""
from __future__ import annotations

from sexpr import Sym

Y, N = Sym("yes"), Sym("no")
P = 2.54

PROJECT_SYMBOLS = {
    "UCC27282_DRC": ("U", "UCC27282 half-bridge driver, DRC VSON-10 (SNVSAQ5B Table 5-1 p3)", [
        ("1", "VDD", "power_in", "L"), ("6", "EN", "input", "L"), ("7", "HI", "input", "L"),
        ("8", "LI", "input", "L"), ("2", "NC", "no_connect", "L"), ("9", "VSS", "power_in", "L"),
        ("11", "EP", "passive", "L"),
        ("3", "HB", "passive", "R"), ("4", "HO", "output", "R"), ("5", "HS", "passive", "R"),
        ("10", "LO", "output", "R")]),
    "INA296A3_DDF": ("U", "INA296A3 current-sense amplifier, DDF SOT-23-8 (SBOSA04D Table 5-1 pp2-3)", [
        ("8", "IN+", "input", "L"), ("1", "IN-", "input", "L"), ("7", "REF1", "input", "L"),
        ("3", "REF2", "input", "L"), ("4", "NC", "passive", "L"),
        ("6", "VS", "power_in", "R"), ("5", "OUT", "output", "R"), ("2", "GND", "power_in", "R")]),
    "OPA320xDBV": ("U", "OPA320 op-amp, DBV SOT-23-5 (SBOS513F Pin Functions p4)", [
        ("3", "+IN", "input", "L"), ("4", "-IN", "input", "L"),
        ("5", "V+", "power_in", "R"), ("1", "OUT", "output", "R"), ("2", "V-", "power_in", "R")]),
    "TLV3201xDBV": ("U", "TLV3201 comparator, push-pull, DBV SOT-23-5 (SBOS561C Pin Functions p3)", [
        ("3", "IN+", "input", "L"), ("4", "IN-", "input", "L"),
        ("5", "VCC", "power_in", "R"), ("1", "OUT", "output", "R"), ("2", "GND", "power_in", "R")]),
    "LMV7235xDBV": ("U", "LMV7235 comparator, open drain, DBV SOT-23-5 (SNOS532O Pin Functions p3)", [
        ("3", "IN+", "input", "L"), ("4", "IN-", "input", "L"),
        ("5", "V+", "power_in", "R"), ("1", "VOUT", "open_collector", "R"), ("2", "V-", "power_in", "R")]),
    "SN74LVC1G74_DCU": ("U", "SN74LVC1G74 D flip-flop, DCU VSSOP-8 (SCES794G Pin Functions p4)", [
        ("2", "D", "input", "L"), ("1", "CLK", "input", "L"), ("7", "~{PRE}", "input", "L"),
        ("6", "~{CLR}", "input", "L"),
        ("8", "VCC", "power_in", "R"), ("5", "Q", "output", "R"), ("3", "~{Q}", "output", "R"),
        ("4", "GND", "power_in", "R")]),
    "LMR36015_RNX": ("U", "LMR36015(-Q1) 1.5 A buck, RNX VQFN-HR-12 (SNVSAY8D Pin Functions p5)", [
        ("2", "VIN", "power_in", "L"), ("10", "VIN", "power_in", "L", True), ("9", "EN", "input", "L"),
        ("5", "VCC", "passive", "L"), ("1", "PGND", "power_in", "L"), ("11", "PGND", "power_in", "L", True),
        ("6", "AGND", "power_in", "L"),
        ("12", "SW", "output", "R"), ("3", "NC", "passive", "R"), ("4", "BOOT", "passive", "R"),
        ("7", "FB", "input", "R"), ("8", "PG", "open_collector", "R")]),
    "LM74800_DRR": ("U", "LM74800-Q1 ideal-diode + load-disconnect controller, DRR WSON-12 (SNOSD95C Table 6-1 p3); EP = RTN, leave floating", [
        ("2", "A", "passive", "L"), ("1", "DGATE", "output", "L"), ("12", "C", "passive", "L"),
        ("10", "VS", "passive", "L"), ("11", "CAP", "passive", "L"), ("8", "HGATE", "output", "R"),
        ("9", "OUT", "passive", "R"), ("3", "VSNS", "passive", "L"), ("4", "SW", "passive", "L"),
        ("5", "OV", "input", "L"), ("6", "EN/UVLO", "input", "L"), ("7", "GND", "power_in", "R"),
        ("13", "RTN", "passive", "R")]),
    "ISC060N06NM6": ("Q", "60 V N-MOSFET, PG-TDSON-8: 1-3 S, 4 G, 5 D tab (pinout UNVERIFIED: datasheet not in repo)", [
        ("4", "G", "input", "L"),
        ("5", "D", "passive", "R"), ("1", "S", "passive", "R"), ("2", "S", "passive", "R", True),
        ("3", "S", "passive", "R", True)]),
    "PSMN4R8-100YSE": ("Q", "100 V ASFET N-MOSFET for hot-swap, LFPAK56E (SOT1023): 1-3 S, 4 G, mb D (Nexperia, 25 Jun 2021, p2)", [
        ("4", "G", "input", "L"),
        ("5", "D", "passive", "R"), ("1", "S", "passive", "R"), ("2", "S", "passive", "R", True),
        ("3", "S", "passive", "R", True)]),
}


def _font(size=1.27):
    return [Sym("effects"), [Sym("font"), [Sym("size"), size, size]]]


def _prop(name, value, x, y, hide=False):
    eff = _font()
    if hide:
        eff.append([Sym("hide"), Y])
    return [Sym("property"), name, value, [Sym("at"), x, y, 0], eff]


def layout(pins):
    """Library-coordinate pin positions: left/right columns, stacked pins share the slot."""
    left = [p for p in pins if p[3] == "L"]
    right = [p for p in pins if p[3] == "R"]

    def slots(col):
        out, k = [], -1
        for p in col:
            if not (len(p) > 4 and p[4]):
                k += 1
            out.append((p, k))
        return out, k + 1

    ls, nl = slots(left)
    rs, nr = slots(right)
    n = max(nl, nr)
    namelen = max((len(p[1]) for p in pins), default=2)
    half_w = max(5.08, round((namelen * 1.27 * 2 + 2.54) / 2 / P + 0.5) * P)
    top = (n - 1) / 2 * P
    top = round(top / P) * P
    placed = []
    for p, k in ls:
        placed.append((p, -half_w - P, top - k * P, 0))
    for p, k in rs:
        placed.append((p, half_w + P, top - k * P, 180))
    return placed, half_w, top + P, top - (n - 1) * P - P


def symbol_tree(name, ref, descr, pins, lib_prefix=""):
    if name in GEOMETRY:
        return drawn_symbol(name, ref, descr, pins, lib_prefix)
    placed, hw, ytop, ybot = layout(pins)
    full = f"{lib_prefix}{name}"
    body = [Sym("symbol"), f"{name}_0_1",
            [Sym("rectangle"), [Sym("start"), -hw, ytop], [Sym("end"), hw, ybot],
             [Sym("stroke"), [Sym("width"), 0.254], [Sym("type"), Sym("default")]],
             [Sym("fill"), [Sym("type"), Sym("background")]]]]
    unit = [Sym("symbol"), f"{name}_1_1"]
    for p, x, y, a in placed:
        ptype = "passive" if len(p) > 4 and p[4] else p[2]   # stacked hidden pins: passive, so they create no implicit net
        pin = [Sym("pin"), Sym(ptype), Sym("line"), [Sym("at"), x, y, a], [Sym("length"), P]]
        if len(p) > 4 and p[4]:
            pin.append([Sym("hide"), Y])
        pin += [[Sym("name"), p[1], _font()], [Sym("number"), p[0], _font()]]
        unit.append(pin)
    return [Sym("symbol"), full,
            [Sym("pin_names"), [Sym("offset"), 1.016]],
            [Sym("exclude_from_sim"), N], [Sym("in_bom"), Y], [Sym("on_board"), Y],
            _prop("Reference", ref, 0, ytop + 1.27),
            _prop("Value", name, 0, ybot - 1.27),
            _prop("Footprint", "", 0, 0, True),
            _prop("Datasheet", "", 0, 0, True),
            _prop("Description", descr, 0, 0, True),
            body, unit]


# Hand-drawn bodies, so schematics read like a textbook: inputs on the left, outputs on
# the right, supply on top, ground at the bottom.  Pin numbers, names and types are those
# of PROJECT_SYMBOLS; only the geometry differs.  Library coordinates (y up).
#   name: dict(names=show pin names, numbers=show pin numbers,
#              units=[(shape, {pin: (x, y, angle, length)}), ...])
_TRI = {"3": (-7.62, 2.54, 0, 2.54), "4": (-7.62, -2.54, 0, 2.54), "1": (7.62, 0, 180, 2.54),
        "5": (-2.54, 7.62, 270, 3.81), "2": (-2.54, -7.62, 90, 3.81)}
GEOMETRY = {
    # OPA320 is only used as a unity-gain follower: -IN on top so the feedback runs tight
    # over the amplifier; the supply pins are a separate unit placed at the decoupling cap.
    "OPA320xDBV": dict(names=False, numbers=True, units=[
        ("triangle_inv", {"4": (-7.62, 2.54, 0, 2.54), "3": (-7.62, -2.54, 0, 2.54), "1": (7.62, 0, 180, 2.54)}),
        ("supply", {"5": (0, 5.08, 270, 2.54), "2": (0, -5.08, 90, 2.54)})]),
    "TLV3201xDBV": dict(names=False, numbers=True, units=[("triangle", _TRI)]),
    "LMV7235xDBV": dict(names=False, numbers=True, units=[("triangle", _TRI)]),
    "INA296A3_DDF": dict(names=True, numbers=True, units=[((-7.62, 7.62, 7.62, -10.16), {
        "8": (-10.16, 2.54, 0, 2.54), "1": (-10.16, -2.54, 0, 2.54), "5": (10.16, 0, 180, 2.54),
        "6": (0, 10.16, 270, 2.54), "7": (-5.08, -12.7, 90, 2.54), "3": (-2.54, -12.7, 90, 2.54),
        "4": (2.54, -12.7, 90, 2.54), "2": (5.08, -12.7, 90, 2.54)})]),
    "UCC27282_DRC": dict(names=True, numbers=True, units=[((-7.62, 7.62, 7.62, -7.62), {
        "6": (-5.08, 10.16, 270, 2.54), "1": (2.54, 10.16, 270, 2.54),
        "7": (-10.16, 0, 0, 2.54), "8": (-10.16, -2.54, 0, 2.54), "2": (-10.16, -5.08, 0, 2.54),
        "3": (10.16, 5.08, 180, 2.54), "5": (10.16, 2.54, 180, 2.54), "4": (10.16, 0, 180, 2.54),
        "10": (10.16, -5.08, 180, 2.54),
        "9": (-2.54, -10.16, 90, 2.54), "11": (0, -10.16, 90, 2.54)})]),
    "SN74LVC1G74_DCU": dict(names=True, numbers=True, units=[((-7.62, 7.62, 7.62, -7.62), {
        "2": (-10.16, 2.54, 0, 2.54), "1": (-10.16, -2.54, 0, 2.54),
        "7": (0, 10.16, 270, 2.54), "6": (0, -10.16, 90, 2.54),
        "5": (10.16, 2.54, 180, 2.54), "3": (10.16, -2.54, 180, 2.54),
        "8": (5.08, 10.16, 270, 2.54), "4": (5.08, -10.16, 90, 2.54)})]),
    "LMR36015_RNX": dict(names=True, numbers=True, units=[((-7.62, 7.62, 7.62, -7.62), {
        "2": (-10.16, 5.08, 0, 2.54), "10": (-10.16, 5.08, 0, 2.54), "9": (-10.16, 2.54, 0, 2.54),
        "5": (-10.16, -2.54, 0, 2.54),
        "1": (-2.54, -10.16, 90, 2.54), "11": (-2.54, -10.16, 90, 2.54), "6": (2.54, -10.16, 90, 2.54),
        "4": (10.16, 5.08, 180, 2.54), "12": (10.16, 2.54, 180, 2.54), "3": (10.16, 0, 180, 2.54),
        "7": (10.16, -2.54, 180, 2.54), "8": (10.16, -5.08, 180, 2.54)})]),
    # LM74800: power path along the top (A, DGATE, C, VS, CAP, HGATE, OUT, left to right,
    # as the back-to-back FETs above it), sense ladder inputs left, GND / RTN at the bottom.
    "LM74800_DRR": dict(names=True, numbers=True, units=[((-17.78, 10.16, 17.78, -10.16), {
        "2": (-15.24, 12.7, 270, 2.54), "1": (-10.16, 12.7, 270, 2.54), "12": (-2.54, 12.7, 270, 2.54),
        "10": (0, 12.7, 270, 2.54), "11": (2.54, 12.7, 270, 2.54), "8": (10.16, 12.7, 270, 2.54),
        "9": (15.24, 12.7, 270, 2.54),
        "6": (-20.32, 7.62, 0, 2.54), "3": (-20.32, 2.54, 0, 2.54), "4": (-20.32, 0, 0, 2.54),
        "5": (-20.32, -5.08, 0, 2.54),
        "7": (0, -12.7, 90, 2.54), "13": (5.08, -12.7, 90, 2.54)})]),
    "ISC060N06NM6": dict(names=False, numbers=False, units=[("nmos", {
        "4": (-5.08, 0, 0, 3.81), "5": (2.54, 5.08, 270, 3.302),
        "1": (2.54, -5.08, 90, 3.302), "2": (2.54, -5.08, 90, 3.302), "3": (2.54, -5.08, 90, 3.302)})]),
    "PSMN4R8-100YSE": dict(names=False, numbers=False, units=[("nmos", {
        "4": (-5.08, 0, 0, 3.81), "5": (2.54, 5.08, 270, 3.302),
        "1": (2.54, -5.08, 90, 3.302), "2": (2.54, -5.08, 90, 3.302), "3": (2.54, -5.08, 90, 3.302)})]),
}


def _stroke(w=0.254):
    return [Sym("stroke"), [Sym("width"), w], [Sym("type"), Sym("default")]]


def _poly(*pts, fill="none", w=0.254):
    return [Sym("polyline"), [Sym("pts")] + [[Sym("xy"), x, y] for x, y in pts], _stroke(w),
            [Sym("fill"), [Sym("type"), Sym(fill)]]]


def _text(t, x, y):
    return [Sym("text"), t, [Sym("at"), x, y, 0], [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27]]]]


def _graphics(shape):
    if shape in ("triangle", "triangle_inv"):
        top, bot = ("+", "−") if shape == "triangle" else ("−", "+")
        return [_poly((-5.08, 5.08), (5.08, 0), (-5.08, -5.08), (-5.08, 5.08), fill="background"),
                _text(top, -3.81, 2.54), _text(bot, -3.81, -2.54)], 5.08, -5.08
    if shape == "supply":
        return [[Sym("rectangle"), [Sym("start"), -1.905, 2.54], [Sym("end"), 1.905, -2.54], _stroke(),
                 [Sym("fill"), [Sym("type"), Sym("background")]]],
                _text("V+", 0, 1.27), _text("V−", 0, -1.27)], 2.54, -2.54
    if shape == "nmos":
        return [_poly((-1.27, 1.905), (-1.27, -1.905)),
                _poly((-0.508, 2.286), (-0.508, 1.27), w=0.3), _poly((-0.508, 0.508), (-0.508, -0.508), w=0.3),
                _poly((-0.508, -1.27), (-0.508, -2.286), w=0.3),
                _poly((-0.508, 1.778), (2.54, 1.778)), _poly((-0.508, -1.778), (2.54, -1.778)),
                _poly((-0.508, 0), (2.54, 0), (2.54, -1.778)),
                _poly((-0.254, 0), (0.762, 0.508), (0.762, -0.508), (-0.254, 0), fill="outline"),
                [Sym("circle"), [Sym("center"), 0.635, 0], [Sym("radius"), 2.794], _stroke(),
                 [Sym("fill"), [Sym("type"), Sym("none")]]]], 2.794, -2.794
    x0, y0, x1, y1 = shape
    return [[Sym("rectangle"), [Sym("start"), x0, y0], [Sym("end"), x1, y1], _stroke(),
             [Sym("fill"), [Sym("type"), Sym("background")]]]], y0, y1


def drawn_symbol(name, ref, descr, pins, lib_prefix=""):
    g = GEOMETRY[name]
    full = f"{lib_prefix}{name}"
    byname = {p[0]: p for p in pins}
    subs, ytop, ybot = [], 0, 0
    for u, (shape, geo) in enumerate(g["units"], 1):
        gr, t, b = _graphics(shape)
        ytop, ybot = max(ytop, t), min(ybot, b)
        sub = [Sym("symbol"), f"{name}_{u}_1"] + gr
        placed = set()
        for num, (x, y, a, ln) in geo.items():
            p = byname[num]
            stacked = (x, y) in placed
            placed.add((x, y))
            pin = [Sym("pin"), Sym("passive" if stacked else p[2]), Sym("line"), [Sym("at"), x, y, a],
                   [Sym("length"), ln]]
            if stacked:
                pin.append([Sym("hide"), Y])
            sub.append(pin + [[Sym("name"), p[1], _font()], [Sym("number"), num, _font()]])
        subs.append(sub)
    if set(byname) != {n for _, geo in g["units"] for n in geo}:
        raise ValueError(f"{name}: GEOMETRY pins differ from PROJECT_SYMBOLS")
    head = [Sym("symbol"), full]
    if not g["numbers"]:
        head.append([Sym("pin_numbers"), [Sym("hide"), Y]])
    head.append([Sym("pin_names"), [Sym("offset"), 0.762]] + ([] if g["names"] else [[Sym("hide"), Y]]))
    return head + [[Sym("exclude_from_sim"), N], [Sym("in_bom"), Y], [Sym("on_board"), Y],
                   _prop("Reference", ref, 0, ytop + 1.27), _prop("Value", name, 0, ybot - 1.27),
                   _prop("Footprint", "", 0, 0, True), _prop("Datasheet", "", 0, 0, True),
                   _prop("Description", descr, 0, 0, True)] + subs


def library_tree():
    tree = [Sym("kicad_symbol_lib"), [Sym("version"), 20241209], [Sym("generator"), "syncbuck_gen"],
            [Sym("generator_version"), "1.0"]]
    for name, (ref, descr, pins) in PROJECT_SYMBOLS.items():
        tree.append(symbol_tree(name, ref, descr, pins))
    return tree
