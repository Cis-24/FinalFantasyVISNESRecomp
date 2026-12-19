#!/usr/bin/env python3
"""Copies a fresh disassembly layout over the tracked one when its content changed (authority.sh, last step).

  python tools/ff6/layout_update.py <fresh.json> recomp/disassembly-layout.json

Prints which parts changed. `provenance` (checksums of the exporter and its input) does not count:
alone it would rewrite 2.4 MB after every edit of the exporter.
"""
import json
import os
import shutil
import sys


def changed(fresh, tracked):
    """Names of the top-level parts that differ, provenance left out."""
    return [k for k in sorted(fresh.keys() | tracked.keys())
            if k != "provenance" and fresh.get(k) != tracked.get(k)]


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    fresh, target = argv
    with open(fresh, encoding="utf-8") as f:
        new = json.load(f)
    if os.path.exists(target):
        with open(target, encoding="utf-8") as f:
            parts = changed(new, json.load(f))
        if not parts:
            print("disassembly-layout.json unchanged")
            return 0
        print("disassembly-layout.json rewritten, changed: " + ", ".join(parts))
    else:
        print("disassembly-layout.json written")
    shutil.copyfile(fresh, target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
