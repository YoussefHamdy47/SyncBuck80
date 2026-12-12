"""kq: short text answers about the board, to keep Claude sessions cheap.

Run with the project venv (it re-runs itself under KiCad's Python where pcbnew is needed):
  .venv\\Scripts\\python hardware/kicad/kq.py <command> ...

Commands (coordinates in mm from the board's top-left corner, y down):
  drc [-n N] [--all]        DRC + schematic parity: counts by type, first N details
                            (silkscreen detail hidden unless --all), unconnected by net
  erc [-n N]                ERC counts by type, first N details
  where REF [REF ...]       position, rotation, side, value; wildcards allowed (C1*)
  dist A B                  centre distance between pads; A/B = REF:PAD or REF:NET
                            (Q2:4, U2:LO); with several matches, the closest pair
  net NAME                  pads, track length per layer, vias of one net
  near X Y [R]              footprints within R mm (default 5) of a point
  render [X1 Y1 X2 Y2] [--px 800] [--back] [--fab] [-o FILE]
                            cropped PNG of a region (default: whole board); values hidden
                            unless --fab
"""
from __future__ import annotations

import collections
import fnmatch
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PCB = HERE / "SyncBuck80.kicad_pcb"
SCH = HERE / "SyncBuck80.kicad_sch"
KICAD = Path(os.environ.get("KICAD_DIR", Path.home() / "AppData/Local/Programs/KiCad/10.0"))
CLI = KICAD / "bin/kicad-cli.exe"
KPY = KICAD / "bin/python.exe"
TMP = Path(tempfile.gettempdir()) / "kq"
PCBNEW_CMDS = {"drc", "where", "dist", "net", "near"}


def cli(*args):
    TMP.mkdir(exist_ok=True)
    r = subprocess.run([str(CLI), *map(str, args)], capture_output=True, text=True)
    if r.returncode not in (0, 5):  # 5: violations found
        sys.exit(f"kicad-cli {args[0]} {args[1]} failed:\n{r.stdout[-800:]}{r.stderr[-800:]}")


# ---------- pcbnew side ----------

def board():
    import pcbnew
    b = pcbnew.LoadBoard(str(PCB))
    bb = b.GetBoardEdgesBoundingBox()
    return pcbnew, b, (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()))


def rel(pcbnew, o, p):
    return pcbnew.ToMM(p.x) - o[0], pcbnew.ToMM(p.y) - o[1]


def cmd_where(refs):
    pcbnew, b, o = board()
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    for pat in refs:
        hits = sorted((r for r in fps if fnmatch.fnmatchcase(r, pat)),
                      key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0)))
        if not hits:
            print(f"{pat}: not found")
        for r in hits:
            f = fps[r]
            x, y = rel(pcbnew, o, f.GetPosition())
            print(f"{r:6} {x:7.2f} {y:7.2f} {f.GetOrientationDegrees():6.1f}deg "
                  f"{'B' if f.IsFlipped() else 'F'} {f.GetValue()}"
                  f"{' locked' if f.IsLocked() else ''}{' DNP' if f.IsDNP() else ''}")


def pads_of(b, spec):
    ref, _, key = spec.partition(":")
    f = b.FindFootprintByReference(ref)
    if f is None:
        sys.exit(f"{ref}: not found")
    pads = [p for p in f.Pads() if p.GetNumber() == key] if key else list(f.Pads())
    if not pads:
        k = key.lower()
        pads = [p for p in f.Pads() if p.GetNetname().lower() == k
                or p.GetNetname().lower().endswith("/" + k)]
    if not pads:
        sys.exit(f"{spec}: no pad number or net '{key}' on {ref} "
                 f"(pads: {sorted({p.GetNumber() + '=' + p.GetNetname() for p in f.Pads()})})")
    return pads


