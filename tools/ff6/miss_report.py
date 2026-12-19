#!/usr/bin/env python3
"""Miss report: wraps tier2_ingest.py --json for one run.

Usage: python tools/ff6/miss_report.py work/run/<r> [--top N] [--capture-dir DIR]

Reads the coverage captures (*.json/*.jsonl) from the run directory. Without captures there
it fails, unless --capture-dir names where to take the newest session from; that session is
then copied into the run directory. Interactive sessions write to
%LOCALAPPDATA%/snesrecomp-coverage/finalfantasyvi. There is no implicit fallback: a run that
wrote no capture must not get the report of another session.

Output: the top N ROM misses (address, symbol, M/X, reason, hits) and a summary. Targets in
WRAM (7E/7F) belong to the allowlist (RAM code runs in the interpreter) and are only counted.
ROM misses in validation/miss_allowlist.toml (target + M/X, each with a reason) are listed apart.
Exit 1 as long as ROM misses that are not tolerated remain.

With --log <stderr log of the run>: also lists the skipped dispatches the runtime reports
there, one line per site on its first hit: `[dispatch-oob]` (a dispatch value missing from
a generated switch, always on since snesrecomp patch 0015) and `[unresolved-abandon]` (an
unresolved transfer abandoned without its handler). They are not in the coverage captures,
because no interpreter transfer happens. Each one also makes the exit code 1.

Writes the counts to miss_counts.json in the run directory (discoveries, rom, allowlist, wram,
interpreted), which regress_check.py reads (issue #35); the text above is for people. A stale file
is removed first, so a report that stops early leaves none. A malformed allowlist stops the report
with a message (issue #20).
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tomllib

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INGEST = os.path.join(GR, "snesrecomp", "tools", "tier2_ingest.py")
MANIFEST = os.path.join(GR, "src", "gen", "program_manifest.json")
SYMBOLS = os.path.join(GR, "recomp", "symbols.toml")
ALLOWLIST = os.path.join(GR, "validation", "miss_allowlist.toml")


COUNTS = "miss_counts.json"


def load_allowlist(path=None):
    """{(target, mx): entry}; stops with a message on a malformed file."""
    path = path or ALLOWLIST
    if not os.path.exists(path):
        return {}
    name = os.path.relpath(path, GR) if path.startswith(GR) else path
    try:
        with open(path, "rb") as f:
            entries = tomllib.load(f).get("miss", [])
    except tomllib.TOMLDecodeError as err:
        sys.exit(f"miss_report: {name}: not valid TOML: {err}")
    keys = {"target", "mx", "reason", "resolve"}
    for n, e in enumerate(entries, 1):
        t = e.get("target")
        ok_t = isinstance(t, int) and not isinstance(t, bool)
        problems = []
        if set(e) - keys:
            problems.append(f"unknown key(s) {', '.join(sorted(set(e) - keys))}")
        if not ok_t:
            problems.append("target must be an integer, the PC24 of the miss")
        if not isinstance(e.get("mx"), str) or not re.fullmatch(r"M[01]X[01]", e["mx"]):
            problems.append('mx must be the entry width, such as "M1X0"')
        if not all(isinstance(e.get(k), str) and e[k].strip() for k in ("reason", "resolve")):
            problems.append("needs reason and resolve")
        if problems:
            where = f"[[miss]] entry {n}" + (f" (target {t:#08x})" if ok_t else "")
            sys.exit(f"miss_report: {name}: {where}: {'; '.join(problems)}")
    return {(e["target"], e["mx"]): e for e in entries}


def load_symbols():
    with open(SYMBOLS, "rb") as f:
        funcs = tomllib.load(f).get("func", [])
    return {(int(x["bank"]) << 16) | int(x["addr"], 16): x["name"] for x in funcs}


SKIP_RE = re.compile(r"^\[(dispatch-oob|unresolved-abandon)\] first hit site=\$([0-9A-Fa-f]{6})"
                     r"(?: value=\$([0-9A-Fa-f]{1,6}))? frame=(-?\d+)")


def skipped_dispatches(lines):
    """(kind, site, value or None, frame) for each first-hit line of the runtime's stderr."""
    out = []
    for line in lines:
        m = SKIP_RE.match(line)
        if m:
            out.append((m[1], int(m[2], 16), int(m[3], 16) if m[3] else None, int(m[4])))
    return out


def manifest_arg(run_dir):
    """The manifest relative to the run directory: Windows Python cannot always open the absolute path.
    Between two drives there is no relative path (ValueError), then the absolute one (issue #41)."""
    try:
        return os.path.relpath(MANIFEST, run_dir)
    except ValueError:
        return MANIFEST


