"""H2 power routing for SyncBuck-80: pours, stitching vias, power branches, GND fan-out.

Run with KiCad's Python after board.py (board.py refuses a board with tracks):
  <KiCad>/bin/python.exe hardware/kicad/route_power.py

Rerunnable: everything this script adds sits in the PCB group "H2_power", which is deleted
and rebuilt on each run. Gate drive, Kelvin, sense and logic nets (H3/H4) are not touched.
Coordinates are mm from the board's top-left corner, y down (as in board.py and kq).
Routing rules: docs/layout-plan.md sections 4-6 and 8.
"""
from __future__ import annotations

import heapq
import math
from pathlib import Path

import numpy as np
import pcbnew

HERE = Path(__file__).resolve().parent
PCB = HERE / "SyncBuck80.kicad_pcb"
ORIGIN = (50.0, 50.0)
W, H = 100.0, 80.0
GROUP = "H2_power"
G = 0.05                                  # router grid (mm)
NX, NY = int(W / G) + 1, int(H / G) + 1
VIA_D, VIA_DRILL = 0.6, 0.3
CLASS_CLR = {"Default": 0.15, "Power": 0.3, "Gate": 0.2, "Kelvin": 0.2}
FINE_PITCH = ("U1", "U2", "U10")          # 0.15 mm inside these courtyards (SyncBuck80.kicad_dru)
EDGE = 0.5
MARGIN = 0.02                             # router safety margin on every clearance
F, B = 0, 1
LAYER_ID = {F: pcbnew.F_Cu, B: pcbnew.B_Cu}
CU = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}

# ---------------------------------------------------------------- pours (unions of rectangles)
# (net, layer, priority, clearance, [(x1, y1, x2, y2), ...])
POURS = [
    # input chain along the top edge, L1: J1 -> F1 -> Q3 drains | Q3/Q4 tabs | Q4 sources -> R53
    ("/Input protection/VIN_CONN", "F.Cu", 5, 0.3, [(85.3, 4.9, 95.6, 7.2), (88.0, 4.9, 95.6, 10.9)]),
    ("/Input protection/VIN_FUSED", "F.Cu", 5, 0.3, [(76.1, 4.9, 84.6, 11.0), (83.6, 7.5, 86.6, 14.8)]),
    ("/Input protection/VIN_CD", "F.Cu", 5, 0.3, [(63.8, 5.9, 75.3, 11.0)]),
    ("/Input protection/VIN_RP", "F.Cu", 5, 0.3, [(57.5, 6.1, 62.9, 10.3)]),
    # VIN: R53 pad 2 down the left column (x 46.4-54, J4 header pins carved), then across the
    # capacitor row's VIN pads to Q1's tab; kept off R53's sense pad (x >= 54.8)
    ("VIN", "F.Cu", 5, 0.3, [(52.0, 6.7, 54.0, 10.3), (46.4, 9.0, 54.0, 23.6),
                             (45.0, 23.5, 71.0, 30.6)]),
    # hot-loop return: C3-C8 PGND pads to Q2's source pins, L1, below the row
    ("GND", "F.Cu", 5, 0.25, [(46.4, 31.9, 67.4, 34.9)]),
    # SW: Q1 source pins + Q2 tab -> the 5.9 mm band -> L1 pad 1; stops at y 32.4 right of x 73.4
    # (room at U2's top edge for H3's HO/HS crossing)
    ("SW", "F.Cu", 5, 0.3, [(71.6, 27.0, 80.7, 32.4), (68.2, 31.4, 72.9, 35.8),
                            (80.4, 24.3, 83.7, 37.7)]),
    # L1 pad 2 -> R10 power pad 1 (stops 0.4 mm short of R10's sense pads)
    ("/Power stage/L_SH", "F.Cu", 5, 0.3, [(91.0, 24.3, 94.3, 37.7), (87.7, 36.0, 94.3, 42.9)]),
    # VOUT: R10 pad 2 -> C17-C20 -> J2 pin 1, and left to C15/C16; NT3/VOUT_KS exit kept free
    ("VOUT", "F.Cu", 5, 0.3, [(87.6, 47.0, 95.6, 50.0), (88.3, 47.0, 90.4, 60.4),
                              (93.5, 47.0, 95.2, 60.4), (89.0, 58.6, 95.6, 60.4),
                              (93.0, 58.6, 95.6, 61.2), (74.2, 50.6, 90.4, 54.9),
                              (74.2, 50.6, 79.0, 70.0)]),
    # output capacitor GND pads: local L1 copper for their stitching vias
    ("GND", "F.Cu", 4, 0.25, [(96.4, 50.9, 99.2, 57.7), (83.0, 55.2, 87.9, 59.0),
                              (83.0, 67.2, 87.9, 71.0)]),
    # L2: solid GND plane
    ("GND", "In1.Cu", 0, 0.25, [(0, 0, W, H)]),
    # L3: Q1's VIN copper (x >= 47, ISNS_IN runs on L4 at x < 46) over the rest in GND
    ("VIN", "In2.Cu", 2, 0.3, [(47.0, 5.5, 72.0, 31.5)]),
    ("GND", "In2.Cu", 0, 0.25, [(0, 0, W, H)]),
]

