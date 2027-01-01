#!/usr/bin/env python3
"""Compare the dumps of a route that were taken again after loading a save state (part of regress.sh).

Usage: python tools/ff6/compare_replay.py <run_dir>

A route that saves and loads states has no reference, because snes9x ignores `loadstate`. It is
its own reference instead: it dumps <tag>, loads a state from before that point, gives the same
commands again and dumps <tag>__2 (then <tag>__3 and so on). A state holds the whole machine when
the repeated dump equals the first one byte for byte. Compared are WRAM, VRAM, CGRAM, OAM, SRAM,
the picture, the registers, the DMA channels and the info file, which has the frame number, the
master clock and the beam position.

Not compared: <tag>.ppuw.tsv and <tag>.apu.tsv. They are cut from history rings of the host, which
go on across a load: the writes of one frame can be there twice, and port events from before the
load are still in the ring.

Output: one line per finding, then a summary. Exit 0 when every repeated dump is equal, 1 on a
finding or when there is no repeated dump, 2 when the directory cannot be read.
"""
import os
import re
import sys

KINDS = ("wram.bin", "vram.bin", "cgram.bin", "oam.bin", "sram.bin", "fb.bgrx", "regs.json",
         "dma.tsv", "info.json")
AGAIN = re.compile(r"(.+)__[0-9]+")


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def compare_pair(run_dir, first, again):
    """The differences between two dumps of one run, as text."""
    out = []
    for kind in KINDS:
        a = _read(os.path.join(run_dir, "%s.%s" % (first, kind)))
        b = _read(os.path.join(run_dir, "%s.%s" % (again, kind)))
        if a is None or b is None:
            out.append("%s: %s.%s is missing" % (again, first if a is None else again, kind))
        elif len(a) != len(b):
            out.append("%s: %s has %d bytes, %s has %d" % (again, kind, len(b), first, len(a)))
        elif a != b:
            diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
            out.append("%s: %s differs from %s in %d bytes, first at $%X"
                       % (again, kind, first, len(diff), diff[0]))
    return out


def pairs(run_dir):
    """(first tag, repeated tag) for every dump <tag>__N of the run."""
    tags = sorted(f[:-len(".wram.bin")] for f in os.listdir(run_dir) if f.endswith(".wram.bin"))
    return [(m.group(1), t) for t in tags for m in [AGAIN.fullmatch(t)] if m]


def main(argv):
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    try:
        found = pairs(argv[0])
    except OSError as e:
        print("compare_replay: cannot read %s: %s" % (argv[0], e))
        return 2
    if not found:
        print("compare_replay: no repeated dump (<tag>__2) in %s" % argv[0])
        return 1
    bad = 0
    for first, again in found:
        lines = compare_pair(argv[0], first, again)
        bad += bool(lines)
        for line in lines:
            print(line)
    print("replay: %d of %d repeated dumps equal" % (len(found) - bad, len(found)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
