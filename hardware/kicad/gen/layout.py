"""Hand layout of a schematic sheet: part positions, real wires, power symbols, labels, notes.

Coordinates are in 50 mil grid units (1 g = 1.27 mm), y down, as KiCad draws them.  A
sheet with a layout is drawn from it instead of the generator's flow layout.  Before
anything is written, ``connectivity()`` rebuilds the nets from the drawing and build.py
compares them with design.py, so a drawing mistake can never change the netlist.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import design as D
from kicadlib import library_symbol, pins, units
from symbols import PROJECT_SYMBOLS, symbol_tree

G = 1.27
DIRS = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}


def lib_sym(lib_id):
    lib, name = lib_id.split(":")
    if lib == D.PROJ:
        ref, descr, pl = PROJECT_SYMBOLS[name]
        return symbol_tree(name, ref, descr, pl, lib_prefix=f"{D.PROJ}:")
    return library_symbol(lib_id)


def rot(x, y, r):
    """Library (y up) offset -> screen (y down) offset for a symbol rotated r degrees CCW."""
    sx, sy = x, -y
    for _ in range((r // 90) % 4):
        sx, sy = sy, -sx
    return sx, sy


def screen(p, r, mirror=""):
    """Pin offset on the sheet (mm, y down): rotate, then mirror (KiCad's order)."""
    sx, sy = rot(p.x, p.y, r)
    if mirror == "x":
        sy = -sy
    elif mirror == "y":
        sx = -sx
    return sx, sy


def unit_pins(sym, unit):
    return [p for p in pins(sym) if p.unit in (0, unit)]


@dataclass
class Place:
    ref: str
    unit: int
    x: int
    y: int
    rot: int = 0
    mirror: str = ""    # "x": flipped top-bottom, "y": flipped left-right
    lab: str = "R"      # Reference/Value: R / L of a vertical part, T (above/below) of a horizontal one,
    dx: float = 0       # IR / IL: two lines at (dx, dy) from the origin, left / right justified
    dy: float = 0


@dataclass
class Layout:
    sheet: object
    paper: str = "A4"
    places: dict = field(default_factory=dict)       # (ref, unit) -> Place
    wires: list = field(default_factory=list)        # polylines [(x, y), ...]
    powers: list = field(default_factory=list)       # (net, x, y)  GND hangs down, rails point up
    flags: list = field(default_factory=list)        # (net, x, y)  PWR_FLAG
    labels: list = field(default_factory=list)       # (net, x, y, angle, kind)  kind: local or a global shape
    notes: list = field(default_factory=list)        # (text, x, y)

    def __post_init__(self):
        self.parts = {p.ref: p for p in self.sheet.parts}

    # ------------------------------------------------------------------ placing
    def part(self, ref, x, y, rot=0, unit=1, lab=None, dx=0, dy=0, mirror=""):
        if ref not in self.parts:
            raise KeyError(f"{ref} is not on sheet {self.sheet.file}")
        if lab is None:
            lab = "R" if rot in (0, 180) else "T"
        self.places[(ref, unit)] = Place(ref, unit, x, y, rot, mirror, lab, dx, dy)
        return self

    def offsets(self, ref, unit=1, r=0, mirror=""):
        sym = lib_sym(self.parts[ref].symbol)
        out = {}
        for p in unit_pins(sym, unit):
            sx, sy = screen(p, r, mirror)
            out[p.number] = (round(sx / G, 4), round(sy / G, 4))
        return out

    def pin(self, ref, num):
        """Absolute grid position of a placed pin."""
        for (r, u), pl in self.places.items():
            if r == ref:
                off = self.offsets(ref, u, pl.rot, pl.mirror)
                if num in off:
                    x, y = pl.x + off[num][0], pl.y + off[num][1]
                    return (int(round(x)), int(round(y)))
        raise KeyError(f"{ref}.{num} not placed")

    def vpart(self, ref, x, ytop, lab="R", flip=False):
        """Two-pin part standing up with pin 1 at (x, ytop) (pin 2 there if flip).  Returns the bottom pin y."""
        r = 180 if flip else 0
        off = self.offsets(ref, 1, r)
        top = min(off.values(), key=lambda v: v[1])
        bot = max(off.values(), key=lambda v: v[1])
        y = ytop - top[1]
        self.part(ref, x, int(y), r, lab=lab)
        return int(y + bot[1])

    def hpart(self, ref, xleft, y, flip=False, lab="T"):
        """Two-pin part lying down, its left pin at (xleft, y).  Returns the right pin x.
        R/C/L (vertical in the library) are turned; diodes are already horizontal (pin 1 = K, left)."""
        native = abs(self.offsets(ref)["1"][1]) < 1e-6
        r = (180 if flip else 0) if native else (270 if flip else 90)
        off = self.offsets(ref, 1, r)
        left = min(off.values(), key=lambda v: v[0])
        right = max(off.values(), key=lambda v: v[0])
        x = xleft - left[0]
        self.part(ref, int(x), y, r, lab=lab)
        return int(x + right[0])

    # ------------------------------------------------------------------ drawing
    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            if a[0] != b[0] and a[1] != b[1]:
                raise ValueError(f"diagonal wire {a} -> {b}")
            if a == b:
                raise ValueError(f"zero-length wire at {a}")
        self.wires.append([tuple(p) for p in pts])

    def power(self, net, x, y):
        self.powers.append((net, x, y))

    def gnd(self, x, y, drop=2):
        if drop:
            self.wire((x, y), (x, y + drop))
        self.power("GND", x, y + drop)

    def rail(self, net, x, y, rise=2):
        if rise:
            self.wire((x, y), (x, y - rise))
        self.power(net, x, y - rise)

    def cap_gnd(self, ref, x, ytop, lab="R", drop=2):
        """Capacitor (or resistor) from (x, ytop) straight down to GND."""
        self.gnd(x, self.vpart(ref, x, ytop, lab=lab), drop)

    def flag(self, net, x, y):
        self.flags.append((net, x, y))

    def label(self, net, x, y, angle=0, kind="local"):
        self.labels.append((net, x, y, angle, kind))

    def note(self, text, x, y):
        self.notes.append((text, x, y))

    # ------------------------------------------------------------------ geometry
    def segments(self):
        for pl in self.wires:
            yield from zip(pl, pl[1:])

    def connectivity(self, pin_points):
        """pin_points: {(ref, pin): (x, y)} in g.  Returns ({(ref, pin): net or None}, junctions, wired points)."""
        parent = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            parent[find(a)] = find(b)

        def on_interior(p, a, b):
            (x, y), (x1, y1), (x2, y2) = p, a, b
            if x1 == x2 == x:
                return min(y1, y2) < y < max(y1, y2)
            if y1 == y2 == y:
                return min(x1, x2) < x < max(x1, x2)
            return False

        segs = list(self.segments())
        ends = defaultdict(int)
        for a, b in segs:
            union(a, b)
            ends[a] += 1
            ends[b] += 1
        wired = set(ends)
        pin_set = set(pin_points.values())
        for p in pin_set:
            find(p)
        for p in pin_set:
            ends[p] += 1
        junctions = set()
        for p in list(ends):
            for a, b in segs:
                if on_interior(p, a, b):
                    if p in pin_set:
                        raise ValueError(f"pin at {p} lands inside wire {a}-{b}: end the wire there")
                    union(p, a)
                    junctions.add(p)
        for p, k in ends.items():
            if k >= 3:
                junctions.add(p)

        def anchor(p, what):
            if p in ends:
                return
            seg = next(((a, b) for a, b in segs if on_interior(p, a, b)), None)
            if seg is None:
                raise ValueError(f"{what} at {p} touches no wire or pin")
            union(p, seg[0])

        names = defaultdict(set)
        for net, x, y in self.powers + self.flags:
            if (x, y) not in ends:
                raise ValueError(f"{net} symbol at {(x, y)} must sit on a wire end or vertex")
        for net, x, y in self.powers:
            anchor((x, y), net)
            names[find((x, y))].add(net)
        for net, x, y, *_ in self.labels:
            anchor((x, y), net)
            names[find((x, y))].add(net)
        flagged = defaultdict(set)
        for net, x, y in self.flags:
            anchor((x, y), f"PWR_FLAG {net}")
            flagged[find((x, y))].add(net)
        for root, ns in names.items():
            if len(ns) > 1:
                raise ValueError(f"nets shorted together: {sorted(ns)}")
        for root, ns in flagged.items():
            if ns != names.get(root, set()):
                raise ValueError(f"PWR_FLAG {sorted(ns)} sits on {sorted(names.get(root, {'?'}))}")
        out = {}
        for key, p in pin_points.items():
            ns = names.get(find(p))
            out[key] = next(iter(ns)) if ns else ("<unnamed>" if p in wired or ends[p] > 1 else None)
        return out, junctions, wired