def cmd_dist(a, b_):
    pcbnew, b, o = board()
    best = min(((math.dist(rel(pcbnew, o, p.GetPosition()), rel(pcbnew, o, q.GetPosition())), p, q)
                for p in pads_of(b, a) for q in pads_of(b, b_)), key=lambda t: t[0])
    d, p, q = best
    (x1, y1), (x2, y2) = rel(pcbnew, o, p.GetPosition()), rel(pcbnew, o, q.GetPosition())
    print(f"{p.GetParentFootprint().GetReference()}:{p.GetNumber()} [{p.GetNetname()}] "
          f"({x1:.2f}, {y1:.2f}) -> {q.GetParentFootprint().GetReference()}:{q.GetNumber()} "
          f"[{q.GetNetname()}] ({x2:.2f}, {y2:.2f}): {d:.2f} mm (dx {x2 - x1:+.2f}, dy {y2 - y1:+.2f})")


def find_net(b, name):
    names = [str(n) for n in b.GetNetsByName().keys() if str(n)]
    for test in (lambda n: n == name, lambda n: n.lower().endswith("/" + name.lower()),
                 lambda n: name.lower() in n.lower()):
        hits = [n for n in names if test(n)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            sys.exit(f"'{name}' matches several nets: {', '.join(sorted(hits)[:20])}")
    sys.exit(f"net '{name}' not found")


def cmd_net(name):
    pcbnew, b, o = board()
    net = find_net(b, name)
    pads = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
    print(f"{net}: {len(pads)} pads, class {b.FindNet(net).GetNetClassName()}")
    pts = []
    for p in pads[:40]:
        x, y = rel(pcbnew, o, p.GetPosition())
        pts.append((x, y))
        print(f"  {p.GetParentFootprint().GetReference()}:{p.GetNumber():4} {x:7.2f} {y:7.2f}")
    if len(pads) > 40:
        print(f"  ... {len(pads) - 40} more")
    length, vias = collections.Counter(), 0
    for t in b.GetTracks():
        if t.GetNetname() != net:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            vias += 1
        else:
            length[b.GetLayerName(t.GetLayer())] += pcbnew.ToMM(t.GetLength())
    zones = [b.GetLayerName(z.GetLayer()) for z in b.Zones() if z.GetNetname() == net]
    print("  tracks: " + (", ".join(f"{k} {v:.1f} mm" for k, v in length.items()) or "none")
          + f"; vias {vias}; zones {', '.join(zones) or 'none'}")


def cmd_near(x, y, r):
    pcbnew, b, o = board()
    hits = []
    for f in b.GetFootprints():
        d = math.dist((x, y), rel(pcbnew, o, f.GetPosition()))
        if d <= r:
            hits.append((d, f.GetReference(), f.GetValue()))
    for d, ref, v in sorted(hits):
        print(f"{ref:6} {d:5.2f} mm  {v}")
    if not hits:
        print("none")


def cmd_drc(n, show_all):
    pcbnew, b, o = board()
    out = TMP / "drc.json"
    cli("pcb", "drc", "--format", "json", "--schematic-parity", "--severity-error",
        "--severity-warning", "-o", out, PCB)
    d = json.loads(out.read_text(encoding="utf-8"))
    viol, unc, par = d.get("violations", []), d.get("unconnected_items", []), d.get("schematic_parity", [])
    sev = collections.Counter(v["severity"] for v in viol + par)
    print(f"errors {sev['error']}, warnings {sev['warning']}, unconnected {len(unc)}, parity {len(par)}")
    types = collections.Counter((v["severity"][0], v["type"]) for v in viol + par)
    if types:
        print("  " + ", ".join(f"{t}({s}) {c}" for (s, t), c in types.most_common()))
    shown = 0
    for v in viol + par:
        if shown >= n:
            break
        if not show_all and v["type"].startswith(("silk", "text", "lib_footprint")):
            continue
        shown += 1
        items = " / ".join(f"{i['description'][:55]} @({i['pos']['x'] - o[0]:.1f},{i['pos']['y'] - o[1]:.1f})"
                           for i in v["items"][:2])
        print(f"  {v['severity'][0].upper()} {v['type']}: {items}")
    if unc:
        nets = collections.Counter()
        for v in unc:
            m = re.search(r"\[([^\]]+)\]", v["items"][0]["description"])
            nets[m.group(1) if m else "?"] += 1
        print("  unconnected by net: " + ", ".join(f"{k} {c}" for k, c in nets.most_common(12))
              + (f", +{len(nets) - 12} nets" if len(nets) > 12 else ""))


# ---------- venv side ----------

def cmd_erc(n):
    out = TMP / "erc.json"
    cli("sch", "erc", "--format", "json", "--severity-error", "--severity-warning", "-o", out, SCH)
    d = json.loads(out.read_text(encoding="utf-8"))
    viol = [v for s in d.get("sheets", []) for v in s.get("violations", [])]
    types = collections.Counter((v["severity"][0], v["type"]) for v in viol)
    print(f"ERC {len(viol)}: " + (", ".join(f"{t}({s}) {c}" for (s, t), c in types.most_common()) or "clean"))
    for v in viol[:n]:
        print(f"  {v['type']}: {v['description'][:70]} | "
              + " / ".join(i["description"][:50] for i in v["items"][:2]))


def cmd_render(args):
    import pymupdf
    px, side, fab, out, box = 800, "F", False, TMP / "render.png", []
    it = iter(args)
    for a in it:
        if a == "--px":
            px = int(next(it))
        elif a == "--back":
            side = "B"
        elif a == "--fab":
            fab = True
        elif a == "-o":
            out = Path(next(it))
        else:
            box.append(float(a))
    layers = [f"{side}.Cu", f"{side}.SilkS", "Edge.Cuts"] + ([f"{side}.Fab"] if fab else [])
    svg = TMP / "render.svg"
    cli("pcb", "export", "svg", "--mode-single", "--fit-page-to-board", "--exclude-drawing-sheet",
        "-l", ",".join(layers), *(["--mirror"] if side == "B" else []), "-o", svg, PCB)
    head = svg.read_text(encoding="utf-8")[:2000]
    w_mm = float(re.search(r'width="([\d.]+)mm"', head).group(1))
    h_mm = float(re.search(r'height="([\d.]+)mm"', head).group(1))
    x1, y1, x2, y2 = box if len(box) == 4 else (0, 0, w_mm, h_mm)
    if side == "B":  # mirrored about the vertical axis
        x1, x2 = w_mm - x2, w_mm - x1
    page = pymupdf.open(svg)[0]
    k = page.rect.width / w_mm
    clip = pymupdf.Rect(x1 * k, y1 * k, x2 * k, y2 * k)
    z = px / clip.width
    page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip, alpha=False).save(out)
    print(f"{out}  ({x2 - x1:.0f} x {y2 - y1:.0f} mm, {px} px wide{', mirrored' if side == 'B' else ''})")


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    cmd, args = argv[0], argv[1:]
    if cmd in PCBNEW_CMDS:
        try:
            import pcbnew  # noqa: F401
        except ImportError:
            sys.exit(subprocess.run([str(KPY), __file__, *argv]).returncode)
    TMP.mkdir(exist_ok=True)
    flag_n = int(args[args.index("-n") + 1]) if "-n" in args else 10
    if cmd == "drc":
        cmd_drc(flag_n, "--all" in args)
    elif cmd == "erc":
        cmd_erc(flag_n)
    elif cmd == "where":
        cmd_where(args)
    elif cmd == "dist":
        cmd_dist(*args[:2])
    elif cmd == "net":
        cmd_net(args[0])
    elif cmd == "near":
        cmd_near(float(args[0]), float(args[1]), float(args[2]) if len(args) > 2 else 5.0)
    elif cmd == "render":
        cmd_render(args)
    else:
        sys.exit(f"unknown command {cmd}\n{__doc__}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1:])
