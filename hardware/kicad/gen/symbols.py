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
    "ISC060N06NM6": ("Q", "60 V N-MOSFET, PG-TDSON-8: 1-3 S, 4 G, 5 D tab (pinout UNVERIFIED: datasheet not in repo)", [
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


def library_tree():
    tree = [Sym("kicad_symbol_lib"), [Sym("version"), 20241209], [Sym("generator"), "syncbuck_gen"],
            [Sym("generator_version"), "1.0"]]
    for name, (ref, descr, pins) in PROJECT_SYMBOLS.items():
        tree.append(symbol_tree(name, ref, descr, pins))
    return tree
