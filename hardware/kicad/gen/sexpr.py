"""Minimal KiCad S-expression reader/writer (no external dependency).

Lists are Python lists; atoms are ``Sym`` (bare symbols such as ``yes``), ``str``
(quoted strings), ``int`` or ``float``.  ``dumps`` writes KiCad's tab-indented style.
"""
from __future__ import annotations

import re


class Sym(str):
    """A bare (unquoted) atom."""


_TOKEN = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)


def loads(text: str):
    stack, cur = [], None
    pos, n = 0, len(text)
    while pos < n:
        m = _TOKEN.match(text, pos)
        if not m:
            if text[pos:].strip():
                raise ValueError(f"bad s-expression at {pos}: {text[pos:pos + 40]!r}")
            break
        pos = m.end()
        if m.group(1):
            new = []
            if cur is not None:
                cur.append(new)
            stack.append(cur)
            cur = new
        elif m.group(2):
            done, cur = cur, stack.pop()
            if cur is None:
                return done
        elif m.group(3) is not None:
            cur.append(m.group(3).replace('\\"', '"').replace("\\\\", "\\"))
        else:
            a = m.group(4)
            try:
                cur.append(int(a) if re.fullmatch(r"-?\d+", a) else float(a) if re.fullmatch(r"-?\d*\.\d+(e-?\d+)?|-?\d+e-?\d+", a) else Sym(a))
            except ValueError:
                cur.append(Sym(a))
    raise ValueError("unbalanced s-expression")


def _atom(a) -> str:
    if isinstance(a, Sym):
        return str(a)
    if isinstance(a, bool):
        return "yes" if a else "no"
    if isinstance(a, int):
        return str(a)
    if isinstance(a, float):
        s = f"{a:.4f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    return '"' + str(a).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def dumps(node, indent: int = 0) -> str:
    if not isinstance(node, list):
        return _atom(node)
    if not any(isinstance(x, list) for x in node):
        return "(" + " ".join(_atom(x) for x in node) + ")"
    pad = "\t" * (indent + 1)
    head, rest = [], []
    for i, x in enumerate(node):
        if isinstance(x, list):
            rest = node[i:]
            break
        head.append(_atom(x))
    out = "(" + " ".join(head)
    for x in rest:
        out += "\n" + pad + dumps(x, indent + 1)
    return out + "\n" + "\t" * indent + ")"


def find(node, key):
    """First child list whose head is ``key``."""
    for x in node:
        if isinstance(x, list) and x and x[0] == key:
            return x
    return None


def find_all(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]
