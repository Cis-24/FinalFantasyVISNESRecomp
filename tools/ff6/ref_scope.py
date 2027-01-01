#!/usr/bin/env python3
"""Reference scope of a route: which dumps regress.sh compares with the snes9x reference, and how.

usage: python tools/ff6/ref_scope.py <route> [--file validation/reference.toml]

A route without an entry in validation/reference.toml prints `mode all`: regress.sh compares every
dump that has a reference dump, with every kind and with its PPU write stream (the scene-keyed
routes, whose differences are masked one by one in validation/masks.toml).

A route with an entry prints `mode scoped` and one line per compared dump:
    tag <tag> <kind,kind,...> <ppuw 0|1>
`kinds` holds for all dumps in `tags`; those that `wram` names are compared with WRAM as well.

The entry must account for every dump of the route (validation/routes/<route>.txt): each one is in
`tags` (compared) or in `skip` (not compared, with the observed difference). A malformed file or
entry exits with 2 and a message, so a typo or a changed route cannot quietly drop a comparison.
"""
import argparse, os, re, sys, tomllib

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCOPE = os.path.join(GR, "validation", "reference.toml")
KINDS = ("wram", "vram", "cgram", "oam", "sram", "fb")
KEYS = {"kinds", "tags", "ppuw", "wram", "reason", "skip"}


def fail(msg):
    print(f"ref_scope: {msg}", file=sys.stderr)
    sys.exit(2)


def route_dumps(route, gr=GR):
    path = os.path.join(gr, "validation", "routes", f"{route}.txt")
    if not os.path.exists(path):
        fail(f"no route file {os.path.relpath(path, gr)}")
    with open(path, encoding="utf-8") as f:
        return [m.group(1) for m in (re.match(r"dump\s+(\S+)", s.strip()) for s in f) if m]


def strings(entry, key, route):
    v = entry.get(key, [])
    if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
        fail(f"{route}: `{key}` must be a list of names")
    if len(set(v)) != len(v):
        fail(f"{route}: `{key}` names a dump twice")
    return v


def scope(route, path=SCOPE, gr=GR):
    """None for a route without an entry, else [(tag, kinds, ppuw)] in the order of `tags`."""
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except FileNotFoundError:
        return None
    except tomllib.TOMLDecodeError as e:
        fail(f"{os.path.relpath(path, gr)}: {e}")
    routes = data.get("routes", {})
    if set(data) - {"routes"} or not isinstance(routes, dict):
        fail(f"{os.path.relpath(path, gr)}: only [routes.<name>] tables are allowed")
    entry = routes.get(route)
    if entry is None:
        return None
    if not isinstance(entry, dict) or set(entry) - KEYS:
        fail(f"{route}: unknown keys {sorted(set(entry) - KEYS) if isinstance(entry, dict) else entry}")
    reason = entry.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        fail(f"{route}: an entry needs a reason")
    kinds = strings(entry, "kinds", route)
    if not kinds or set(kinds) - set(KINDS):
        fail(f"{route}: `kinds` must name one or more of {', '.join(KINDS)}")
    tags = strings(entry, "tags", route)
    ppuw = strings(entry, "ppuw", route)
    if set(ppuw) - set(tags):
        fail(f"{route}: `ppuw` names dumps that are not in `tags`: {sorted(set(ppuw) - set(tags))}")
    wram = strings(entry, "wram", route)
    if set(wram) - set(tags):
        fail(f"{route}: `wram` names dumps that are not in `tags`: {sorted(set(wram) - set(tags))}")
    if wram and "wram" in kinds:
        fail(f"{route}: `wram` has no effect, `kinds` names it for every dump")
    skip = entry.get("skip", {})
    if not isinstance(skip, dict) or not all(isinstance(v, str) and v.strip() for v in skip.values()):
        fail(f"{route}: `skip` maps a dump to the reason it is not compared")
    if set(skip) & set(tags):
        fail(f"{route}: dumps both compared and skipped: {sorted(set(skip) & set(tags))}")
    dumps = route_dumps(route, gr)
    unknown = sorted((set(tags) | set(skip)) - set(dumps))
    if unknown:
        fail(f"{route}: dumps the route does not take: {unknown}")
    open_ = [t for t in dumps if t not in tags and t not in skip]
    if open_:
        fail(f"{route}: dumps neither compared nor skipped: {open_}")
    return [(t, ["wram", *kinds] if t in wram else kinds, t in ppuw) for t in tags]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("route")
    ap.add_argument("--file", default=SCOPE)
    a = ap.parse_args()
    s = scope(a.route, a.file)
    if s is None:
        print("mode all")
        return
    print("mode scoped")
    for tag, kinds, ppuw in s:
        print(f"tag {tag} {','.join(kinds)} {int(ppuw)}")


if __name__ == "__main__":
    main()
