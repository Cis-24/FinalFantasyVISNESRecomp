#!/usr/bin/env python3
"""Turns the ROM misses (call_gap) of a run into emit promotions in
tools/ff6/symbols_overrides.toml (generated block) and syncs symbols.toml.

Usage: python tools/ff6/promote_misses.py [--callees [--dispatch-leaves]] work/run/<r> [work/run/<r2> ...]

--callees: also promote the targets of every `unproven_call_at_<site>_to_<target>_m<M>x<X>` reason
of the missed variants (src/gen/program_manifest.json); they keep the variant LLE-only otherwise
(unproven exit width of the callee). Also the closure over every `lle_exact` direct call
(direct_call/direct_tail_call) of blocked variants whose target variant was never analyzed (not
observed, but statically proven).

--dispatch-leaves: also promote the `lle_exact` jump table targets (static_dispatch) of the leaves of
that chain, i.e. callees that can be AOT but have no proven exit width. Only these leaves, not every
dispatch target of blocked variants (that breaks the boot, see docs/STATUS.md).

Target = target of the miss, entry_m/entry_x = observed M/X (the most frequent per target). Unknown
targets get the name Sub_<PC24>. Goto landings (goto_gap) are listed instead of promoted: they need a
function boundary, not an entry. WRAM targets stay in the interpreter. Each call writes the block
anew: the targets of the given runs plus those already in the block, which keep their M/X unless
a given run observed the target. The notes carry no hit count: it would describe one run only, and
the next call could not know it for the targets it carries over (issue #17). Hand-maintained entries
before the block are not touched.

Targets with `emit = false` in the hand-maintained part are never promoted (nor through the callee
closure) and leave the block. Otherwise the block, which symbols_sync.py reads after the hand part,
would override the lock.
"""
import json, os, re, subprocess, sys, tomllib

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OVR = os.path.join(GR, "tools", "ff6", "symbols_overrides.toml")
BEGIN = "# >>> BEGIN promote_misses (generated, do not edit by hand)"
END = "# <<< END promote_misses"
NOTE = "Promoted from a miss (promote_misses.py)"


def main():
    args = sys.argv[1:]
    callees = "--callees" in args
    dispatch_leaves = "--dispatch-leaves" in args
    runs = [a for a in args if a not in ("--callees", "--dispatch-leaves")]
    if not runs:
        sys.exit(__doc__)
    with open(os.path.join(GR, "recomp", "symbols.toml"), "rb") as f:
        names = {(x["bank"] << 16) | int(x["addr"], 16): x["name"]
                 for x in tomllib.load(f)["func"]}
    best, skipped = {}, {}
    for r in runs:
        d = json.load(open(os.path.join(r, "ingest.json")))
        for x in d["discoveries"]:
            t = int(x["target_pc24"], 16)
            if 0x7E0000 <= t < 0x800000:
                continue
            if x["site_kind"] != "call_gap":
                skipped[t] = x["site_kind"]
                continue
            m = re.fullmatch(r"M(\d)X(\d)", x["entry_mx"])
            key = (t, int(m.group(1)), int(m.group(2)))
            best[key] = best.get(key, 0) + x["observed_hits"]
    if callees:
        manifest = json.load(open(os.path.join(GR, "src", "gen", "program_manifest.json")))
        nodes = manifest["nodes"]
        exits = set(manifest["exit_modes"]) | set(manifest["exit_mode_sets"])
        todo, seen = ["%06X:M%dX%d" % k for k in best], set()
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            n = nodes.get(k)
            if not n:
                continue
            nxt = []
            if n["disposition"] != "lle_only":
                # Leaf: can be AOT, exit unproven because jump table targets are LLE or (already
                # promoted, `aot_exact`) still lle_only themselves; then go on from there.
                if not (dispatch_leaves and k not in exits):
                    continue
                for dmd in n.get("demands", []):
                    if dmd["resolution"] in ("lle_exact", "aot_exact") and dmd["kind"] == "static_dispatch":
                        t = dmd["target"]
                        nxt.append((t["pc24"], t["m"], t["x"]))
                n = {}
            for reason in n.get("reasons", []):
                c = re.fullmatch(r"unproven_call_at_[0-9A-F]{6}_to_([0-9A-F]{6})_m(\d)x(\d)", reason)
                if c:
                    nxt.append((int(c.group(1), 16), int(c.group(2)), int(c.group(3))))
            for dmd in n.get("demands", []):
                if dmd["resolution"] == "lle_exact" and dmd["kind"] in ("direct_call", "direct_tail_call"):
                    t = dmd["target"]
                    nxt.append((t["pc24"], t["m"], t["x"]))
            for (t, m, x) in nxt:
                if 0x7E0000 <= t < 0x800000:
                    continue
                kk = "%06X:M%dX%d" % (t, m, x)
                if kk not in nodes:                 # variant never analyzed: offer it as a root
                    best[(t, m, x)] = best.get((t, m, x), 0) + 1
                else:
                    todo.append(kk)
    hand = open(OVR, encoding="utf-8").read()
    hand = hand[:hand.index(BEGIN)] if BEGIN in hand else hand
    locked = {(f["bank"] << 16) | int(f["addr"], 16)
              for f in tomllib.loads(hand).get("func", []) if f.get("emit") is False}
    chosen = {}
    for (t, m, x), h in best.items():
        if t in locked:
            continue
        if t not in chosen or h > chosen[t][2]:
            chosen[t] = (m, x, h)
    # Cumulative: targets already promoted in the present block stay.
    old = open(OVR, encoding="utf-8").read()
    if BEGIN in old:
        block = old[old.index(BEGIN):]
        for f in tomllib.loads(block.replace(BEGIN, "").replace(END, "")).get("func", []):
            t = (f["bank"] << 16) | int(f["addr"], 16)
            if t not in locked:
                chosen.setdefault(t, (f["entry_m"], f["entry_x"], 0))
    lines = [BEGIN]
    for t in sorted(chosen):
        m, x, _ = chosen[t]
        lines += ["[[func]]", f'name = "{names.get(t, "Sub_%06X" % t)}"',
                  f'addr = "{t & 0xFFFF:04x}"', f"bank = 0x{t >> 16:02x}", "emit = true",
                  f"entry_m = {m}", f"entry_x = {x}", f'note = "{NOTE}"', ""]
    lines.append(END)
    text = open(OVR, encoding="utf-8").read()
    if BEGIN in text:
        text = text[:text.index(BEGIN)].rstrip() + "\n"
    open(OVR, "w", encoding="utf-8", newline="\n").write(text.rstrip() + "\n\n" + "\n".join(lines) + "\n")
    print(f"{len(chosen)} targets promoted, {len(skipped)} landings skipped:",
          ", ".join(f"{t:06X}" for t in sorted(skipped)))
    if locked:
        print(f"{len(locked)} targets locked by hand (emit = false):", ", ".join(f"{t:06X}" for t in sorted(locked)))
    subprocess.check_call([sys.executable, os.path.join(GR, "tools", "ff6", "symbols_sync.py")])


if __name__ == "__main__":
    main()