# ---------------------------------------------------------------- stitching vias (net, x, y)
def grid(net, xs, ys):
    return [(net, x, y) for x in xs for y in ys]


VIAS = (
    # Q1 thermal / L3 VIN: above Q1 and left of its tab, outside the C3 loop
    grid("VIN", (66.8, 68.1, 69.4), (24.3,))
    + grid("VIN", (62.0, 63.3, 64.6), (24.3, 25.6, 26.9, 28.2))
    + grid("VIN", (65.7,), (25.6, 26.9, 28.2))
    # VIN at the R53 end of the column (7 per layer change, layout-plan 5)
    + grid("VIN", (47.8, 49.1, 50.4, 51.7), (14.2, 15.5))
    # hot-loop PGND to L2, along the row's lower edge (outside the loop)
    + [("GND", x + dx, 34.25) for x in (64.3, 61.05, 57.8, 54.55, 51.3, 48.05) for dx in (-0.65, 0.65)]
    # output capacitors' GND
    + grid("GND", (98.5,), (51.6, 52.9, 55.2, 56.5))
    + [("GND", 92.47, 50.65), ("GND", 92.47, 54.25), ("GND", 92.47, 57.95)]
    + grid("GND", (84.1, 85.45, 86.8), (58.35, 70.35))
)

# ---------------------------------------------------------------- branches (A* router)
# (net, pad, width, layers) routed in order to the net's pours and earlier branches
BRANCHES = [
    ("/Input protection/VIN_FUSED", "D1:1", 1.0, "F"),
    ("/Input protection/VIN_FUSED", "C64:1", 0.4, "FB"),
    ("/Input protection/VIN_FUSED", "U1:2", 0.25, "FB"),
    ("/Input protection/VIN_CD", "R57:1", 0.4, "FB"),
    ("/Input protection/VIN_CD", "C1:2", 0.4, "FB"),
    ("/Input protection/VIN_CD", "C62:1", 0.4, "FB"),
    ("/Input protection/VIN_CD", "U1:3", 0.25, "FB"),
    ("/Input protection/VIN_CD", "U1:10", 0.25, "FB"),
    ("/Input protection/VIN_CD", "U1:12", 0.25, "FB"),
    ("/Input protection/VIN_RP", "U1:9", 0.25, "FB"),
    ("SW", "R9:1", 0.8, "F"),
    ("VIN", "R1:1", 1.0, "F"),
    ("/Input protection/C2_RD", "R1:2", 1.0, "F"),
    ("VIN", "C41:1", 1.0, "F"),
    ("VIN", "C40:1", 1.0, "F"),
    ("VIN", "U10:2", 0.25, "FB"),
    ("VIN", "U10:10", 0.25, "FB"),
    ("VIN", "R60:1", 0.3, "FB"),
]
# C2_RD has no pour: R1:2 is routed to C2 pin 1
BRANCH_TARGET_PADS = {"/Input protection/C2_RD": ["C2:1"]}
# my B.Cu tracks stay out of the L4 analog corridors (ISNS_IN at x < 46, ISNS along y 46-48)
# and the HO/HS crossing under the SW band (H3)
B_KEEPOUT = [(0, 0, 46.5, H), (36.0, 44.5, W, 49.5), (72.5, 22.0, 81.5, 37.0)]
# pads left to H3/H4 (gate drive / sense taps on power nets)
LEFT_FOR_H3H4 = {"U2:5", "C9:2", "R6:2", "R28:1", "R33:1"}


