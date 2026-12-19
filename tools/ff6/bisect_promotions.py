#!/usr/bin/env python3
"""Finds the promotions that break the boot: prefix bisection (ddmin style) between a good and a
bad tools/ff6/symbols_overrides.toml (generated block).

Usage (MSYS2 MINGW64, cwd = GR):
  python tools/ff6/bisect_promotions.py <good.toml> <bad.toml> <tag> [--fest k1,k2,..] [--prefix N]

Candidates = entries of bad that good does not have (order as in the block). Each test writes
good + a subset -> symbols_sync -> regen -> build -> route r01, started like regress.sh starts it
(validation/regress.ini, own run directory as cwd). "good" = what the suite's run row asks for:
exit 0 and the script ran to its quit.

The search rests on two assumptions and tests both before it starts: the whole candidate set
breaks, and the good set does not. If one does not hold, it stops (exit 1) and names no culprit.
A third one is not tested: more promotions repair nothing. The search looks for the smallest
prefix that breaks; its last element is necessary ("fixed"), then it goes on in the rest before
it until the fixed elements break on their own. Resume: --fest with the keys fixed so far
(bbaaaa, lower case), --prefix with the length of the prefix that is still open.

Logs: <work>/logs/bisect_<tag>_<n>.log (route: ..._run.log), runs: <work>/run/<tag>_<n>; <work> is
FF6_WORK, default work/ in this repository.
symbols_overrides.toml and recomp/symbols.toml get their old content back at the end, also after
an error or Ctrl+C (not when the process is killed). src/gen and build/ keep the last tested set:
regenerate and build afterwards.
"""
import contextlib, os, re, shutil, subprocess, sys

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WS = os.path.dirname(GR)
WORK = os.path.abspath(os.environ.get("FF6_WORK") or os.path.join(GR, "work"))
OVR = os.path.join(GR, "tools", "ff6", "symbols_overrides.toml")
SYMBOLS = os.path.join(GR, "recomp", "symbols.toml")   # written by symbols_sync.py
BEGIN = "# >>> BEGIN promote_misses (generated, do not edit by hand)"
END = "# <<< END promote_misses"
EXE = os.path.join(GR, "build", "FinalFantasyViSNESRecomp.exe")   # CreateProcess needs it absolute
ROUTE = os.path.join(GR, "validation", "routes", "r01_boot_title.txt")
CONFIG = os.path.join(GR, "validation", "regress.ini")
QUIT = re.compile(r"exit: script quit after \d+ frames")


def split(path):
    with open(path, encoding="utf-8") as f:
        t = f.read()
    head, block = t[:t.index(BEGIN)], t[t.index(BEGIN) + len(BEGIN):t.index(END)]
    ents = []
    for chunk in block.split("[[func]]")[1:]:
        a = re.search(r'addr = "([0-9a-f]{4})"', chunk).group(1)
        b = re.search(r"bank = 0x([0-9a-f]{2})", chunk).group(1)
        ents.append((b + a, "[[func]]" + chunk.rstrip() + "\n\n"))
    return head, ents


@contextlib.contextmanager
def restored(*paths):
    """Gives the files their old bytes back, however the block ends."""
    old = []
    for p in paths:
        with open(p, "rb") as f:
            old.append((p, f.read()))
    try:
        yield
    finally:
        for p, data in old:
            with open(p, "wb") as f:
                f.write(data)


def run_route(rom, run, log):
    """Runs r01 the way regress.sh does; True when its run row would pass."""
    shutil.rmtree(run, ignore_errors=True)
    os.makedirs(run)
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SNESRECOMP_DUMP_DIR=run,
               SNESRECOMP_COVERAGE_DIR=run, SNESRECOMP_TIER2_CAPTURE="1")
    with open(log, "w") as lf:
        try:
            # cwd = run directory: saves/save.srm is relative to it, so every run starts without one.
            rc = subprocess.call([EXE, "--no-launcher", "--rom", rom, "--config", CONFIG, "--script", ROUTE],
                                 cwd=run, stdout=lf, stderr=subprocess.STDOUT, env=env, timeout=600)
        except subprocess.TimeoutExpired:
            return False, "timeout"
    with open(log, encoding="utf-8", errors="replace") as f:
        done = QUIT.search(f.read())
    return rc == 0 and done is not None, f"rc={rc}" + ("" if done else ", script did not reach its quit")


