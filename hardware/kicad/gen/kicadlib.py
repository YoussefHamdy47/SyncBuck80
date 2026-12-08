"""Read symbols from the installed KiCad libraries (or the project library) and flatten them."""
from __future__ import annotations

import copy
import functools
import os
import re
from dataclasses import dataclass
from pathlib import Path

from sexpr import Sym, find, find_all, loads

KICAD = Path(os.environ.get("KICAD_DIR", Path.home() / "AppData/Local/Programs/KiCad/10.0"))
SYMBOL_DIR = KICAD / "share/kicad/symbols"
FOOTPRINT_DIR = KICAD / "share/kicad/footprints"
KICAD_CLI = KICAD / "bin/kicad-cli.exe"


@dataclass
class Pin:
    number: str
    name: str
    etype: str
    x: float          # library coordinates (y up)
    y: float
    angle: int
    unit: int         # 0 = common to all units
    hidden: bool


@functools.lru_cache(maxsize=None)
def _library(path: str) -> dict:
    tree = loads(Path(path).read_text(encoding="utf-8"))
    return {s[1]: s for s in find_all(tree, "symbol")}


def library_symbol(lib_id: str, extra_libs: dict | None = None) -> list:
    """Flattened symbol tree named ``lib_id`` (as embedded in a schematic's lib_symbols)."""
    lib, name = lib_id.split(":")
    path = (extra_libs or {}).get(lib) or SYMBOL_DIR / f"{lib}.kicad_sym"
    syms = _library(str(path))
    sym = copy.deepcopy(syms[name])
    ext = find(sym, "extends")
    if ext:
        parent = library_symbol(f"{lib}:{ext[1]}", extra_libs)
        sym.remove(ext)
        # child keeps its own properties; graphics/pins come from the parent, renamed
        bodies = []
        for sub in find_all(parent, "symbol"):
            sub = copy.deepcopy(sub)
            sub[1] = re.sub(r"^.*?(_\d+_\d+)$", name + r"\1", sub[1])
            bodies.append(sub)
        props = {p[1] for p in find_all(sym, "property")}
        head = [x for x in parent[2:] if isinstance(x, list) and x[0] not in ("symbol", "property")
                and not find(sym, x[0])]
        extra_props = [p for p in find_all(parent, "property") if p[1] not in props]
        sym = sym[:2] + head + [x for x in sym[2:]] + extra_props + bodies
    sym[1] = lib_id
    return sym


def pins(sym: list) -> list[Pin]:
    out = []
    for sub in find_all(sym, "symbol"):
        m = re.search(r"_(\d+)_(\d+)$", sub[1])
        unit = int(m.group(1)) if m else 0
        if m and int(m.group(2)) == 2:          # De Morgan alternate body: skip
            continue
        for p in find_all(sub, "pin"):
            at = find(p, "at")
            num = find(p, "number")[1]
            nm = find(p, "name")[1]
            hidden = any(x == Sym("hide") for x in p) or bool(find(p, "hide") and find(p, "hide")[1] == "yes")
            out.append(Pin(str(num), str(nm), str(p[1]), float(at[1]), float(at[2]),
                           int(at[3]) if len(at) > 3 else 0, unit, hidden))
    return out


def units(sym: list) -> list[int]:
    us = sorted({p.unit for p in pins(sym)} - {0})
    return us or [1]


def footprint_exists(fp: str) -> bool:
    lib, name = fp.split(":")
    return (FOOTPRINT_DIR / f"{lib}.pretty" / f"{name}.kicad_mod").is_file()


def footprint_pads(fp: str) -> set[str]:
    lib, name = fp.split(":")
    tree = loads((FOOTPRINT_DIR / f"{lib}.pretty" / f"{name}.kicad_mod").read_text(encoding="utf-8"))
    return {str(p[1]) for p in find_all(tree, "pad") if str(p[1])}