# ================================================================ helpers
def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(ORIGIN[0] + x), pcbnew.FromMM(ORIGIN[1] + y))


def mm(p):
    return pcbnew.ToMM(p.x) - ORIGIN[0], pcbnew.ToMM(p.y) - ORIGIN[1]


def cell(x, y):
    return int(round(y / G)), int(round(x / G))


class Obstacle:
    """Distance window (mm) to one copper item on one router layer, for one net."""

    def __init__(self, layer, net, clr, kind, geo):
        self.layer, self.net, self.clr, self.kind, self.geo = layer, net, clr, kind, geo
        if kind == "rect":
            x1, y1, x2, y2 = geo
        elif kind == "seg":
            (ax, ay), (bx, by), w = geo
            r = w / 2
            x1, y1, x2, y2 = min(ax, bx) - r, min(ay, by) - r, max(ax, bx) + r, max(ay, by) + r
        else:  # circle
            cx, cy, r = geo
            x1, y1, x2, y2 = cx - r, cy - r, cx + r, cy + r
        m = 1.3
        self.i0, self.j0 = max(0, int((y1 - m) / G)), max(0, int((x1 - m) / G))
        self.i1, self.j1 = min(NY, int((y2 + m) / G) + 2), min(NX, int((x2 + m) / G) + 2)
        ys = np.arange(self.i0, self.i1)[:, None] * G
        xs = np.arange(self.j0, self.j1)[None, :] * G
        if kind == "rect":
            dx = np.maximum(np.maximum(x1 - xs, xs - x2), 0)
            dy = np.maximum(np.maximum(y1 - ys, ys - y2), 0)
            d = np.hypot(dx, dy)
        elif kind == "seg":
            vx, vy = bx - ax, by - ay
            L2 = vx * vx + vy * vy or 1e-12
            t = np.clip(((xs - ax) * vx + (ys - ay) * vy) / L2, 0, 1)
            d = np.maximum(np.hypot(xs - (ax + t * vx), ys - (ay + t * vy)) - r, 0)
        else:
            d = np.maximum(np.hypot(xs - cx, ys - cy) - r, 0)
        self.d = d.astype(np.float32)


