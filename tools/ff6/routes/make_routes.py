#!/usr/bin/env python3
"""Runs the route generators in this directory: r06, r10, r12 to r43, r48 and r49 of validation/routes.

  python tools/ff6/routes/make_routes.py [r14 r16 ...]          check: is each route what its generator writes?
  python tools/ff6/routes/make_routes.py --write [r14 r16 ...]  rewrite the routes that differ

Without names all generated routes. Exit 0: all equal (or rewritten), 1: a route differs or a
generator failed. r01 to r05, r07, r08, r11 and r44 to r47 were written by hand and have no generator.

To change a route, change its generator or its inputs here (rNN_header.txt, rNN_battles.json,
rNN_keys.json, battle_setup.txt, r06_prefix.txt) and run --write; a command that changes needs
new expectations (regress.sh --update and an entry in validation/CHANGELOG.md). Drafts: a
generator runs on its own as well, `python rNN_gen.py <out.txt> ...`; its head names its options.

Some routes take their opening from another route (BASED_ON), so the order in TABLE matters.
The generators marked "rom" look up monster slots or spell costs in the ROM (SNESRECOMP_ROM,
default ../rom); no ROM data is stored here.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import route_env

OUT = object()    # place of the output path in the arguments
R06 = "0:0,1:0,2:0,0:1,1:1,2:2,0:2,1:2,2:3,0:3,1:3,2:1"
R13 = ("lore,runic,mimic,capture,xmagic,gprain,jump,morph,def:2,revert,fight,control,row:2,def:0,ctrlact,rage,"
       "hp1,lore,win")
R20 = "387,452,444,462,440,460"


def J(name):
    return os.path.join(HERE, name + ".json")


# route -> (generator, arguments, flags); "head": rNN_header.txt goes in front of the generator's output
TABLE = {
    "r06": ("r06_gen", [OUT, R06, "3"], ""),
    "r10": ("r10_gen", [OUT], ""),
    "r12": ("r12_gen", [OUT], ""),
    "r13": ("r13_gen", [OUT, R13, "3"], ""),
    "r14": ("r14_gen", [OUT], "head"),
    "r15": ("r15_gen", [OUT], "head"),
    "r16": ("r16_gen", [J("r16_battles"), OUT], "head"),
    "r17": ("r16_gen", [J("r17_battles"), OUT], "head"),
    "r18": ("r18_gen", [OUT], ""),
    "r19": ("r19_gen", [OUT], "head rom"),
    "r20": ("r20_gen", [OUT, R20], "head rom"),
    "r21": ("r21_gen", [J("r21_battles"), OUT], "head rom"),
    "r22": ("r22_gen", [J("r22_battles"), OUT], ""),
    "r23": ("r23_gen", [OUT], ""),
    "r24": ("r24_gen", [OUT], "rom"),
    "r25": ("r25_gen", [OUT], ""),
    "r26": ("r26_gen", [OUT], ""),
    "r27": ("r27_gen", [OUT], "rom"),
    "r28": ("r28_gen", [OUT], ""),
    "r29": ("r29_gen", [OUT], ""),
    "r30": ("r30_gen", [OUT], "rom"),
    "r31": ("r31_gen", [OUT], "rom"),
    "r32": ("r32_gen", [OUT], ""),
    "r33": ("r33_gen", [OUT], "rom"),
    "r34": ("r34_gen", [OUT], "rom"),
    "r35": ("r35_gen", [OUT], ""),
    "r36": ("r36_gen", [OUT], ""),
    "r37": ("r37_gen", [OUT], "rom"),
    "r38": ("r38_gen", [OUT], ""),
    "r39": ("r39_gen", [OUT], ""),
    "r40": ("r40_gen", [OUT], "rom"),
    "r41": ("r41_gen", [OUT, J("r41_keys")], "head rom"),
    "r42": ("r42_gen", [OUT, J("r42_keys")], "head"),
    "r43": ("r43_gen", [OUT, J("r43_keys")], "head"),
    "r48": ("r48_gen", [OUT], ""),
    "r49": ("r49_gen", [OUT], ""),
}
BASED_ON = {"r12": "r04", "r48": "r10", "r49": "r10", "r14": "r13", "r15": "r13",
            **{r: "r14" for r in "r18 r19 r20 r24 r27 r30 r31 r33 r34 r35 r36 r37".split()}}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def path_of(route):
    found = [n for n in os.listdir(route_env.ROUTES) if n.startswith(route + "_")]
    if len(found) != 1:
        raise RuntimeError(f"{route}: {len(found)} files in validation/routes")
    return route_env.ROUTES + found[0]


def generate(route):
    """The text the generator gives for this route."""
    gen, args, flags = TABLE[route]
    # The generators read their draft options from R<nn>_* variables; the route is made without them.
    env = {k: v for k, v in os.environ.items() if not (k[:1] == "R" and k[1:3].isdigit()) and k != "TOUR_NEXT"}
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "out.txt")
        r = subprocess.run([sys.executable, os.path.join(HERE, gen + ".py"), *(out if a is OUT else a for a in args)],
                           cwd=tmp, capture_output=True, text=True,
                           env=dict(env, SNESRECOMP_ROM=route_env.ROM, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"))
        if r.returncode:
            raise RuntimeError(f"{gen}.py: " + (r.stderr.strip().splitlines() or ["no message"])[-1])
        text = read(out)
    return (read(os.path.join(HERE, route + "_header.txt")) if "head" in flags else "") + text


def needs_rom(route):
    return "rom" in TABLE[route][2]


def check(routes):
    """{route: None when equal, else a message}. The generators only read, so they run side by side."""
    def one(route):
        try:
            new, old = generate(route).split("\n"), read(path_of(route)).split("\n")
        except (RuntimeError, OSError) as e:
            return str(e)
        if new == old:
            return None
        n = next((i for i, (a, b) in enumerate(zip(new, old)) if a != b), min(len(new), len(old)))
        return f"differs from its generator from line {n + 1} on"
    with concurrent.futures.ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        return dict(zip(routes, pool.map(one, routes)))


def main(argv):
    write = "--write" in argv
    names = [a for a in argv if a != "--write"]
    unknown = [a for a in names if a not in TABLE]
    if unknown:
        sys.exit(f"no generator for: {' '.join(unknown)}\n\n{__doc__}")
    routes = [r for r in TABLE if not names or r in names]
    if not write:
        result = check(routes)
        for r, message in result.items():
            print(f"{r}: {message or 'equal'}")
        return 1 if any(result.values()) else 0
    for r in routes:    # one after the other: later routes read earlier ones
        text, path = generate(r), path_of(r)
        if text == read(path):
            print(f"{r}: unchanged")
            continue
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"{r}: rewritten")
        left = [b for b, base in BASED_ON.items() if base == r and b not in routes]
        if left:
            print(f"  based on {r}, check them as well: {' '.join(left)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
