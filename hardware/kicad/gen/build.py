"""Generate the SyncBuck-80 Rev A KiCad schematic, run ERC, export netlist and BOM.

    .venv\\Scripts\\python hardware/kicad/gen/build.py

Writes hardware/kicad/*.kicad_sch, SyncBuck80.kicad_sym, sym-lib-table, the project
file, and hardware/kicad/out/ (ERC report, netlist, BOM).  Every pin gets a short wire
and a net label (global when the net spans sheets), so connectivity is explicit;
placement is a simple flow layout to be tidied by hand.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import uuid
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import design as D                                   # noqa: E402
from kicadlib import KICAD_CLI, footprint_exists, footprint_pads, library_symbol, pins, units  # noqa: E402
from sexpr import Sym, dumps, find, find_all          # noqa: E402
from symbols import PROJECT_SYMBOLS, library_tree, symbol_tree  # noqa: E402
from layout import G, lib_sym, rot, screen, unit_pins  # noqa: E402
from sheet_layouts import LAYOUTS                     # noqa: E402

OUT = HERE.parent
PROJECT = "SyncBuck80"
VERSION = 20250610
Y, N = Sym("yes"), Sym("no")
NS = uuid.UUID("6d1b2c1e-5b1a-4f7e-9c35-80b0c0ffee80")
STUB = 2.54
GRID = 2.54
PAPERS = [("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594)]


def uid(*parts) -> str:
    return str(uuid.uuid5(NS, "/".join(map(str, parts))))


def r4(v):
    return round(v + 0.0, 4)


def font(size=1.27, hide=False, justify=None):
    e = [Sym("effects"), [Sym("font"), [Sym("size"), size, size]]]
    if justify:
        e.append([Sym("justify")] + [Sym(j) for j in justify])
    if hide:
        e.append([Sym("hide"), Y])
    return e


def label_len(text):
    return len(text) * 1.1 + 3.0


def pin_geometry(part, sym):
    """[(pin, unit, dx, dy, out_angle)] in screen offsets from the symbol origin."""
    out = []
    for p in pins(sym):
        dx, dy = rot(p.x, p.y, part.rot)
        ang = (p.angle + 180 + part.rot) % 360
        out.append((p, dx, dy, ang))
    return out


DIRS = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}


def unit_block(part, sym, unit):
    """Pins belonging to one placed unit, and its bounding box (screen offsets)."""
    geo = [g for g in pin_geometry(part, sym) if g[0].unit in (0, unit)]
    if unit != units(sym)[0]:
        geo = [g for g in geo if g[0].unit == unit]
    xs, ys = [0.0], [0.0]
    for p, dx, dy, a in geo:
        net = part.pins.get(p.number)
        ex, ey = DIRS[a]
        ln = STUB + (label_len(net) if net else 1)
        xs += [dx, dx + ex * ln]
        ys += [dy, dy + ey * ln]
    body = [b for sub in find_all(sym, "symbol") for b in find_all(sub, "rectangle")]
    for b in body:
        for k in ("start", "end"):
            pt = find(b, k)
            sx, sy = rot(float(pt[1]), float(pt[2]), part.rot)
            xs.append(sx), ys.append(sy)
    return geo, (min(xs) - 3, min(ys) - 6, max(xs) + 3, max(ys) + 6)


# ------------------------------------------------------------------ sheets
def check_design():
    """Every pin of every symbol is assigned, every footprint exists and has those pads."""
    errors = []
    refs = set()
    for sh in D.SHEETS:
        for part in sh.parts:
            if part.ref in refs:
                errors.append(f"duplicate {part.ref}")
            refs.add(part.ref)
            sym = lib_sym(part.symbol)
            numbers = {p.number for p in pins(sym)}
            if set(part.pins) != numbers:
                errors.append(f"{part.ref}: pins {sorted(set(part.pins) ^ numbers)} differ from symbol {part.symbol}")
            if not footprint_exists(part.footprint):
                errors.append(f"{part.ref}: footprint {part.footprint} not in the KiCad library")
            elif not numbers <= footprint_pads(part.footprint):
                errors.append(f"{part.ref}: pads {sorted(numbers - footprint_pads(part.footprint))} missing "
                              f"in {part.footprint}")
    if errors:
        raise SystemExit("design errors:\n  " + "\n  ".join(errors))


def net_sheets():
    where = defaultdict(set)
    for sh in D.SHEETS:
        for part in sh.parts:
            for net in part.pins.values():
                if net:
                    where[net].add(sh.file)
    return where


def build_sheet(sh, root_uuid, sheet_uuid, where, flags_here):
    if sh.file in LAYOUTS:
        return build_laid_sheet(sh, LAYOUTS[sh.file](sh), root_uuid, sheet_uuid, flags_here)
    path = f"/{root_uuid}/{sheet_uuid}"
    lib_syms, items, used = {}, [], set()
    blocks = []
    for part in sh.parts:
        sym = lib_sym(part.symbol)
        lib_syms[part.symbol] = sym
        for u in units(sym):
            geo, bbox = unit_block(part, sym, u)
            blocks.append((part, sym, u, geo, bbox))
    for net in flags_here:
        sym = library_symbol("power:PWR_FLAG")
        lib_syms["power:PWR_FLAG"] = sym
        part = D.Part(f"#FLG_{net}", "power:PWR_FLAG", "PWR_FLAG", "", {"1": net})
        geo, bbox = unit_block(part, sym, 1)
        blocks.append((part, sym, 1, geo, bbox))

    # flow layout
    for paper, pw, ph in PAPERS:
        x0, y0, xmax = 20.0, 30.0, pw - 20
        x, y, row_h, placed = x0, y0, 0.0, []
        for blk in blocks:
            bx0, by0, bx1, by1 = blk[4]
            w, h = bx1 - bx0, by1 - by0
            if x + w > xmax and x > x0:
                x, y, row_h = x0, y + row_h + 5, 0.0
            ox = math.ceil((x - bx0) / GRID) * GRID
            oy = math.ceil((y - by0) / GRID) * GRID
            placed.append((blk, ox, oy))
            x, row_h = ox + bx1 + 5, max(row_h, oy + by1 - y)
        if y + row_h < ph - 40:
            break

    for (part, sym, u, geo, bbox), ox, oy in placed:
        items += place(part, sym, u, geo, bbox, ox, oy, path, where, sh.file)

    tree = [Sym("kicad_sch"), [Sym("version"), VERSION], [Sym("generator"), "syncbuck_gen"],
            [Sym("generator_version"), "1.0"], [Sym("uuid"), sheet_uuid], [Sym("paper"), paper],
            title_block(sh.title),
            [Sym("lib_symbols")] + list(lib_syms.values())] + items + [[Sym("embedded_fonts"), N]]
    return tree


def mm(v):
    return r4(v * G)


def build_laid_sheet(sh, L, root_uuid, sheet_uuid, flags_here):
    """Draw a sheet from its hand layout, after proving the drawing makes design.py's nets."""
    path = f"/{root_uuid}/{sheet_uuid}"
    parts = {p.ref: p for p in sh.parts}
    want = {(p.ref, u) for p in sh.parts for u in units(lib_sym(p.symbol))}
    if want != set(L.places):
        raise SystemExit(f"{sh.file}: placed units differ from design.py: {sorted(want ^ set(L.places))}")
    if sorted(flags_here) != sorted(n for n, *_ in L.flags):
        raise SystemExit(f"{sh.file}: PWR_FLAGs drawn {sorted(n for n, *_ in L.flags)}, needed {sorted(flags_here)}")
    lib_syms, items, pin_pts = {}, [], {}
    for (ref, unit), pl in L.places.items():
        sym = lib_sym(parts[ref].symbol)
        lib_syms[parts[ref].symbol] = sym
        for p in unit_pins(sym, unit):
            dx, dy = screen(p, pl.rot, pl.mirror)
            gx, gy = pl.x + dx / G, pl.y + dy / G
            if abs(gx - round(gx)) > 1e-6 or abs(gy - round(gy)) > 1e-6:
                raise SystemExit(f"{ref} pin {p.number} off the 50 mil grid")
            pin_pts[(ref, p.number)] = (round(gx), round(gy))
    try:
        nets, junctions, wired = L.connectivity(pin_pts)
    except ValueError as e:
        raise SystemExit(f"{sh.file}: {e}")
    bad = [f"{r}.{n}: drawn {nets[(r, n)]}, design {parts[r].pins[n]}" for r, n in pin_pts
           if nets[(r, n)] != parts[r].pins[n]]
    if bad:
        raise SystemExit(f"{sh.file}: drawing does not match design.py:\n  " + "\n  ".join(sorted(bad)))

    for (ref, unit), pl in L.places.items():
        items.append(laid_symbol(parts[ref], lib_syms[parts[ref].symbol], pl, path, sh.file))
    for (ref, num), (x, y) in sorted(pin_pts.items()):
        if parts[ref].pins[num] is None:
            items.append([Sym("no_connect"), [Sym("at"), mm(x), mm(y)], [Sym("uuid"), uid(sh.file, "nc", ref, num)]])
    for i, pl in enumerate(L.wires):
        for j, (a, b) in enumerate(zip(pl, pl[1:])):
            items.append([Sym("wire"), [Sym("pts"), [Sym("xy"), mm(a[0]), mm(a[1])], [Sym("xy"), mm(b[0]), mm(b[1])]],
                          [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]],
                          [Sym("uuid"), uid(sh.file, "w", i, j)]])
    for x, y in sorted(junctions):
        items.append([Sym("junction"), [Sym("at"), mm(x), mm(y)], [Sym("diameter"), 0],
                      [Sym("color"), 0, 0, 0, 0], [Sym("uuid"), uid(sh.file, "j", x, y)]])
    sheet_no = D.SHEETS.index(sh) + 1
    for k, (net, x, y) in enumerate(L.powers):
        lid = POWER_SYMBOL.get(net, "power:VCC")
        lib_syms[lid] = library_symbol(lid)
        down = net == "GND"
        items.append(power_symbol(lid, f"#PWR{sheet_no}{k + 1:02d}", net, x, y, mm(y + 3) if down else mm(y - 3.2),
                                  uid(sh.file, "pwr", k), path, hide_value=False))
    for k, (net, x, y) in enumerate(L.flags):
        lib_syms["power:PWR_FLAG"] = library_symbol("power:PWR_FLAG")
        ref = f"#FLG0{sorted(D.PWR_FLAG_NETS).index(net) + 1}"
        items.append(power_symbol("power:PWR_FLAG", ref, "PWR_FLAG", x, y, mm(y - 3.2), uid(sh.file, "flg", k),
                                  path, hide_value=False))
    where = net_sheets()
    for net, *_, kind in L.labels:
        if (kind == "local") == (len(where[net]) > 1):
            raise SystemExit(f"{sh.file}: {net} needs a {'global' if kind == 'local' else 'local'} label")
    for k, (net, x, y, a, kind) in enumerate(L.labels):
        if kind == "local":
            items.append([Sym("label"), net, [Sym("at"), mm(x), mm(y), a],
                          font(justify=["left" if a in (0, 90) else "right", "bottom"]),
                          [Sym("uuid"), uid(sh.file, "l", k)]])
        else:
            items.append([Sym("global_label"), net, [Sym("shape"), Sym(kind)], [Sym("at"), mm(x), mm(y), a],
                          [Sym("fields_autoplaced"), Y], font(justify=["left" if a in (0, 90) else "right"]),
                          [Sym("uuid"), uid(sh.file, "gl", k)],
                          [Sym("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [Sym("at"), mm(x), mm(y), 0],
                           font(hide=True)]])
    for k, (text, x, y) in enumerate(L.notes):
        items.append([Sym("text"), text, [Sym("exclude_from_sim"), N], [Sym("at"), mm(x), mm(y), 0],
                      font(justify=["left", "top"]), [Sym("uuid"), uid(sh.file, "t", k)]])
    return [Sym("kicad_sch"), [Sym("version"), VERSION], [Sym("generator"), "syncbuck_gen"],
            [Sym("generator_version"), "1.0"], [Sym("uuid"), sheet_uuid], [Sym("paper"), L.paper],
            title_block(sh.title), [Sym("lib_symbols")] + list(lib_syms.values())] + items + [[Sym("embedded_fonts"), N]]


POWER_SYMBOL = {"GND": "power:GND"}


def power_symbol(lid, ref, value, x, y, vy, sid, path, hide_value):
    return [Sym("symbol"), [Sym("lib_id"), lid], [Sym("at"), mm(x), mm(y), 0], [Sym("unit"), 1],
            [Sym("exclude_from_sim"), N], [Sym("in_bom"), N], [Sym("on_board"), N], [Sym("dnp"), N],
            [Sym("uuid"), sid],
            [Sym("property"), "Reference", ref, [Sym("at"), mm(x), mm(y), 0], font(hide=True)],
            [Sym("property"), "Value", value, [Sym("at"), mm(x), vy, 0], font(hide=hide_value)],
            [Sym("property"), "Footprint", "", [Sym("at"), mm(x), mm(y), 0], font(hide=True)],
            [Sym("property"), "Datasheet", "", [Sym("at"), mm(x), mm(y), 0], font(hide=True)],
            [Sym("property"), "Description", "", [Sym("at"), mm(x), mm(y), 0], font(hide=True)],
            [Sym("pin"), "1", [Sym("uuid"), uid(sid, "pin", 1)]],
            [Sym("instances"), [Sym("project"), PROJECT,
                                [Sym("path"), path, [Sym("reference"), ref], [Sym("unit"), 1]]]]]


def laid_symbol(part, sym, pl, path, sheet_file):
    sid = uid(sheet_file, part.ref, pl.unit)
    x, y = pl.x, pl.y
    if pl.lab in ("R", "L"):                     # vertical part: ref above value, beside the body
        sx, j = (x + 2, ["left"]) if pl.lab == "R" else (x - 2, ["right"])
        rp, vp = (sx, y - 0.6), (sx, y + 1.0)
    elif pl.lab == "T":                          # horizontal part: ref above, value below
        rp, vp, j = (x + pl.dx, y - 2.2), (x + pl.dx, y + 2.6), None
    elif pl.lab == "A":                          # horizontal part: both above (a wire runs below)
        rp, vp, j = (x + pl.dx, y - 3.6), (x + pl.dx, y - 2.2), None
    elif pl.lab == "B":                          # horizontal part: both below (a wire runs above)
        rp, vp, j = (x + pl.dx, y + 2.6), (x + pl.dx, y + 4.0), None
    else:                                        # IC: two lines at (dx, dy) from its origin
        j = ["right"] if pl.lab == "IL" else ["left"]
        rp, vp = (x + pl.dx, y + pl.dy), (x + pl.dx, y + pl.dy + 1.4)
    ang = pl.rot % 180                           # KiCad adds the symbol rotation: keep text horizontal
    if j and not pl.mirror and (pl.rot + ang) % 360 == 180:
        j = ["left" if j == ["right"] else "right"]  # KiCad turns upside-down text and swaps its justification
    props = [[Sym("property"), "Reference", part.ref, [Sym("at"), mm(rp[0]), mm(rp[1]), ang], font(justify=j)],
             [Sym("property"), "Value", part.value, [Sym("at"), mm(vp[0]), mm(vp[1]), ang],
              font(justify=j, hide=pl.unit > 1)]]
    for k, v in (("Footprint", part.footprint), ("Datasheet", ""), ("Description", ""),
                 ("MPN", part.mpn), ("Status", part.status)):
        props.append([Sym("property"), k, v, [Sym("at"), mm(x), mm(y), 0], font(hide=True)])
    node = [Sym("symbol"), [Sym("lib_id"), part.symbol], [Sym("at"), mm(x), mm(y), pl.rot]]
    if pl.mirror:
        node.append([Sym("mirror"), Sym(pl.mirror)])
    bom = N if part.symbol == "Device:NetTie_2" else Y
    node += [[Sym("unit"), pl.unit], [Sym("exclude_from_sim"), N], [Sym("in_bom"), bom], [Sym("on_board"), Y],
            [Sym("dnp"), Y if part.dnp else N], [Sym("uuid"), sid]] + props
    for p in unit_pins(sym, pl.unit):
        node.append([Sym("pin"), p.number, [Sym("uuid"), uid(sid, "pin", p.number)]])
    node.append([Sym("instances"), [Sym("project"), PROJECT,
                                    [Sym("path"), path, [Sym("reference"), part.ref], [Sym("unit"), pl.unit]]]])
    return node


def title_block(title):
    return [Sym("title_block"), [Sym("title"), f"SyncBuck-80 Rev A: {title}"], [Sym("date"), "2026-12-08"],
            [Sym("rev"), "A"], [Sym("comment"), 1, "Generated by hardware/kicad/gen/build.py from docs/schematic-design.md"],
            [Sym("comment"), 2, "Before layout: change gen/design.py and regenerate. After layout starts: see gen/README.md"]]


def place(part, sym, unit, geo, bbox, ox, oy, path, where, sheet_file):
    is_flag = part.ref.startswith("#FLG")
    sid = uid(sheet_file, part.ref, unit)
    props = []
    top, bot = oy + bbox[1] + 4, oy + bbox[3] - 4
    ref = f"#FLG0{sorted(D.PWR_FLAG_NETS).index(part.pins['1']) + 1}" if is_flag else part.ref
    props.append([Sym("property"), "Reference", ref, [Sym("at"), r4(ox), r4(top), 0], font(hide=is_flag)])
    props.append([Sym("property"), "Value", part.value, [Sym("at"), r4(ox), r4(bot), 0], font()])
    props.append([Sym("property"), "Footprint", part.footprint, [Sym("at"), r4(ox), r4(oy), 0], font(hide=True)])
    props.append([Sym("property"), "Datasheet", "", [Sym("at"), r4(ox), r4(oy), 0], font(hide=True)])
    props.append([Sym("property"), "Description", "", [Sym("at"), r4(ox), r4(oy), 0], font(hide=True)])
    if not is_flag:
        props.append([Sym("property"), "MPN", part.mpn, [Sym("at"), r4(ox), r4(oy), 0], font(hide=True)])
        props.append([Sym("property"), "Status", part.status, [Sym("at"), r4(ox), r4(oy), 0], font(hide=True)])
    node = [Sym("symbol"), [Sym("lib_id"), part.symbol], [Sym("at"), r4(ox), r4(oy), part.rot],
            [Sym("unit"), unit], [Sym("exclude_from_sim"), N],
            [Sym("in_bom"), N if is_flag else Y], [Sym("on_board"), N if is_flag else Y],
            [Sym("dnp"), Y if part.dnp else N], [Sym("uuid"), sid]] + props
    for p, *_ in geo:
        node.append([Sym("pin"), p.number, [Sym("uuid"), uid(sid, "pin", p.number)]])
    node.append([Sym("instances"), [Sym("project"), PROJECT,
                                    [Sym("path"), path, [Sym("reference"), ref], [Sym("unit"), unit]]]])
    items = [node]

    seen = {}
    for p, dx, dy, a in geo:
        px, py = r4(ox + dx), r4(oy + dy)
        net = part.pins.get(p.number)
        key = (px, py)
        if key in seen:
            if seen[key] != net:
                raise SystemExit(f"{part.ref}: stacked pins at {key} on different nets {seen[key]} / {net}")
            continue
        seen[key] = net
        if net is None:
            items.append([Sym("no_connect"), [Sym("at"), px, py], [Sym("uuid"), uid(sid, "nc", p.number)]])
            continue
        ex, ey = DIRS[a]
        qx, qy = r4(px + ex * STUB), r4(py + ey * STUB)
        items.append([Sym("wire"), [Sym("pts"), [Sym("xy"), px, py], [Sym("xy"), qx, qy]],
                      [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]],
                      [Sym("uuid"), uid(sid, "w", p.number)]])
        just = {0: ["left", "bottom"], 90: ["left", "bottom"], 180: ["right", "bottom"], 270: ["right", "bottom"]}[a]
        if len(where[net]) > 1:
            gj = {0: ["left"], 90: ["left"], 180: ["right"], 270: ["right"]}[a]
            items.append([Sym("global_label"), net, [Sym("shape"), Sym("passive")], [Sym("at"), qx, qy, a],
                          [Sym("fields_autoplaced"), Y], font(justify=gj), [Sym("uuid"), uid(sid, "gl", p.number)],
                          [Sym("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [Sym("at"), qx, qy, 0],
                           font(hide=True)]])
        else:
            items.append([Sym("label"), net, [Sym("at"), qx, qy, a], font(justify=just),
                          [Sym("uuid"), uid(sid, "l", p.number)]])
    return items


def build_root(root_uuid, sheet_uuids):
    items = []
    for i, (sh, su) in enumerate(zip(D.SHEETS, sheet_uuids)):
        x, y = 25.4 + (i % 4) * 96.52, 40.64 + (i // 4) * 60.96
        items.append([Sym("sheet"), [Sym("at"), x, y], [Sym("size"), 76.2, 38.1],
                      [Sym("exclude_from_sim"), N], [Sym("in_bom"), Y], [Sym("on_board"), Y], [Sym("dnp"), N],
                      [Sym("fields_autoplaced"), Y],
                      [Sym("stroke"), [Sym("width"), 0.1524], [Sym("type"), Sym("solid")]],
                      [Sym("fill"), [Sym("color"), 0, 0, 0, 0.0]], [Sym("uuid"), su],
                      [Sym("property"), "Sheetname", sh.name, [Sym("at"), x, r4(y - 0.7116), 0],
                       font(justify=["left", "bottom"])],
                      [Sym("property"), "Sheetfile", sh.file, [Sym("at"), x, r4(y + 38.6784), 0],
                       font(justify=["left", "top"])],
                      [Sym("instances"), [Sym("project"), PROJECT,
                                          [Sym("path"), f"/{root_uuid}", [Sym("page"), str(i + 2)]]]]])
    notes = ("One sheet per block of docs/schematic-design.md. Nets that cross sheets use global labels; "
             "PWR_FLAGs mark rails fed through passives or connectors (schematic-design.md section 8).")
    items.append([Sym("text"), notes, [Sym("exclude_from_sim"), N], [Sym("at"), 25.4, 25.4, 0],
                  font(justify=["left", "bottom"]), [Sym("uuid"), uid("root", "note")]])
    return [Sym("kicad_sch"), [Sym("version"), VERSION], [Sym("generator"), "syncbuck_gen"],
            [Sym("generator_version"), "1.0"], [Sym("uuid"), root_uuid], [Sym("paper"), "A3"],
            title_block("Root"), [Sym("lib_symbols")]] + items + [
        [Sym("sheet_instances"), [Sym("path"), "/", [Sym("page"), "1"]]], [Sym("embedded_fonts"), N]]


def write(path: Path, tree):
    path.write_text(dumps(tree) + "\n", encoding="utf-8", newline="\n")


def project_file():
    return {"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 3},
            "erc": {"rule_severities": {}},
            "sheets": [[uid("root"), "Root"]] + [[uid("sheet", s.file), s.name] for s in D.SHEETS],
            "text_variables": {}}


def generate():
    check_design()
    root_uuid = uid("root")
    sheet_uuids = [uid("sheet", s.file) for s in D.SHEETS]
    where = net_sheets()
    flags = defaultdict(list)
    drawn = {s.file: [n for n, *_ in LAYOUTS[s.file](s).flags] for s in D.SHEETS if s.file in LAYOUTS}
    for net in D.PWR_FLAG_NETS:
        at = [f for f, ns in drawn.items() for n in ns if n == net]
        if len(at) > 1:
            raise SystemExit(f"PWR_FLAG {net} drawn on {at}")
        first = at[0] if at else next(s.file for s in D.SHEETS if s.file in where[net])
        flags[first].append(net)
    for sh, su in zip(D.SHEETS, sheet_uuids):
        write(OUT / sh.file, build_sheet(sh, root_uuid, su, where, flags[sh.file]))
    write(OUT / f"{PROJECT}.kicad_sch", build_root(root_uuid, sheet_uuids))
    write(OUT / f"{PROJECT}.kicad_sym", library_tree())
    (OUT / "sym-lib-table").write_text(
        '(sym_lib_table\n\t(version 7)\n\t(lib (name "SyncBuck80")(type "KiCad")'
        '(uri "${KIPRJMOD}/SyncBuck80.kicad_sym")(options "")(descr "SyncBuck-80 project symbols"))\n)\n',
        encoding="utf-8", newline="\n")
    pro = OUT / f"{PROJECT}.kicad_pro"
    if not pro.exists():
        pro.write_text(json.dumps(project_file(), indent=2) + "\n", encoding="utf-8", newline="\n")


def cli(*args):
    r = subprocess.run([str(KICAD_CLI), *args], capture_output=True, text=True)
    if r.returncode not in (0, 5):     # 5: ERC violations found (--exit-code-violations)
        raise SystemExit(f"kicad-cli {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r


def run_cli():
    out = OUT / "out"
    out.mkdir(exist_ok=True)
    root = str(OUT / f"{PROJECT}.kicad_sch")
    cli("sch", "erc", "--format", "json", "--severity-all", "--units", "mm", "-o", str(out / "erc.json"), root)
    cli("sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out / f"{PROJECT}.net"), root)
    cli("sch", "export", "bom", "-o", str(out / f"{PROJECT}_bom.csv"),
        "--fields", "Reference,Value,Footprint,MPN,Status,${QUANTITY},${DNP}",
        "--labels", "Refs,Value,Footprint,MPN,Status,Qty,DNP",
        "--group-by", "Value,Footprint,MPN,Status,${DNP}", "--sort-field", "Reference", root)
    cli("sch", "export", "pdf", "-o", str(out / f"{PROJECT}.pdf"), root)
    erc = json.loads((out / "erc.json").read_text(encoding="utf-8"))
    viol = [(v["severity"], v["type"], v["description"], [i["description"] for i in v["items"]])
            for s in erc["sheets"] for v in s["violations"]]
    return viol


if __name__ == "__main__":
    generate()
    viol = run_cli()
    for v in viol:
        print(*v)
    print(f"ERC: {len(viol)} violations")