class Router:
    def __init__(self, board):
        self.b = board
        self.obs = []          # Obstacle
        self.holes = []        # (x, y, r) every drill
        self.fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
        self.fine = []
        for r in FINE_PITCH:
            bb = self.fps[r].GetCourtyard(pcbnew.F_CrtYd).BBox()
            (x1, y1), (x2, y2) = mm(bb.GetOrigin()), mm(bb.GetEnd())
            self.fine.append((x1, y1, x2, y2))
        self.pad_owner = {}
        for fp in board.GetFootprints():
            for p in fp.Pads():
                self.add_pad(fp.GetReference(), p)
        for t in board.GetTracks():     # anything H3/H4 routed (this script's group is gone)
            if t.GetClass() == "PCB_VIA":
                self.add_via(t.GetNetname(), *mm(t.GetPosition()))
            elif t.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
                self.add_seg(F if t.GetLayer() == pcbnew.F_Cu else B, t.GetNetname(),
                             mm(t.GetStart()), mm(t.GetEnd()), pcbnew.ToMM(t.GetWidth()))

    def cls_clr(self, net):
        if not net:
            return CLASS_CLR["Default"]
        n = self.b.FindNet(net)
        return CLASS_CLR.get(n.GetNetClassName() if n else "Default", 0.15)

    def in_fine(self, x, y):
        return any(x1 <= x <= x2 and y1 <= y <= y2 for x1, y1, x2, y2 in self.fine)

    def add_pad(self, ref, p):
        net = p.GetNetname()
        bb = p.GetBoundingBox()
        (x1, y1), (x2, y2) = mm(bb.GetOrigin()), mm(bb.GetEnd())
        fine = ref in FINE_PITCH
        for L in (F, B):
            if p.IsOnLayer(LAYER_ID[L]):
                o = Obstacle(L, net, -1 if fine else self.cls_clr(net), "rect", (x1, y1, x2, y2))
                o.ref = f"{ref}:{p.GetNumber()}"
                self.obs.append(o)
        if p.GetDrillSize().x > 0:
            cx, cy = mm(p.GetPosition())
            self.holes.append((cx, cy, pcbnew.ToMM(p.GetDrillSize().x) / 2))

    def add_rect(self, layer, net, rect, clr):
        self.obs.append(Obstacle(layer, net, clr, "rect", rect))

    def add_seg(self, layer, net, a, b, w):
        self.obs.append(Obstacle(layer, net, self.cls_clr(net), "seg", (a, b, w)))

    def add_via(self, net, x, y):
        for L in (F, B):
            self.obs.append(Obstacle(L, net, self.cls_clr(net), "circle", (x, y, VIA_D / 2)))
        self.holes.append((x, y, VIA_DRILL / 2))

    def free(self, net, layer, fine_ok=True):
        """Per-cell free distance (mm) for copper of `net` on `layer`: distance to foreign copper
        minus the clearance the pair needs."""
        own = self.cls_clr(net)
        e = np.full((NY, NX), 99.0, dtype=np.float32)
        ys = np.arange(NY)[:, None] * G
        xs = np.arange(NX)[None, :] * G
        edge = np.minimum(np.minimum(xs, W - xs), np.minimum(ys, H - ys)) - EDGE
        e = np.minimum(e, edge.astype(np.float32))
        for o in self.obs:
            if o.layer != layer or o.net == net:
                continue
            clr = 0.15 if o.clr < 0 else max(o.clr, own)
            sl = e[o.i0:o.i1, o.j0:o.j1]
            np.minimum(sl, o.d - (clr + MARGIN), out=sl)
        if fine_ok:  # power clearance relaxed to 0.15 inside the fine-pitch courtyards
            for x1, y1, x2, y2 in self.fine:
                i0, i1 = int(y1 / G), int(y2 / G) + 1
                j0, j1 = int(x1 / G), int(x2 / G) + 1
                sub = self.free_fine(net, layer, (i0, i1, j0, j1))
                e[i0:i1, j0:j1] = np.maximum(e[i0:i1, j0:j1], sub)
        return e

    def free_fine(self, net, layer, win):
        i0, i1, j0, j1 = win
        e = np.full((i1 - i0, j1 - j0), 99.0, dtype=np.float32)
        for o in self.obs:
            if o.layer != layer or o.net == net:
                continue
            a0, a1, b0, b1 = max(i0, o.i0), min(i1, o.i1), max(j0, o.j0), min(j1, o.j1)
            if a0 >= a1 or b0 >= b1:
                continue
            sl = e[a0 - i0:a1 - i0, b0 - j0:b1 - j0]
            np.minimum(sl, o.d[a0 - o.i0:a1 - o.i0, b0 - o.j0:b1 - o.j0] - (0.15 + MARGIN), out=sl)
        return e

    def hole_free(self):
        """Per-cell distance to the nearest drill edge minus hole-to-hole 0.5 mm."""
        e = np.full((NY, NX), 99.0, dtype=np.float32)
        for x, y, r in self.holes:
            i0, i1 = max(0, int((y - 2) / G)), min(NY, int((y + 2) / G) + 1)
            j0, j1 = max(0, int((x - 2) / G)), min(NX, int((x + 2) / G) + 1)
            ys = np.arange(i0, i1)[:, None] * G
            xs = np.arange(j0, j1)[None, :] * G
            d = np.hypot(xs - x, ys - y) - r - 0.5 - MARGIN
            np.minimum(e[i0:i1, j0:j1], d.astype(np.float32), out=e[i0:i1, j0:j1])
        return e


