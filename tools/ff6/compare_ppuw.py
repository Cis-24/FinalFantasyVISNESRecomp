#!/usr/bin/env python3
"""Compares the PPU write stream of a dump with the reference (PLAN phase 6, field IRQ/HDMA).

Usage: python tools/ff6/compare_ppuw.py <ref_dir> <run_dir> <tag> [--show N]
Exit 0: equal except for the INFO points explained below. Exit 1: a real difference.

Reference: <tag>.ppuw.tsv of the patched snes9x (frame vcounter hcounter addr value source).
Recomp:    <tag>.ppuw.tsv from state_dump.c (frame line addr value source).

Only display registers are checked, i.e. $2100-$2133 without the data ports (their contents are in
the VRAM/CGRAM/OAM dumps), plus HDMAEN. Both files cover exactly one field: the VBlank writes first,
then the visible lines.

What is compared is the line a write affects first:
  HDMA in the reference at V     -> line V+1 (H-blank after line V)
  HDMA in the recomp at line L   -> line L, the step before the loop (L=0) -> line 1
  CPU in the reference at V<225  -> line V+1 (the journal replay works by lines)
  CPU in the reference at V>=225 -> before the field (line 0)
  CPU in the recomp: order from `cpu` (line -1), line from `replay`

INFO instead of a difference:
  An HDMA step in the recomp behind the IRQ's HDMAEN write. The journal is exact to the line: the IRQ
  writes at V=215 before the H-blank, in the recomp that takes effect only for line 216. Harmless as
  long as the line lies in force blank; that is checked, otherwise it is a difference.

  A CPU write up to 3 lines apart from the reference. Generated code charges all cycles of a straight
  block at its start, so a write in the middle of the block sees the block's end time (FF6 DoTfr in
  TfrBGAnimGfx: 484 cycles, $2100 = $80 two lines later). An NMI that runs past V=0 thereby lands on
  the other side of the field border. Whether that becomes visible is decided by the framebuffer
  comparison in compare_dumps.py.

  $211B/$211C/... on any line while Mode 7 is off. The menu uses them as a multiplier ($2134); without
  Mode 7 they have no effect on the picture, and the line only says how fast the CPU got there.
  Order and values stay checked.

  Equal HDMAEN writes directly in a row count once. HDMAEN is a plain register (no double write like
  the scroll and Mode 7 registers), a second equal write changes nothing. FF6 writes it as a side
  effect: `stz hMDMAEN` or `sta hMDMAEN` with 16-bit A hits $420B and $420C, once per DMA block. How
  many blocks an NMI runs depends on the animation phase (field: TfrObjGfxSub picks the object group by
  $47 & 3, field/obj.asm:2749; battle: character graphics, btlgfx/interrupt.asm:885). The contents are
  in the VRAM dump.

Single HDMA values can be tolerated with [[ppuw]] in validation/masks.toml (reg, first, last, tags,
reason): the recomp reads HDMA data at the end of the field, not at beam time. When the CPU changes
them in the middle of the field, it sees the newer value. Structure and order stay checked.

--route (r01 or r01_boot_title) is required: an entry applies only to the routes and tags it names
(tools/ff6/mask_config.py, issue #10). Exit 2 on a malformed masks file.
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mask_config  # noqa: E402

PORTS = {0x2104, 0x2115, 0x2116, 0x2117, 0x2118, 0x2119, 0x2121, 0x2122}
MODE7_REGS = range(0x211B, 0x2121)
SPLIT_SLACK = 3


def load_ppuw_masks(route, tag, path=mask_config.MASKS):
    """The [[ppuw]] entries for a dump of this route with this tag."""
    return mask_config.select(mask_config.load(path)["ppuw"], route, tag)


def display_reg(a):
    return a == 0x420C or (0x2100 <= a <= 0x2133 and a not in PORTS)


def rows(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            yield line.rstrip("\n").split("\t")


def load_ref(path):
    hdma, cpu = [], []
    for fr, v, h, a, val, src in rows(path):
        a = int(a, 16)
        if not display_reg(a):
            continue
        e = (int(v), int(h), a, int(val, 16))
        (hdma if src == "hdma" else cpu).append(e)
    return hdma, cpu


def load_run(path):
    hdma, cpu, replay = [], [], []
    for fr, line, a, val, src in rows(path):
        a = int(a, 16)
        if not display_reg(a):
            continue
        e = (int(line), a, int(val, 16))
        {"hdma": hdma, "cpu": cpu, "replay": replay}.get(src, cpu).append(e)
    return hdma, cpu, replay


def collapse_hdmaen(ws):
    """Shorten equal HDMAEN writes directly in a row to one. ws: (address, value)."""
    out = []
    for w in ws:
        if w[0] == 0x420C and out and out[-1] == w:
            continue
        out.append(w)
    return out, len(ws) - len(out)


def force_blank_from(entries):
    """First line from which INIDISP sets force blank and holds it to the end of the field. entries: (line, value)."""
    start = None
    for line, val in entries:
        if val & 0x80:
            if start is None:
                start = line
        else:
            start = None
    return start


def uses_mode7(ref_dir, tag):
    """BG mode of the reference at the dump. Without regs.json Mode 7 counts as on (no extra tolerance)."""
    path = os.path.join(ref_dir, tag + ".regs.json")
    if not os.path.exists(path):
        return True
    with open(path, encoding="utf-8", errors="replace") as f:
        return json.load(f)["ppu"]["bgmode"] == 7


def fmt(e):
    return f"line {e[0]:3} ${e[1]:04X} = {e[2]:02X}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref_dir"); ap.add_argument("run_dir"); ap.add_argument("tag")
    ap.add_argument("--route", required=True, help="route id or name: which [[ppuw]] entries apply")
    ap.add_argument("--masks", default=mask_config.MASKS)
    ap.add_argument("--show", type=int, default=6)
    a = ap.parse_args()
    masks = load_ppuw_masks(a.route, a.tag, a.masks)
    pr = os.path.join(a.ref_dir, a.tag + ".ppuw.tsv")
    pu = os.path.join(a.run_dir, a.tag + ".ppuw.tsv")
    # A stream the reference has and the run lacks is a failure: the comparison must not stop
    # silently when the runtime stops writing it. Without a reference stream there is nothing to check.
    if not os.path.exists(pr):
        print(f"{a.tag}: skipped (not in the reference)")
        return 0
    if not os.path.exists(pu):
        print(f"{a.tag}: missing in the run, the reference has {os.path.basename(pr)}")
        return 1
    r_hdma, r_cpu = load_ref(pr)
    u_hdma, u_cpu, u_replay = load_run(pu)
    bad = 0

    # 1. CPU writes: same order, same values
    rc, r_dup = collapse_hdmaen([(x[2], x[3]) for x in r_cpu])
    uc, u_dup = collapse_hdmaen([(x[1], x[2]) for x in u_cpu])
    if r_dup != u_dup:
        print(f"cpu:   INFO: equal HDMAEN writes in a row counted once (ref {r_dup}, run {u_dup})")
    if rc == uc:
        print(f"cpu:   {len(rc)} writes equal")
    else:
        bad += 1
        i = next((k for k, (p, q) in enumerate(zip(rc, uc)) if p != q), min(len(rc), len(uc)))
        print(f"cpu:   DIFFERENCE, {len(rc)} against {len(uc)} writes, first at index {i}")
        for k in range(i, min(i + a.show, max(len(rc), len(uc)))):
            p = f"${rc[k][0]:04X}={rc[k][1]:02X}" if k < len(rc) else "-"
            q = f"${uc[k][0]:04X}={uc[k][1]:02X}" if k < len(uc) else "-"
            print(f"   [{k}] ref {p}  run {q}")

    # 2. Split lines: all CPU writes except HDMAEN (it does not go through the replay), VBlank = line 0
    rs = [(x[0] + 1 if x[0] < 225 else 0, x[2], x[3]) for x in r_cpu if x[2] != 0x420C]
    us = u_replay
    moved = [(p, q) for p, q in zip(rs, us) if p != q]
    mode7 = uses_mode7(a.ref_dir, a.tag)
    if rs == us:
        print(f"split: {len(rs)} writes on equal lines")
    elif len(rs) == len(us) and all(p[1:] == q[1:] and (abs(q[0] - p[0]) <= SPLIT_SLACK
                                                       or (p[1] in MODE7_REGS and not mode7)) for p, q in moved):
        print(f"split: {len(rs)} writes, INFO: {len(moved)} on another line, "
              + ", ".join(f"${p[1]:04X} line {q[0]} instead of {p[0]}" for p, q in moved[:a.show]))
    else:
        bad += 1
        print(f"split: DIFFERENCE, {len(rs)} against {len(us)} writes, ref {[fmt(x) for x in rs[:a.show]]}, "
              f"run {[fmt(x) for x in us[:a.show]]}")

    # 3. HDMA: per line the same writes in the same order
    rh = [(x[0] + 1, x[2], x[3]) for x in r_hdma]
    uh = [(x[0] if x[0] > 0 else 1, x[1], x[2]) for x in u_hdma]
    n = min(len(rh), len(uh))

    def tolerated(p, q):
        return p[:2] == q[:2] and any(p[1] in m["reg"] and m["first"] <= p[0] <= m["last"] for m in masks)

    known = sum(1 for k in range(n) if rh[k] != uh[k] and tolerated(rh[k], uh[k]))
    if known:
        print(f"hdma:  INFO: {known} values tolerated (validation/masks.toml, [[ppuw]])")
    i = next((k for k in range(n) if rh[k] != uh[k] and not tolerated(rh[k], uh[k])), n)
    if i < n:
        bad += 1
        print(f"hdma:  DIFFERENCE at index {i} of {len(rh)}/{len(uh)}")
        for k in range(i, min(i + a.show, n)):
            print(f"   [{k}] ref {fmt(rh[k])}   run {fmt(uh[k])}")
    elif len(rh) == len(uh):
        print(f"hdma:  {len(rh)} writes equal")
    elif len(uh) > len(rh):
        # Only the step behind the IRQ's HDMAEN may be left over, and only in force blank.
        extra = uh[len(rh):]
        lines = sorted({x[0] for x in extra})
        ini = [(0, x[3]) for x in r_cpu if x[2] == 0x2100 and x[0] >= 225]
        ini += [(x[0] + 1, x[3]) for x in r_cpu if x[2] == 0x2100 and x[0] < 225]
        fb = force_blank_from(ini)
        if fb is not None and lines[0] >= fb and len(lines) == 1:
            print(f"hdma:  {len(rh)} writes equal, INFO: {len(extra)} writes of the step behind the "
                  f"IRQ on line {lines[0]}, force blank from line {fb}")
        else:
            bad += 1
            print(f"hdma:  DIFFERENCE, {len(extra)} extra writes on lines {lines}, force blank from {fb}")
    else:
        bad += 1
        print(f"hdma:  DIFFERENCE, {len(rh) - len(uh)} writes missing in the recomp, first: {fmt(rh[len(uh)])}")

    print(f"{a.tag}: {'equal' if not bad else 'DIFFERENCE'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
