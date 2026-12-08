"""The exported KiCad netlist (hardware/kicad/out/SyncBuck80.net) matches
docs/schematic-design.md: every IC pin-to-net row, the Morpho connector table, the
reference list and the footprint column.

Regenerate the netlist with ``python hardware/kicad/gen/build.py`` after any change.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hardware/kicad/gen"))
from sexpr import find, find_all, loads  # noqa: E402

DOC = ROOT / "docs/schematic-design.md"
NET = ROOT / "hardware/kicad/out/SyncBuck80.net"

# Doc net words that are not net names.  §0: "GND | Single ground plane (power and signal)".
ALIASES = {"AGND": "GND", "AGND/GND": "GND"}
# Exposed pads: the doc's "EP" row -> footprint pad number.
EP_PAD = {"U2": "11", "U11": "9"}
MORPHO = {"CN7": "J3", "CN10": "J4"}


@pytest.fixture(scope="module")
def netlist():
    tree = loads(NET.read_text(encoding="utf-8"))
    pin_net, members = {}, defaultdict(set)
    for net in find_all(find(tree, "nets"), "net"):
        name = find(net, "name")[1].rsplit("/", 1)[-1]          # strip the sheet path of local nets
        for node in find_all(net, "node"):
            ref, pin = find(node, "ref")[1], find(node, "pin")[1]
            pin_net[(ref, pin)] = name
            members[name].add(ref)
    comps = {find(c, "ref")[1]: find(c, "footprint")[1] if find(c, "footprint") else ""
             for c in find_all(find(tree, "components"), "comp")}
    return pin_net, members, comps


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def doc_pin_tables():
    """{ref: [(pins, net_text)]} from every '**Uxx ...** Source:' pin table."""
    out, ref = {}, None
    for line in DOC.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\*\*(U\d+)\b.*\*\*.*Source", line)
        if m:
            ref, out[m.group(1)] = m.group(1), []
            continue
        if ref and line.startswith("|"):
            c = _cells(line)
            if c[0] in ("Pin", "---") or set(c[0]) <= {"-"}:
                continue
            pins = [EP_PAD[ref] if p.strip() == "EP" else p.strip() for p in c[0].split(",")]
            out[ref].append((pins, c[2]))
        elif ref and line.strip() and not line.startswith("|") and out[ref]:
            ref = None
    return out


def doc_connector_rows():
    rows, on = [], False
    for line in DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith("| Connector pin |"):
            on = True
            continue
        if on:
            if not line.startswith("|"):
                break
            c = _cells(line)
            if set(c[0]) <= {"-"}:
                continue
            pins = [(MORPHO[m.group(1)], m.group(2)) for m in re.finditer(r"(CN7|CN10)-(\d+)", c[0])]
            rows.append((pins, c[1]))
    return rows


def expand(cell):
    refs = []
    for part in re.split(r",\s*", re.sub(r"\*", "", cell)):
        m = re.fullmatch(r"([A-Z]+)(\d+)[–-]\1?(\d+)", part.strip())
        if m:
            refs += [f"{m.group(1)}{i}" for i in range(int(m.group(2)), int(m.group(3)) + 1)]
        elif re.fullmatch(r"[A-Z]+\d+", part.strip()):
            refs.append(part.strip())
    return refs


def doc_parts():
    """{ref: footprint cell} from every component table (header '| Ref | Function |')."""
    out, cols = {}, None
    for line in DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith("| Ref |"):
            cols = _cells(line)
            continue
        if cols and line.startswith("|"):
            c = _cells(line)
            if set(c[0]) <= {"-"}:
                continue
            for r in expand(c[0]):
                out[r] = c[cols.index("Footprint")]
        else:
            cols = None
    return out


def check(text, ref_pin, netlist):
    """None if the netlist agrees with one doc net cell, else a message."""
    pin_net, members, _ = netlist
    net = pin_net.get(ref_pin)
    t = re.sub(r"\*", "", text).strip()
    if t.lower().startswith(("not connected", "nc")):
        return None if net is None or net.startswith("unconnected-") else f"{ref_pin} should be open, is {net}"
    if net is None:
        return f"{ref_pin} is not in the netlist"
    via = re.search(r"\b(?:via|through) (R\d+)", t)
    word = re.match(r"[A-Za-z0-9_+/]+", t).group(0)
    word = ALIASES.get(word, word)
    if via:
        return None if via.group(1) in members[net] else f"{ref_pin} on {net}, which lacks {via.group(1)} ({t!r})"
    if word in members:
        return None if net == word else f"{ref_pin} on {net}, doc says {word}"
    if re.fullmatch(r"[A-Z]+\d+", word.split("/")[0]):
        r = word.split("/")[0]
        return None if r in members[net] else f"{ref_pin} on {net}, which lacks {r} ({t!r})"
    return f"{ref_pin}: doc net {t!r} not understood"


def test_ic_pin_tables(netlist):
    tables = doc_pin_tables()
    assert len(tables) == 15                                         # U1-U15
    errors = [e for ref, rows in tables.items() for pins, text in rows for p in pins
              if (e := check(text, (ref, p), netlist))]
    assert not errors, "\n".join(errors)
    for ref, rows in tables.items():                                  # every pin of the part is in the table
        listed = {p for pins, _ in rows for p in pins}
        actual = {p for (r, p) in netlist[0] if r == ref}
        assert actual <= listed, f"{ref}: netlist pins {sorted(actual - listed)} not in the doc table"


def test_morpho_connectors(netlist):
    rows = doc_connector_rows()
    errors = [e for pins, text in rows for rp in pins if (e := check(text, rp, netlist))]
    assert not errors, "\n".join(errors)
    listed = {rp for pins, _ in rows for rp in pins}
    pin_net = netlist[0]
    for j in ("J3", "J4"):                                            # "Pins not listed are left unconnected"
        for n in range(1, 39):
            if (j, str(n)) not in listed:
                assert pin_net.get((j, str(n)), "unconnected-").startswith("unconnected-"), (j, n)


def test_reference_list_and_footprints(netlist):
    parts = doc_parts()
    comps = netlist[2]
    assert set(parts) == set(comps), (sorted(set(parts) - set(comps)), sorted(set(comps) - set(parts)))
    errors = []
    for ref, cell in parts.items():
        fp = comps[ref].split(":")[-1]
        tokens = [t.split(":")[-1] for t in re.split(r"[\s/,();]+", cell) if len(t) >= 4 and re.search(r"[\d_]", t)]
        if not any(t in fp for t in tokens):
            errors.append(f"{ref}: {fp} does not match doc footprint {cell!r}")
    assert not errors, "\n".join(errors)