def rect_mask(rects, inset=0.0):
    m = np.zeros((NY, NX), dtype=bool)
    for x1, y1, x2, y2 in rects:
        i0, i1 = int(math.ceil((y1 + inset) / G)), int((y2 - inset) / G) + 1
        j0, j1 = int(math.ceil((x1 + inset) / G)), int((x2 - inset) / G) + 1
        if i1 > i0 and j1 > j0:
            m[i0:i1, j0:j1] = True
    return m


def astar(free, starts, target, w, layers, hole_ok, via_cost=40.0, max_exp=3_000_000):
    """8-connected A* over (layer, i, j); a via costs via_cost cells. Returns [(L, i, j), ...]."""
    half = w / 2
    ok = {L: free[L] >= half for L in layers}
    via_ok = None
    if len(layers) == 2:
        via_ok = (free[F] >= VIA_D / 2) & (free[B] >= VIA_D / 2) & hole_ok
    tcells = {L: np.argwhere(target[L] & ok[L]) for L in layers}
    pts = np.concatenate([t for t in tcells.values() if len(t)]) if any(len(t) for t in tcells.values()) else None
    if pts is None:
        return None
    tc = pts.mean(axis=0)

    def h(i, j):  # octile to the target centroid, scaled down to stay near-admissible
        di, dj = abs(i - tc[0]), abs(j - tc[1])
        return 0.8 * (max(di, dj) + 0.414 * min(di, dj))

    D8 = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
          (-1, -1, 1.414), (-1, 1, 1.414), (1, -1, 1.414), (1, 1, 1.414)]
    openq, gbest, prev = [], {}, {}
    for s in starts:
        gbest[s] = 0.0
        heapq.heappush(openq, (h(s[1], s[2]), 0.0, s, None))
    n = 0
    while openq:
        f, g, s, d = heapq.heappop(openq)
        if g > gbest.get(s, 1e18):
            continue
        L, i, j = s
        if target[L][i, j]:
            path = [s]
            while s in prev:
                s = prev[s]
                path.append(s)
            return path[::-1]
        n += 1
        if n > max_exp:
            return None
        for k, (di, dj, c) in enumerate(D8):
            ni, nj = i + di, j + dj
            if not (0 <= ni < NY and 0 <= nj < NX) or not ok[L][ni, nj]:
                continue
            ng = g + c + (0.0 if d is None or d == k else 0.6)
            t = (L, ni, nj)
            if ng < gbest.get(t, 1e18):
                gbest[t], prev[t] = ng, s
                heapq.heappush(openq, (ng + h(ni, nj), ng, t, k))
        if via_ok is not None and via_ok[i, j]:
            t = (1 - L, i, j)
            ng = g + via_cost
            if ok[1 - L][i, j] and ng < gbest.get(t, 1e18):
                gbest[t], prev[t] = ng, s
                heapq.heappush(openq, (ng + h(i, j), ng, t, None))
    return None


def simplify(path):
    """Cell path -> list of (layer, [points]) runs, collinear cells merged."""
    runs, cur = [], None
    for k, (L, i, j) in enumerate(path):
        p = (j * G, i * G)
        if cur is None or cur[0] != L:
            cur = (L, [p])
            runs.append(cur)
            continue
        pts = cur[1]
        if len(pts) >= 2:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            if abs((x1 - x0) * (p[1] - y1) - (y1 - y0) * (p[0] - x1)) < 1e-9:
                pts[-1] = p
                continue
        pts.append(p)
    return runs


