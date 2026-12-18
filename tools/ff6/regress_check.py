#!/usr/bin/env python3
"""Prueft einen Routenlauf gegen validation/expected/<route>.toml (Teil von regress.sh).

Aufruf: python tools/ff6/regress_check.py <route> <run_dir> <run_log> <miss_counts.json>
        [--update]

Geprueft werden:
  - Skript-Ereignisse (`script f=...`-Zeilen des Laufs: until-Frames, dumps, quit),
  - SHA-256 of every dump file (wram/vram/cgram/oam/sram/fb.bgrx) as the run wrote it. The masks of
    validation/masks.toml explain differences from the reference and play no part here (issue #10):
    a run is deterministic (validation/regress.ini), so not one byte of its own dumps may change.
  - the miss counts of miss_report.py (miss_counts.json in the run directory, issue #35). Changed
    counts are only reported; the exit code of miss_report.py decides on ROM misses. A missing or
    incomplete file fails, and --update then writes nothing.
Ausgabe: Tabellenzeilen fuer regress.sh. Exit 1 bei abweichenden Ereignissen/Hashes.
--update schreibt die Erwartung neu; die Aenderung braucht einen begruendeten Eintrag
in validation/CHANGELOG.md.
"""
import argparse, hashlib, json, os, sys, tomllib

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXPECTED = os.path.join(GR, "validation", "expected")
KINDS = (("wram", "wram.bin"), ("vram", "vram.bin"), ("cgram", "cgram.bin"),
         ("oam", "oam.bin"), ("sram", "sram.bin"), ("fb", "fb.bgrx"))
MISS_KEYS = ("discoveries", "rom", "allowlist", "wram", "interpreted")


def row(route, check, ok, detail=""):
    print(f"{route:<16} {check:<16} {ok:<5} {detail}")


def events(log):
    """Every `script f=` line of the run, in order and with repeats.

    The text of an `until` event holds the frame, the address and the wait, not the operator or
    the value. Two conditions on one address in the same frame print the same text (r04 after the
    console reset, r12), and each is an event of its own: dropping repeats would let one of them
    disappear unnoticed. The logs print each event once, so there is nothing to collapse.
    """
    with open(log, encoding="utf-8", errors="replace") as f:
        return [s[7:] for s in map(str.strip, f) if s.startswith("script f=")]


def dump_hashes(run_dir):
    tags = sorted(f[:-len(".wram.bin")] for f in os.listdir(run_dir) if f.endswith(".wram.bin"))
    out = {}
    for tag in tags:
        h = {}
        for kind, suffix in KINDS:
            p = os.path.join(run_dir, f"{tag}.{suffix}")
            if os.path.exists(p):
                with open(p, "rb") as f:
                    h[kind] = hashlib.sha256(f.read()).hexdigest()
        out[tag] = h
    return out


def miss_counts(path):
    """The counts miss_report.py wrote, or (None, why) when the file is missing or incomplete."""
    try:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
    except FileNotFoundError:
        return None, f"{os.path.basename(path)} missing: miss_report.py did not finish"
    except (OSError, ValueError) as err:
        return None, f"{os.path.basename(path)} unreadable: {err}"
    if not isinstance(c, dict):
        return None, f"{os.path.basename(path)} is no JSON object"
    lack = [k for k in MISS_KEYS if not isinstance(c.get(k), int)]
    if lack:
        return None, f"{os.path.basename(path)} lacks {', '.join(lack)}"
    return {k: c[k] for k in MISS_KEYS}, ""


def write_expected(path, route, ev, hashes, miss):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# Expectation for route {route} (tools/ff6/regress.sh, regress_check.py --update).\n"
                "# Hashes: SHA-256 of the dump files as the run wrote them, no masks.\n"
                "# Change only with a justified entry in validation/CHANGELOG.md.\n")
        f.write("events = [\n" + "".join(f'  "{e}",\n' for e in ev) + "]\n")
        f.write("\n[miss]  # nur gemeldet, nicht entscheidend\n")
        for k, v in miss.items():
            f.write(f"{k} = {v}\n")
        for tag, h in hashes.items():
            f.write(f"\n[dump.{tag}]\n")
            for k, v in h.items():
                f.write(f'{k} = "{v}"\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("route"); ap.add_argument("run_dir"); ap.add_argument("run_log")
    ap.add_argument("miss_counts", help="miss_counts.json of miss_report.py")
    ap.add_argument("--update", action="store_true")
    a = ap.parse_args()
    ev = events(a.run_log)
    hashes = dump_hashes(a.run_dir)
    miss, why = miss_counts(a.miss_counts)
    path = os.path.join(EXPECTED, f"{a.route}.toml")
    if a.update:
        if miss is None:
            row(a.route, "Miss-Zahlen", "FAIL", why + ", expectation not rewritten")
            sys.exit(1)
        os.makedirs(EXPECTED, exist_ok=True)
        write_expected(path, a.route, ev, hashes, miss)
        row(a.route, "Erwartung", "NEU", os.path.relpath(path, GR).replace(os.sep, "/") +
            " geschrieben (CHANGELOG-Eintrag noetig)")
        return
    if not os.path.exists(path):
        row(a.route, "Erwartung", "FAIL", "fehlt (erst --update, dann CHANGELOG)")
        sys.exit(1)
    try:
        with open(path, "rb") as f:
            exp = tomllib.load(f)
    except tomllib.TOMLDecodeError as err:
        row(a.route, "Erwartung", "FAIL", f"{os.path.relpath(path, GR)}: not valid TOML: {err}")
        sys.exit(1)
    bad = 0
    if ev == exp.get("events", []):
        row(a.route, "Ereignisse", "PASS", "; ".join(ev[:2]) + (" ..." if len(ev) > 2 else ""))
    else:
        bad += 1
        row(a.route, "Ereignisse", "FAIL", f"erwartet {exp.get('events')}")
        row("", "", "", f"bekommen {ev}")
    exp_dumps = exp.get("dump", {})
    for tag in sorted(set(hashes) | set(exp_dumps)):
        got, want = hashes.get(tag, {}), exp_dumps.get(tag, {})
        diff = sorted(k for k in set(got) | set(want) if got.get(k) != want.get(k))
        if diff:
            bad += 1
        row(a.route, f"Hashes {tag}", "FAIL" if diff else "PASS",
            ("abweichend: " + ", ".join(diff)) if diff else ", ".join(got))
    if miss is None:
        row(a.route, "Miss-Zahlen", "FAIL", why)
        sys.exit(1)
    want_miss = exp.get("miss", {})
    changed = [f"{k} {want_miss.get(k)}->{miss.get(k)}" for k in sorted(set(miss) | set(want_miss))
               if miss.get(k) != want_miss.get(k)]
    row(a.route, "Miss-Zahlen", "INFO" if changed else "PASS",
        ("geaendert: " + ", ".join(changed)) if changed else
        f"ROM {miss.get('rom')}, geduldet {miss.get('allowlist')}, WRAM {miss.get('wram')}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
