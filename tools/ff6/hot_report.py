#!/usr/bin/env python3
"""Hot functions: where the interpreter really runs in the routes (PLAN phase 6, COVERAGE_FEEDBACK.md).

Usage: python tools/ff6/hot_report.py <run directory>... [--top N] [--json FILE]

Reads the `costs` of the coverage capture of each run (exclusive instructions and guest cycles per PC, M/X)
and assigns them to functions through recomp/symbols.toml. WRAM code (7E/7F) is counted apart, it stays in
the interpreter by construction. For each ROM function the report names the state in the program manifest
(`src/gen/program_manifest.json`): the entry variant seen and, if it is not AOT, the reason.
The report changes nothing; it is the work list for `emit = true`.
"""
import argparse, bisect, glob, json, os, sys, tomllib

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SYMBOLS = os.path.join(GR, "recomp", "symbols.toml")
MANIFEST = os.path.join(GR, "src", "gen", "program_manifest.json")
MAX_SPAN = 0x2000


def load_symbols():
    with open(SYMBOLS, "rb") as f:
        funcs = tomllib.load(f).get("func", [])
    syms = {}
    for x in funcs:
        syms[(int(x["bank"]) << 16) | int(x["addr"], 16)] = (x["name"], x.get("emit", True))
    keys = sorted(syms)
    return syms, keys


def load_captures(run_dir):
    # A capture name ends in _s<number>; without the digit dump tags match too (back_south.info.json)
    found = sorted(glob.glob(os.path.join(run_dir, "*_s[0-9]*.json")))
    if not found:
        sys.exit(f"hot_report: no capture in {run_dir}")
    # Lines are cumulative per capture; the last session of a run counts.
    with open(found[-1]) as f:
        return json.load(f), os.path.basename(found[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--json")
    a = ap.parse_args()
    syms, keys = load_symbols()

    def owner(pc):
        i = bisect.bisect_right(keys, pc) - 1
        return keys[i] if i >= 0 and keys[i] >> 16 == pc >> 16 else None

    per_func = {}
    totals = {"rom": [0, 0], "ram": [0, 0]}
    per_run = {}
    ram_pc = {}
    for run in a.runs:
        cap, name = load_captures(run)
        run_key = os.path.basename(os.path.normpath(run))
        rt = per_run.setdefault(run_key, {"rom": 0, "ram": 0})
        for c in cap["costs"]:
            if c.get("record_kind") != "instruction":
                continue
            pc = int(c["target_pc24"], 16)
            n, cyc = c["interpreted_instructions"], c["guest_cycles"]
            if 0x7E0000 <= pc < 0x800000:
                totals["ram"][0] += n; totals["ram"][1] += cyc; rt["ram"] += cyc
                ram_pc[pc] = ram_pc.get(pc, 0) + cyc
                continue
            totals["rom"][0] += n; totals["rom"][1] += cyc; rt["rom"] += cyc
            own = owner(pc)
            e = per_func.setdefault(own, {"insns": 0, "cycles": 0, "mx": {}, "runs": {}, "hot_pc": {}})
            e["insns"] += n
            e["cycles"] += cyc
            e["mx"][c["entry_mx"]] = e["mx"].get(c["entry_mx"], 0) + cyc
            e["runs"][run_key] = e["runs"].get(run_key, 0) + cyc
            e["hot_pc"][pc] = e["hot_pc"].get(pc, 0) + cyc

    total_cyc = totals["rom"][1] + totals["ram"][1]
    print(f"Runs: {', '.join(os.path.basename(os.path.normpath(r)) for r in a.runs)}")
    print(f"Interpreted cycles: {total_cyc}  ROM {totals['rom'][1]} ({100*totals['rom'][1]/max(total_cyc,1):.1f} %)"
          f"  WRAM {totals['ram'][1]} ({100*totals['ram'][1]/max(total_cyc,1):.1f} %)")
    for k, v in per_run.items():
        s = v["rom"] + v["ram"]
        print(f"  {k}: ROM {v['rom']} ({100*v['rom']/max(s,1):.1f} %)  WRAM {v['ram']} ({100*v['ram']/max(s,1):.1f} %)")

    nodes = {}
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as f:
            nodes = json.load(f)["nodes"]

    # A PC counts as "AOT present" when the smallest AOT node encloses it. The span is an approximation;
    # tails widen it (C00008 reaches over all of C0), so only nodes up to MAX_SPAN count, and the
    # report and the JSON name the node.
    aot = sorted((n["min_pc24"], n["max_pc24"], k) for k, n in nodes.items()
                 if n["disposition"] == "aot_eligible" and n.get("min_pc24") is not None)
    aot = [x for x in aot if x[2][0] in "CDEF" and x[1] - x[0] <= MAX_SPAN]
    starts = [x[0] for x in aot]

    def covering(pc):
        near = aot[bisect.bisect_left(starts, pc - MAX_SPAN):bisect.bisect_right(starts, pc)]
        return min((x for x in near if x[1] >= pc), key=lambda x: x[1] - x[0], default=None)

    rows = sorted(per_func.items(), key=lambda kv: -kv[1]["cycles"])
    out = []
    class_cycles = {"aot": 0, "no_aot": 0}
    for own, e in rows:
        name, emit = syms[own] if own is not None else ("?", "?")
        mx = max(e["mx"], key=e["mx"].get)
        hot = max(e["hot_pc"], key=e["hot_pc"].get)
        node = nodes.get(f"{own:06X}:{mx}") if own is not None else None
        cov = covering(hot)
        cls = "aot" if cov else "no_aot"
        class_cycles[cls] += e["cycles"]
        out.append({"addr": f"{own:06X}" if own is not None else None, "name": name, "emit": emit,
                    "cycles": e["cycles"], "insns": e["insns"], "mx": e["mx"], "runs": e["runs"],
                    "hot_pc": f"{hot:06X}", "hot_cycles": e["hot_pc"][hot], "class": cls,
                    "covered_by": cov[2] if cov else None,
                    "disposition": node["disposition"] if node else None,
                    "reasons": node.get("reasons", []) if node else []})
    print(f"\nROM by state: AOT body present {class_cycles['aot']}, no AOT body {class_cycles['no_aot']}")
    for cls, title in (("aot", "AOT body present (yield, wait function, goto landing)"),
                       ("no_aot", "no AOT body (candidates)")):
        sel = [r for r in out if r["class"] == cls]
        print(f"\nTop {min(a.top, len(sel))} {title}:")
        print(f"{'Cycles':>11} {'%ROM':>6}  {'Addr':<6} {'Function':<26} {'emit':<5} {'M/X':<5} hottest PC; node; reason")
        for r in sel[:a.top]:
            mx = max(r["mx"], key=r["mx"].get)
            print(f"{r['cycles']:>11} {100*r['cycles']/max(totals['rom'][1],1):>5.1f}%  "
                  f"{r['addr'] or '?':<6} {r['name'][:26]:<26} {str(r['emit']):<5} {mx:<5} "
                  f"{r['hot_pc']} ({100*r['hot_cycles']/max(r['cycles'],1):.0f} %); {r['covered_by'] or '-'}; "
                  f"{(r['reasons'] or [''])[0]}")
    print("\nHottest WRAM PCs (cycles, % of WRAM):")
    for pc, cyc in sorted(ram_pc.items(), key=lambda kv: -kv[1])[:12]:
        print(f"  {pc:06X} {cyc:>11} {100*cyc/max(totals['ram'][1],1):>5.1f}%")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"totals": totals, "per_run": per_run, "functions": out}, f, indent=1)


if __name__ == "__main__":
    main()