# ================================================================ main
class Builder:
    def __init__(self):
        self.b = pcbnew.LoadBoard(str(PCB))
        self.clear_group()
        self.group = pcbnew.PCB_GROUP(self.b)
        self.group.SetName(GROUP)
        self.b.Add(self.group)
        self.r = Router(self.b)
        self.routed = {}           # net -> list of (layer, a, b, w) and vias
        self.unrouted = []

    def clear_group(self):
        for g in list(self.b.Groups()):
            if g.GetName() == GROUP:
                items = list(g.GetItems())
                for it in items:            # detach first: Remove() leaves the board unusable
                    g.RemoveItem(it)
                for it in items:
                    self.b.Delete(it)
                self.b.Delete(g)

    def net(self, name):
        n = self.b.FindNet(name)
        if n is None:
            raise SystemExit(f"net {name} not on the board")
        return n

    def add(self, item):
        self.b.Add(item)
        self.group.AddItem(item)

    def track(self, net, layer, a, b, w):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(V(*a))
        t.SetEnd(V(*b))
        t.SetWidth(pcbnew.FromMM(w))
        t.SetLayer(LAYER_ID[layer])
        t.SetNet(self.net(net))
        self.add(t)
        self.r.add_seg(layer, net, a, b, w)
        self.routed.setdefault(net, []).append(("seg", layer, a, b, w))

    def via(self, net, x, y):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(x, y))
        v.SetWidth(pcbnew.FromMM(VIA_D))
        v.SetDrill(pcbnew.FromMM(VIA_DRILL))
        v.SetNet(self.net(net))
        self.add(v)
        self.r.add_via(net, x, y)
        self.routed.setdefault(net, []).append(("via", x, y))

    # ---- pours
    def pours(self):
        for net, layer, prio, clr, rects in POURS:
            ps = pcbnew.SHAPE_POLY_SET()
            for x1, y1, x2, y2 in rects:
                o = pcbnew.SHAPE_LINE_CHAIN()
                for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
                    o.Append(V(x, y))
                o.SetClosed(True)
                q = pcbnew.SHAPE_POLY_SET()
                q.AddOutline(o)
                ps.BooleanAdd(q)
            for k in range(ps.OutlineCount()):   # one zone per separate outline
                z = pcbnew.ZONE(self.b)
                z.SetLayer(CU[layer])
                z.SetNet(self.net(net))
                out = z.Outline()          # SetOutline() would take ownership of a Python object
                out.RemoveAllContours()
                out.AddOutline(ps.Outline(k))
                z.SetAssignedPriority(prio)
                z.SetLocalClearance(pcbnew.FromMM(clr))
                z.SetMinThickness(pcbnew.FromMM(0.25))
                plane = layer.startswith("In") and net == "GND"
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if plane else pcbnew.ZONE_CONNECTION_FULL)
                z.SetThermalReliefGap(pcbnew.FromMM(0.3))
                z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
                z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
                z.SetZoneName(f"H2 {net.split('/')[-1]} {layer}")
                self.add(z)
            if layer in ("F.Cu", "B.Cu"):
                L = F if layer == "F.Cu" else B
                for rc in rects:
                    self.r.add_rect(L, net, rc, clr)

    def zone_rects(self, net, layer="F.Cu"):
        return [rc for n, ly, _, _, rects in POURS if n == net and ly == layer for rc in rects]

    # ---- stitching vias
    def stitch(self):
        hole = self.r.hole_free()
        frees = {}
        for net, x, y in VIAS:
            if net not in frees:
                frees[net] = (self.r.free(net, F), self.r.free(net, B))
            i, j = cell(x, y)
            fF, fB = frees[net]
            if min(fF[i, j], fB[i, j]) < VIA_D / 2 or hole[i, j] < VIA_DRILL / 2:
                print(f"  skip via {net} ({x}, {y}): free F {fF[i, j]:.2f} B {fB[i, j]:.2f} hole {hole[i, j]:.2f}")
                continue
            self.via(net, x, y)
            hole = np.minimum(hole, self._hole_one(x, y))

    @staticmethod
    def _hole_one(x, y):
        ys = np.arange(NY)[:, None] * G
        xs = np.arange(NX)[None, :] * G
        return (np.hypot(xs - x, ys - y) - VIA_DRILL / 2 - 0.5 - MARGIN).astype(np.float32)

    # ---- targets for a branch
    def target(self, net, layers):
        t = {}
        for L in (F, B):
            m = rect_mask(self.zone_rects(net, "F.Cu" if L == F else "B.Cu"), inset=0.35) \
                if L in layers else np.zeros((NY, NX), bool)
            for it in self.routed.get(net, []):
                if it[0] == "seg" and it[1] == L:
                    _, _, a, b, w = it
                    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / G) + 1)
                    for k in range(n):
                        x = a[0] + (b[0] - a[0]) * k / (n - 1)
                        y = a[1] + (b[1] - a[1]) * k / (n - 1)
                        i, j = cell(x, y)
                        m[i, j] = True
                elif it[0] == "via":
                    i, j = cell(it[1], it[2])
                    m[i, j] = True
            for spec in BRANCH_TARGET_PADS.get(net, []):
                ref, num = spec.split(":")
                for p in self.r.fps[ref].Pads():
                    if p.GetNumber() == num and p.IsOnLayer(LAYER_ID[L]):
                        bb = p.GetBoundingBox()
                        (x1, y1), (x2, y2) = mm(bb.GetOrigin()), mm(bb.GetEnd())
                        cx, cy = mm(p.GetPosition())
                        m |= rect_mask([(cx - 0.1, cy - 0.1, cx + 0.1, cy + 0.1)])
            t[L] = m
        return t

    def keepout(self, free_b):
        for x1, y1, x2, y2 in B_KEEPOUT:
            i0, i1 = max(0, int(y1 / G)), min(NY, int(y2 / G) + 1)
            j0, j1 = max(0, int(x1 / G)), min(NX, int(x2 / G) + 1)
            free_b[i0:i1, j0:j1] = -1

    def pad(self, spec):
        ref, num = spec.split(":")
        for p in self.r.fps[ref].Pads():
            if p.GetNumber() == num:
                return p
        raise SystemExit(f"no pad {spec}")

    def branches(self):
        for net, spec, w, lay in BRANCHES:
            layers = [F] + ([B] if "B" in lay else [])
            p = self.pad(spec)
            x, y = mm(p.GetPosition())
            free = {F: self.r.free(net, F), B: self.r.free(net, B)}
            self.keepout(free[B])
            # the source pad's own cells are always usable (same net)
            bb = p.GetBoundingBox()
            (x1, y1), (x2, y2) = mm(bb.GetOrigin()), mm(bb.GetEnd())
            own = rect_mask([(x1, y1, x2, y2)])
            free[F] = np.where(own, np.maximum(free[F], w / 2), free[F])
            tgt = self.target(net, layers)
            path = astar(free, [(F,) + cell(x, y)], tgt, w, layers, self.r.hole_free() >= VIA_DRILL / 2)
            if path is None:
                print(f"  FAILED {net} {spec} w {w}")
                self.unrouted.append(spec)
                continue
            self.emit(net, path, w)

    def emit(self, net, path, w):
        runs = simplify(path)
        for k, (L, pts) in enumerate(runs):
            for a, b in zip(pts, pts[1:]):
                self.track(net, L, a, b, w)
            if k + 1 < len(runs):
                self.via(net, *pts[-1])

    # ---- GND fan-out: a via beside every L1 GND pad not already on a GND pour
    def fanout(self):
        gnd_rects = self.zone_rects("GND")
        free = {F: self.r.free("GND", F), B: self.r.free("GND", B)}
        hole = self.r.hole_free()
        done = 0
        for ref, fp in sorted(self.r.fps.items()):
            for p in fp.Pads():
                if p.GetNetname() != "GND" or p.GetDrillSize().x > 0 or not p.IsOnLayer(pcbnew.F_Cu):
                    continue
                spec = f"{ref}:{p.GetNumber()}"
                cx, cy = mm(p.GetPosition())
                if any(x1 <= cx <= x2 and y1 <= cy <= y2 for x1, y1, x2, y2 in gnd_rects):
                    continue
                bb = p.GetBoundingBox()
                (x1, y1), (x2, y2) = mm(bb.GetOrigin()), mm(bb.GetEnd())
                if ref.startswith("U") and min(x2 - x1, y2 - y1) >= 1.2:   # exposed pad: via in pad
                    long_x = (x2 - x1) >= (y2 - y1)
                    n = 2 if max(x2 - x1, y2 - y1) >= 2.4 else 1
                    sites = [(cx + (k - (n - 1) / 2) * 1.0 * long_x, cy + (k - (n - 1) / 2) * 1.0 * (not long_x))
                             for k in range(n)]
                    for sx, sy in sites:
                        i, j = cell(sx, sy)
                        if min(free[F][i, j], free[B][i, j]) >= VIA_D / 2 and hole[i, j] >= VIA_DRILL / 2:
                            self.via("GND", sx, sy)
                            hole = np.minimum(hole, self._hole_one(sx, sy))
                    done += 1
                    continue
                w = min(0.3, min(x2 - x1, y2 - y1))
                site = self.via_site(free, hole, (x1, y1, x2, y2), cx, cy, w)
                if site is None:
                    print(f"  no GND via for {spec}")
                    self.unrouted.append(spec)
                    continue
                path, (sx, sy) = site
                for a, b in zip(path, path[1:]):
                    self.track("GND", F, a, b, w)
                self.via("GND", sx, sy)
                hole = np.minimum(hole, self._hole_one(sx, sy))
                done += 1
        print(f"  GND fan-out: {done} pads")

    def via_site(self, free, hole, padbox, cx, cy, w, rmax=2.2):
        """Nearest via site reachable from the pad centre on L1 (Dijkstra, straight or 45 deg)."""
        x1, y1, x2, y2 = padbox
        best = None
        for ang in range(0, 360, 15):
            dx, dy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            # leave the pad, then step outwards
            s = 0.0
            while s <= rmax + 3:
                s += G
                sx, sy = cx + dx * s, cy + dy * s
                # distance from via centre to the pad rectangle
                ddx = max(x1 - sx, 0, sx - x2)
                ddy = max(y1 - sy, 0, sy - y2)
                dpad = math.hypot(ddx, ddy)
                i, j = cell(sx, sy)
                if not (0 <= i < NY and 0 <= j < NX):
                    break
                if dpad > 0 and free[F][i, j] < w / 2:
                    break                       # the track would hit foreign copper
                if dpad >= VIA_D / 2 + 0.05:
                    if dpad > rmax:
                        break
                    if min(free[F][i, j], free[B][i, j]) >= VIA_D / 2 + 0.05 and hole[i, j] >= VIA_DRILL / 2:
                        cost = dpad + 0.2 * (ang % 90 != 0)
                        if best is None or cost < best[0]:
                            # snap the site to the grid
                            gx, gy = j * G, i * G
                            best = (cost, [(cx, cy), (gx, gy)], (gx, gy))
                        break
        return None if best is None else (best[1], best[2])

    def run(self):
        self.pours()
        print("stitching vias")
        self.stitch()
        print("branches")
        self.branches()
        print("fan-out")
        self.fanout()
        filler = pcbnew.ZONE_FILLER(self.b)
        filler.Fill(self.b.Zones())
        for z in self.b.Zones():
            if z.GetZoneName() in ("H2 VIN In2.Cu", "H2 VIN F.Cu", "H2 SW F.Cu"):
                z.CalculateFilledArea()
                print(f"  {z.GetZoneName()}: {z.GetFilledArea() / 1e14:.2f} cm2 filled")
        pcbnew.SaveBoard(str(PCB), self.b)
        print("left for H3/H4:", ", ".join(sorted(LEFT_FOR_H3H4)))
        if self.unrouted:
            print("UNROUTED:", ", ".join(self.unrouted))


if __name__ == "__main__":
    Builder().run()