def ensure_captures(run_dir, capture_dir):
    # A capture name ends in _s<number>; without the digit dump tags match too (back_south.info.json)
    found = sorted(glob.glob(os.path.join(run_dir, "*_s[0-9]*.json")))
    if found:
        return [os.path.basename(p) for p in found]
    if not capture_dir:
        sys.exit(f"miss_report: no captures in {run_dir}. To report another session, pass "
                 "--capture-dir (interactive sessions: %LOCALAPPDATA%/snesrecomp-coverage/finalfantasyvi).")
    cap = capture_dir
    jsons = sorted(glob.glob(os.path.join(cap, "*.json")), key=os.path.getmtime)
    if not jsons:
        sys.exit(f"miss_report: no captures in {run_dir} or {cap}")
    newest = jsons[-1]
    for p in (newest, newest[:-5] + ".jsonl"):
        if os.path.exists(p):
            shutil.copy(p, run_dir)
    return [os.path.basename(newest)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--capture-dir", help="take the newest session from here when the run "
                                          "directory has no captures")
    ap.add_argument("--log", help="stderr log of the run: list skipped dispatches")
    a = ap.parse_args()
    run_dir = os.path.abspath(a.run_dir)
    counts = os.path.join(run_dir, COUNTS)
    if os.path.exists(counts):
        os.remove(counts)
    allow = load_allowlist()
    caps = ensure_captures(run_dir, a.capture_dir)
    r = subprocess.run([sys.executable, "-I", INGEST, "--json", "--program-manifest",
                        manifest_arg(run_dir)] + caps,
                       cwd=run_dir, capture_output=True, text=True)
    if r.returncode:
        sys.exit("miss_report: tier2_ingest failed:\n" + r.stderr[-1500:])
    d = json.loads(r.stdout)
    with open(os.path.join(run_dir, "ingest.json"), "w") as f:
        f.write(r.stdout)
    disc = d["discoveries"]
    ram = [x for x in disc if 0x7E0000 <= int(x["target_pc24"], 16) < 0x800000]
    allowed = [x for x in disc if x not in ram and (int(x["target_pc24"], 16), x["entry_mx"]) in allow]
    rom = [x for x in disc if x not in ram and x not in allowed]
    rom.sort(key=lambda x: -x["observed_hits"])
    with open(counts, "w", encoding="utf-8") as f:
        json.dump({"discoveries": len(disc), "rom": len(rom), "allowlist": len(allowed), "wram": len(ram),
                   "interpreted": d["interpreted_instructions"]}, f)
    print(f"Captures: {', '.join(caps)}")
    print(f"Interpreted: {d['interpreted_instructions']} instr., {d['interpreted_guest_cycles']} cycles")
    for w in d["warnings"]:
        print("WARNING:", w)
    print(f"Discoveries: {len(disc)} (ROM misses {len(rom)}, ROM allowlist {len(allowed)}, "
          f"WRAM allowlist {len(ram)})")
    syms = load_symbols()
    for x in allowed:
        t = int(x["target_pc24"], 16)
        print(f"  tolerated: {x['target_pc24']} {syms.get(t, '?'):<20} {x['entry_mx']} "
              f"- {allow[(t, x['entry_mx'])]['reason']}")
    reasons = {}
    for x in rom:
        k = (x["fallback_reason"], x["site_kind"])
        reasons[k] = reasons.get(k, 0) + 1
    for (fr, sk), n in sorted(reasons.items()):
        print(f"  {fr} / {sk}: {n}")
    print(f"Top {min(a.top, len(rom))} ROM misses:")
    for x in rom[:a.top]:
        t = int(x["target_pc24"], 16)
        print(f"  {x['target_pc24']} {syms.get(t, '?'):<28} {x['entry_mx']} "
              f"E{x['emulation']} {x['site_kind']:<8} hits={x['observed_hits']} "
              f"from {x['site_pc24']}")
    skipped = []
    if a.log:
        with open(a.log, encoding="utf-8", errors="replace") as f:
            skipped = skipped_dispatches(f)
        print(f"Skipped dispatches (run log): {len(skipped)}")
        for kind, site, value, frame in skipped:
            val = f" value=${value:06X}" if value is not None else ""
            print(f"  {kind} site=${site:06X}{val} first frame {frame}")
    sys.exit(1 if rom or skipped else 0)


if __name__ == "__main__":
    main()