class Tester:
    """fails(entries, label): does the boot break with these entries in the generated block?"""

    def __init__(self, head, tag, rom):
        self.head, self.tag, self.rom = head, tag, rom
        self.n, self.cache = 0, {}

    def fails(self, ents, label):
        key = frozenset(k for k, _ in ents)
        if key in self.cache:
            return self.cache[key]
        self.n += 1
        t = f"{self.tag}_{self.n}"
        with open(OVR, "w", encoding="utf-8", newline="\n") as f:
            f.write(self.head + BEGIN + "\n" + "".join(x for _, x in ents) + END + "\n")
        os.makedirs(os.path.join(WORK, "logs"), exist_ok=True)
        log = os.path.join(WORK, "logs", f"bisect_{t}")
        with open(log + ".log", "w") as lf:
            for cmd in ([sys.executable, "tools/ff6/symbols_sync.py"],
                        [shutil.which("bash") or "bash", "tools/regen.sh", "--rom", self.rom],
                        ["cmake", "--build", "build"]):
                if subprocess.call(cmd, cwd=GR, stdout=lf, stderr=subprocess.STDOUT):
                    print(f"{t} {label}: ERROR in {cmd}, log {log}.log", flush=True)
                    sys.exit(2)
        ok, why = run_route(self.rom, os.path.join(WORK, "run", t), log + "_run.log")
        self.cache[key] = not ok
        print(f"{t} {label}: {len(ents)} entries, {why} -> {'good' if ok else 'BAD'}", flush=True)
        return not ok


def search(good, new, culprits, items, fails):
    """The culprits among `items` (open prefix) and `culprits` (fixed already), or None when a
    starting assumption does not hold. `new` = all candidates, for the cross-check."""
    culprits = list(culprits)
    if not fails(good + culprits + items, "whole set"):
        print("The whole set boots: nothing to search. Other cause (stale build, hand entries of the bad "
              "file, another route)?", flush=True)
        return None
    if fails(good, "good set alone"):
        print("The good set breaks as well: the candidates are not the cause.", flush=True)
        return None
    # Invariant: good + culprits + items breaks, and that set has been tested.
    while items and not (culprits and fails(good + culprits, f"only {len(culprits)} fixed")):
        base = good + culprits
        lo, hi = 0, len(items)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if fails(base + items[:mid], f"prefix {mid}/{len(items)} + {len(culprits)} fixed"):
                hi = mid
            else:
                lo = mid
        c = items[hi - 1]
        culprits.append(c)
        items = items[:hi - 1]
        print(f"fixed: {c[0]} {c[1].splitlines()[1]} (open --prefix length now {len(items)})", flush=True)
    print("Set:", ",".join(c[0] for c in culprits), flush=True)
    ck = {c[0] for c in culprits}
    ok = not fails(good + [e for e in new if e[0] not in ck], "everything without the set")
    print(f"Cross-check, everything without the set: {'boots' if ok else 'breaks AS WELL'}", flush=True)
    return culprits


def main():
    args = sys.argv[1:]
    opts = {a: args[i + 1] for i, a in enumerate(args[:-1]) if a in ("--fest", "--prefix")}
    pos = [a for i, a in enumerate(args) if a not in opts and (i == 0 or args[i - 1] not in opts)]
    if len(pos) != 3 or any(a.startswith("--") for a in pos):
        sys.exit(__doc__)
    good_path, bad_path, tag = pos
    rom = os.path.abspath(os.environ.get("SNESRECOMP_ROM")
                          or os.path.join(WS, "rom", "Final Fantasy III (USA).sfc"))
    head, good = split(good_path)
    _, bad = split(bad_path)
    gk = {k for k, _ in good}
    new = [e for e in bad if e[0] not in gk]
    fest = [k for k in opts.get("--fest", "").split(",") if k]
    unknown = sorted(set(fest) - {k for k, _ in new})
    if unknown:
        sys.exit(f"--fest: not a candidate: {','.join(unknown)}")
    culprits = [e for e in new if e[0] in fest]
    items = [e for e in new[:int(opts.get("--prefix", len(new)))] if e[0] not in fest]
    print(f"good {len(good)}, bad {len(bad)}, new {len(new)}, fixed {len(culprits)}, open {len(items)}",
          flush=True)
    if not culprits and not items:
        sys.exit("no candidates: the bad file has no entry that the good one lacks")
    try:
        with restored(OVR, SYMBOLS):
            found = search(good, new, culprits, items, Tester(head, tag, rom).fails)
    finally:
        print("symbols_overrides.toml and symbols.toml restored; src/gen and build/ hold the last tested "
              "set: run regen.sh and the build.", flush=True)
    return 0 if found is not None else 1


if __name__ == "__main__":
    sys.exit(main())
