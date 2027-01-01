#!/usr/bin/env python3
"""validation/masks.toml: the differences from the snes9x reference that a comparison tolerates.

Four tables. Every entry needs `routes` (route ids such as "r05", the part of a route name before
its first underscore), `tags` (dump tags) and `reason`:
  [[mask]]      compare_dumps.py: file (wram, vram, cgram, oam, sram or fb) and start, end (inclusive byte
                offsets; fb: pixel index y*256+x) or, fb only, rect = [x0, y0, x1, y1] (inclusive)
  [[fb_green]]  compare_dumps.py: the green remainder of snes9x's colour math
  [[fb_step]]   compare_dumps.py: channel (r, g or b), lines = [first, last]
  [[ppuw]]      compare_ppuw.py: reg (list of registers), first and last (lines)
An entry applies to a dump when the route is in its `routes` and the dump's tag in its `tags`: a tag
alone is shared by many routes, and a mask written for one scene must not hide a difference in
another route (issue #10). The masks play no part in the self-regression (regress_check.py).

load() checks every entry and stops with exit code 2 and a message on a malformed file (issue #20):
an unknown key such as `tag` for `tags` would otherwise widen an entry without a word.
"""
import os, re, sys, tomllib

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MASKS = os.path.join(GR, "validation", "masks.toml")
FILES = ("wram", "vram", "cgram", "oam", "sram", "fb")
FB_W = 256   # frame buffer width of the dumps (FF6 has no hires)
COMMON = {"routes", "tags", "reason"}
KEYS = {"mask": COMMON | {"file", "start", "end", "rect"},
        "fb_green": COMMON,
        "fb_step": COMMON | {"channel", "lines"},
        "ppuw": COMMON | {"reg", "first", "last"}}


class ConfigError(Exception):
    pass


def fail(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def route_id(route):
    """r05 for r05_first_battle, and r05 for r05."""
    return route.split("_")[0]


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _strings(v):
    return isinstance(v, list) and v and all(isinstance(s, str) and s for s in v)


def _check(table, e):
    """Problems of one entry, as a list of texts."""
    out = []
    unknown = sorted(set(e) - KEYS[table])
    if unknown:
        out.append(f"unknown key(s) {', '.join(unknown)}")
    if not isinstance(e.get("reason"), str) or not e["reason"].strip():
        out.append("needs a reason")
    if not _strings(e.get("tags")):
        out.append("needs tags, a list of dump tags")
    if not _strings(e.get("routes")) or not all(re.fullmatch(r"r\d+", r) for r in e["routes"]):
        out.append('needs routes, a list of route ids such as "r05"')
    if table == "mask":
        if e.get("file") not in FILES:
            out.append(f"file must be one of {', '.join(FILES)}")
        if "rect" in e:
            r = e["rect"]
            if "start" in e or "end" in e:
                out.append("takes start and end or rect, not both")
            elif e.get("file") != "fb":
                out.append("rect is for fb only")
            elif not (isinstance(r, list) and len(r) == 4 and all(map(_int, r))
                      and 0 <= r[0] <= r[2] < FB_W and 0 <= r[1] <= r[3]):
                out.append(f"rect must be [x0, y0, x1, y1] with x0 <= x1 < {FB_W} and y0 <= y1")
        elif not (_int(e.get("start")) and _int(e.get("end")) and 0 <= e["start"] <= e["end"]):
            out.append("needs start <= end (inclusive offsets) or, for fb, rect")
    elif table == "fb_step":
        if e.get("channel") not in ("r", "g", "b"):
            out.append("channel must be r, g or b")
        ln = e.get("lines")
        if not (isinstance(ln, list) and len(ln) == 2 and all(map(_int, ln)) and 0 <= ln[0] <= ln[1]):
            out.append("lines must be [first, last] with first <= last")
    elif table == "ppuw":
        if not (isinstance(e.get("reg"), list) and e["reg"] and all(map(_int, e["reg"]))):
            out.append("reg must be a list of registers")
        if not (_int(e.get("first")) and _int(e.get("last")) and e["first"] <= e["last"]):
            out.append("needs first <= last (lines)")
    return out


def parse(text, path="masks.toml"):
    """The tables of a masks file; raises ConfigError on a malformed file."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise ConfigError(f"{path}: not valid TOML: {err}")
    unknown = sorted(set(data) - set(KEYS))
    if unknown:
        raise ConfigError(f"{path}: unknown table(s) {', '.join(unknown)}; known: {', '.join(KEYS)}")
    out = {}
    for table in KEYS:
        entries = data.get(table, [])
        if not isinstance(entries, list):
            raise ConfigError(f"{path}: {table} must be an array of tables, [[{table}]]")
        for n, e in enumerate(entries, 1):
            problems = _check(table, e)
            if problems:
                what = str(e.get("reason", "")).split("\n")[0][:50]
                raise ConfigError(f"{path}: [[{table}]] entry {n} ({what!r}): {'; '.join(problems)}")
        out[table] = entries
    return out


def load(path=MASKS):
    """The tables of the masks file; empty tables when there is none. Stops on a malformed file."""
    if not os.path.exists(path):
        return {t: [] for t in KEYS}
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        return parse(text, os.path.relpath(path, GR) if path.startswith(GR) else path)
    except ConfigError as err:
        fail(f"masks: {err}")


def select(entries, route, tag):
    """The entries that apply to a dump of this route with this tag."""
    rid = route_id(route)
    return [e for e in entries if rid in e["routes"] and tag in e["tags"]]
