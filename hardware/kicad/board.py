"""Phase 3a part 3: board setup (outline, stackup, rules, footprints by block; no routing).

Run once with KiCad's Python from this folder, with a netlist exported by kicad-cli:
  <KiCad>/bin/python.exe board.py out/SyncBuck80.net
It refuses to overwrite a board that already has tracks. After layout starts, edit in KiCad.

Frame: origin = shield top-left, x right, y down, mm. Nucleo mechanics: UM2505 Rev 7
Figure 6 (p11); Morpho pinout Table 16 (p32-33). The Nucleo is turned 90 degrees (USB to
the left), so CN10 is the top header and CN7 the bottom one.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "gen"))
import sexpr  # noqa: E402

PCB = HERE / "SyncBuck80.kicad_pcb"
PRO = HERE / "SyncBuck80.kicad_pro"
DRU = HERE / "SyncBuck80.kicad_dru"
FPLIBS = Path(sys.executable).parents[1] / "share/kicad/footprints"

ORIGIN = (50.0, 50.0)          # board top-left on the sheet
W, H = 100.0, 80.0
HOLES = [(3.2, 3.0), (96.8, 3.0), (3.2, 77.0), (96.8, 77.0)]

# Nucleo (u across 0..70, v down from the USB end) -> shield (x, y)
PIN1_X = 4.0
PIN1_V = 82.5 - 5.04 - 18 * 2.54            # 31.74
X0, Y0 = PIN1_X - PIN1_V, H / 2 + 35.0


def nuc(u, v):
    return X0 + v, Y0 - u


CN7_PIN1 = nuc((70 - 63.5) / 2, PIN1_V)              # odd column, u = 3.25
CN10_PIN1 = nuc(70 - (70 - 63.5) / 2 - 2.54, PIN1_V)  # odd column, u = 64.21

# Fixed placements: ref -> (x, y, angle). Everything else is packed near what it connects to.
ANCHORS = {
    # connectors, power edge on the right
    "J1": (93.0, 15.5, 90), "J2": (93.0, 61.0, 90),
    # input chain along the top, right to left
    "F1": (83.5, 8.0, 180), "D1": (82.0, 15.5, 180), "Q3": (74.5, 8.5, 180),
    "Q4": (65.0, 8.5, 0), "R53": (55.5, 8.5, 180), "U1": (70.0, 17.5, 0),
    # hot loop and power stage
    "C3": (59.0, 26.0, 0), "C4": (59.0, 29.5, 0), "C5": (59.0, 33.0, 0),
    "C6": (59.0, 36.5, 0), "C7": (59.0, 40.0, 0), "C8": (59.0, 43.5, 0),
    "Q1": (67.0, 30.0, 0), "Q2": (67.0, 39.5, 0), "U2": (66.0, 49.0, 90),
    "C2": (55.0, 50.8, 0), "L1": (82.5, 33.0, 0), "R10": (83.0, 47.0, 270),
    "C15": (71.5, 70.5, 0), "C16": (85.0, 70.5, 0),
    # NTCs at what they sense
    "RT1": (72.5, 28.0, 90), "RT2": (72.5, 41.5, 90), "RT3": (93.0, 33.0, 90),
    # aux supplies, bottom of the middle strip
    "U10": (56.0, 59.5, 0), "L2": (55.5, 65.0, 0), "U11": (56.0, 71.5, 0), "L3": (61.5, 71.5, 0),
    # analog / sense island and logic between the headers
    "U15": (46.0, 18.0, 0), "U4": (46.0, 52.0, 0), "U5": (40.0, 52.0, 0), "U6": (40.0, 45.0, 0),
    "U9": (33.0, 45.0, 0), "U13": (46.0, 61.0, 0), "U12": (16.0, 55.0, 0),
    "U3": (42.0, 28.0, 0), "U7": (33.0, 28.0, 0), "U8": (24.0, 28.0, 0), "U14": (15.0, 28.0, 0),
}
# search box (x1, y1, x2, y2) per sheet for the packed parts
REGION = {
    "/Input protection/": (51, 1, 99, 24),
    "/Power stage/": (52, 20, 99, 79),
    "/Gate driver/": (36, 22, 78, 56),
    "/Current sense and OCP/": (24, 13, 52, 67),
    "/Fault logic/": (8, 13, 50, 42),
    "/OVP and VIN sense/": (20, 33, 50, 67),
    "/Aux supplies and NTCs/": (8, 40, 68, 78),
    "/Nucleo interface/": (6, 40, 24, 67),
}
# targets for parts whose nets do not say where they belong
TARGET = {
    "NT1": (80.0, 44.0), "NT2": (80.0, 50.0), "NT3": (89.0, 62.0),
    "NT4": (57.5, 12.5), "NT5": (53.5, 12.5),
    "C17": (75, 55), "C18": (75, 58), "C19": (80, 58), "C20": (80, 55),
    "R1": (55, 51),                      # in series with C2
    "C40": (63, 54), "C41": (63, 58),
    "C49": (36, 65), "C50": (40, 65), "C51": (32, 65),
    "C57": (62, 25), "C58": (62, 45), "C59": (88, 25),
}

NETCLASSES = {  # layout-plan.md section 7
    "Default": dict(track=0.2, clearance=0.15),
    "Power": dict(track=2.7, clearance=0.3),
    "Gate": dict(track=0.4, clearance=0.2),
    "Kelvin": dict(track=0.2, clearance=0.2),
}
PATTERNS = {
    "Power": ["VIN", "VOUT", "SW", "/Input protection/VIN_CONN", "/Input protection/VIN_FUSED",
              "/Input protection/VIN_CD", "/Input protection/VIN_RP", "/Power stage/L_SH"],
    "Gate": ["/Gate driver/HB", "/Gate driver/HO", "/Gate driver/LO", "/Gate driver/Q1_OFF",
             "/Gate driver/Q2_OFF", "Q1_G", "Q2_G", "/Input protection/Q3_GATE",
             "/Input protection/Q4_GATE"],
    "Kelvin": ["ISNS_P", "ISNS_N", "ISNS_IN_P", "ISNS_IN_N", "/Power stage/VOUT_KS"],
}
FINE_PITCH = ["U1", "U2", "U10"]  # power nets on 0.5 mm pitch pads: 0.15 mm inside the courtyard
STACKUP = [  # 1.6 mm, 1 oz; prepreg/core thicknesses are UNVERIFIED (fab stack not on file)
    ("F.Cu", "copper", 0.035), ("dielectric 1", "prepreg", 0.2104), ("In1.Cu", "copper", 0.035),
    ("dielectric 2", "core", 1.04), ("In2.Cu", "copper", 0.035),
    ("dielectric 3", "prepreg", 0.2104), ("B.Cu", "copper", 0.035),
]


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(ORIGIN[0] + x), pcbnew.FromMM(ORIGIN[1] + y))


def local(p):
    return pcbnew.ToMM(p.x) - ORIGIN[0], pcbnew.ToMM(p.y) - ORIGIN[1]


def val(node, key):
    f = sexpr.find(node, key)
    return str(f[1]) if f and len(f) > 1 else ""


def read_netlist(path):
    tree = sexpr.loads(Path(path).read_text(encoding="utf-8"))
    comps = {}
    for c in sexpr.find_all(sexpr.find(tree, "components"), "comp"):
        sp = sexpr.find(c, "sheetpath")
        fields = {val(f, "name"): str(f[2]) if len(f) > 2 else ""
                  for f in sexpr.find_all(sexpr.find(c, "fields") or [], "field")}
        flags = {val(p, "name") for p in sexpr.find_all(c, "property")}
        comps[val(c, "ref")] = dict(
            fields=fields, dnp="dnp" in flags, no_bom="exclude_from_bom" in flags,
            value=val(c, "value"), fp=val(c, "footprint"), sheet=val(sp, "names"),
            path=val(sp, "tstamps") + val(c, "tstamps"))
    nets = {}
    for n in sexpr.find_all(sexpr.find(tree, "nets"), "net"):
        nets[val(n, "name")] = [(val(x, "ref"), val(x, "pin"))
                                for x in sexpr.find_all(n, "node")]
    return comps, nets


def load_fp(fpid):
    lib, name = fpid.split(":")
    d = HERE / f"{lib}.pretty" if lib == "SyncBuck80" else FPLIBS / f"{lib}.pretty"
    fp = pcbnew.FootprintLoad(str(d), name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def box(fp):
    """Courtyard rectangle in board mm."""
    fp.BuildCourtyardCaches()
    layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    shape = fp.GetCourtyard(layer)
    bb = shape.BBox() if shape.OutlineCount() else fp.GetBoundingBox(False)
    x1, y1 = local(bb.GetPosition())
    x2, y2 = local(bb.GetEnd())
    return x1, y1, x2, y2


def clear(b, taken, gap=0.3):
    return all(b[2] + gap <= t[0] or b[0] >= t[2] + gap or
               b[3] + gap <= t[1] or b[1] >= t[3] + gap for t in taken)


def pack(fp, target, region, taken):
    """Nearest free spot to target (0.5 mm grid) with the courtyard inside region and board."""
    fp.SetPosition(V(0, 0))
    b0 = box(fp)
    x1, y1 = max(region[0], 0.6), max(region[1], 0.6)
    x2, y2 = min(region[2], W - 0.6), min(region[3], H - 0.6)
    spots = [(i * 0.5, j * 0.5) for i in range(int(W * 2)) for j in range(int(H * 2))]
    spots.sort(key=lambda s: math.dist(s, target))
    for x, y in spots:
        b = (b0[0] + x, b0[1] + y, b0[2] + x, b0[3] + y)
        if b[0] >= x1 and b[1] >= y1 and b[2] <= x2 and b[3] <= y2 and clear(b, taken):
            fp.SetPosition(V(x, y))
            return b
    return None


def edge(board, pts, layer, width):
    for a, b in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*a))
        s.SetEnd(V(*b))
        s.SetLayer(layer)
        s.SetWidth(pcbnew.FromMM(width))
        board.Add(s)


def text(board, msg, x, y, layer):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(msg)
    t.SetPosition(V(x, y))
    t.SetLayer(layer)
    board.Add(t)


def build(netlist):
    comps, nets = read_netlist(netlist)
    if PCB.exists() and pcbnew.LoadBoard(str(PCB)).GetTracks():
        raise SystemExit("board has tracks: refusing to overwrite")
    pro_before = json.loads(PRO.read_text(encoding="utf-8"))
    PCB.unlink(missing_ok=True)
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)

    netinfo = {}
    for name in nets:
        netinfo[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(netinfo[name])
    pin_net = {node: name for name, nodes in nets.items() for node in nodes}

    fps = {}
    for ref, c in comps.items():
        fp = load_fp(c["fp"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        fp.SetSheetname(c["sheet"])
        for key, value in c["fields"].items():
            if key not in ("Footprint", "Datasheet", "Description"):
                fp.SetField(key, value)
                fp.GetField(key).SetVisible(False)
                fp.GetField(key).SetLayer(pcbnew.F_Fab)
        fp.SetDNP(c["dnp"])
        if c["no_bom"]:
            fp.SetExcludedFromBOM(True)
        board.Add(fp)
        for pad in fp.Pads():
            name = pin_net.get((ref, pad.GetNumber()))
            if name:
                pad.SetNet(netinfo[name])
        fps[ref] = fp

    taken = []
    for i, (x, y) in enumerate(HOLES, 1):
        h = load_fp("MountingHole:MountingHole_3.2mm_M3")
        h.SetReference(f"H{i}")
        h.Reference().SetVisible(False)
        h.SetBoardOnly(True)
        h.SetPosition(V(x, y))
        board.Add(h)
        taken.append(box(h))

    # Morpho sockets on the bottom: pin 2 sits 2.54 mm above pin 1, numbers grow to the right
    for ref, pin1 in (("J3", CN7_PIN1), ("J4", CN10_PIN1)):
        fp = fps[ref]
        fp.SetPosition(V(*pin1))
        fp.Flip(V(*pin1), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        fp.SetOrientationDegrees(-90)
        got = {p.GetNumber(): local(p.GetPosition()) for p in fp.Pads()}
        for n in range(1, 39):
            want = (pin1[0] + 2.54 * ((n - 1) // 2), pin1[1] - 2.54 * ((n - 1) % 2))
            if math.dist(got[str(n)], want) > 0.001:
                raise SystemExit(f"{ref} pin {n} at {got[str(n)]}, want {want}")
        fp.SetLocked(True)
        taken.append(box(fp))

    for ref, (x, y, angle) in ANCHORS.items():
        fps[ref].SetPosition(V(x, y))
        fps[ref].SetOrientationDegrees(angle)
        taken.append(box(fps[ref]))
    for ref in ("J1", "J2"):
        fps[ref].SetLocked(True)

    placed = set(ANCHORS) | {"J3", "J4"}
    rails = {n for n, nodes in nets.items() if len(nodes) > 8}
    rest = sorted((r for r in comps if r not in placed),
                  key=lambda r: (r not in TARGET,
                                 -(box(fps[r])[2] - box(fps[r])[0]) * (box(fps[r])[3] - box(fps[r])[1])))
    unfit = []
    for ref in rest:
        region = (0, 0, W, H) if ref == "R1" else REGION[comps[ref]["sheet"]]
        target = TARGET.get(ref)
        if target is None:
            mine = {pin_net[k] for k in pin_net if k[0] == ref} - rails
            pts = [local(p.GetPosition()) for r in placed - {"J3", "J4"}
                   for p in fps[r].Pads() if p.GetNetname() in mine]
            if not pts:
                pts = [local(p.GetPosition()) for r in placed
                       for p in fps[r].Pads() if p.GetNetname() in mine]
            if not pts:
                pts = [((region[0] + region[2]) / 2, (region[1] + region[3]) / 2)]
            target = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        b = pack(fps[ref], target, region, taken) or pack(fps[ref], target, (0, 0, W, H), taken)
        if b is None:
            unfit.append(ref)
            fps[ref].SetPosition(V(W + 10, 5 * len(unfit)))
        else:
            taken.append(b)
        placed.add(ref)

    edge(board, [(0, 0), (W, 0), (W, H), (0, H)], pcbnew.Edge_Cuts, 0.1)
    edge(board, [nuc(0, 0), nuc(70, 0), nuc(70, 82.5), nuc(0, 82.5)], pcbnew.Dwgs_User, 0.15)
    text(board, "NUCLEO-G474RE outline (UM2505 Fig. 6), USB end left", -2, -3, pcbnew.Dwgs_User)

    pcbnew.SaveBoard(str(PCB), board)
    write_project(pro_before)
    write_rules()
    write_stackup()
    print(f"{len(comps)} footprints, {len(nets)} nets, not fitted: {unfit}")


def write_project(pro):
    """Net classes and constraints into the project file (SaveBoard rewrites it first)."""
    saved = json.loads(PRO.read_text(encoding="utf-8"))
    for key in ("erc", "sheets", "text_variables"):
        if key in pro:
            saved[key] = pro[key]
    ds = saved.setdefault("board", {}).setdefault("design_settings", {})
    ds.setdefault("rules", {}).update({
        "min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.6,
        "min_via_annular_width": 0.15, "min_through_hole_diameter": 0.3,
        "min_copper_edge_clearance": 0.5, "min_hole_to_hole": 0.5, "solder_mask_to_copper_clearance": 0.0,
        "min_text_height": 1.0, "min_text_thickness": 0.15,
    })
    ds.setdefault("defaults", {}).update({"silk_line_width": 0.15, "silk_text_size_h": 1.0,
                                          "silk_text_size_v": 1.0, "silk_text_thickness": 0.15})
    classes = []
    for i, (name, c) in enumerate(NETCLASSES.items()):
        classes.append({
            "name": name, "clearance": c["clearance"], "track_width": c["track"],
            "via_diameter": 0.6, "via_drill": 0.3, "diff_pair_width": 0.2, "diff_pair_gap": 0.2,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "wire_width": 6, "bus_width": 12,
            "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
            "schematic_color": "rgba(0, 0, 0, 0.000)",
            "priority": 2147483647 if name == "Default" else i,
        })
    saved["net_settings"] = {
        "classes": classes, "meta": {"version": 4}, "net_colors": None,
        "netclass_assignments": None,
        "netclass_patterns": [{"netclass": k, "pattern": p} for k, v in PATTERNS.items() for p in v],
    }
    PRO.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")


def write_rules():
    cond = " || ".join(f"A.intersectsCourtyard('{r}')" for r in FINE_PITCH)
    DRU.write_text(
        "(version 1)\n"
        "# Power-class 0.3 mm clearance cannot be met at fine-pitch pads (layout-plan.md 7)\n"
        f'(rule fine_pitch_escape\n  (condition "{cond}")\n'
        "  (constraint clearance (min 0.15mm)))\n", encoding="utf-8")


def write_stackup():
    rows = "".join(
        f'\t\t\t(layer "{n}"\n\t\t\t\t(type "{t}")\n\t\t\t\t(thickness {th})'
        + ('\n\t\t\t\t(material "FR4")\n\t\t\t\t(epsilon_r 4.5)\n\t\t\t\t(loss_tangent 0.02)'
           if t != "copper" else "") + "\n\t\t\t)\n" for n, t, th in STACKUP)
    s = PCB.read_text(encoding="utf-8")
    start = s.find("(stackup")
    if start >= 0:
        depth = 0
        for end in range(start, len(s)):
            depth += {"(": 1, ")": -1}.get(s[end], 0)
            if depth == 0:
                break
        s = s[:start] + s[end + 1:]
    block = f'(setup\n\t\t(stackup\n{rows}\t\t\t(copper_finish "None")\n\t\t)'
    PCB.write_text(s.replace("(setup", block, 1), encoding="utf-8")


if __name__ == "__main__":
    build(sys.argv[1])
