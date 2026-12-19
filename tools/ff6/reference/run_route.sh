#!/usr/bin/env bash
# Runs a route on the reference emulator and writes its dumps, which regress.sh compares when they exist.
# MSYS2 MINGW64, cwd = this repository:
#
#   bash tools/ff6/reference/run_route.sh <route.txt> <name> [timeout in s]
#
# Writes <work>/ref/<name> (an old one is replaced) and <work>/logs/ref_<name>.log; <work> is FF6_WORK, default
# work/ in this repository. For the suite <name> is the route's number: run_route.sh validation/routes/r14_battle_types.txt r14. Which dumps are compared:
# validation/reference.toml and validation/masks.toml.
#
# Needs the framework's frontend (cmake -S snesrecomp/tools/snesref -B build/snesref -G Ninja && cmake --build
# build/snesref) and a core: CORE, default ../toolchain/cores/snes9x_debug_libretro.dll from build_snes9x.sh.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/../../.." || exit 2
[ $# -ge 2 ] || { sed -n '2,/^set -u/p' "$0" | sed -n 's/^# \{0,1\}//p' >&2; exit 2; }
GR=$PWD
WS="$(cd .. && pwd)"
WORK="$(realpath -m "${FF6_WORK:-$GR/work}")"
ROM="${SNESRECOMP_ROM:-$WS/rom/Final Fantasy III (USA).sfc}"
CORE="${CORE:-$WS/toolchain/cores/snes9x_debug_libretro.dll}"
route=$1; name=$2; limit=${3:-600}
case "$name" in ""|.*|*/*|*\\*) echo "run_route.sh: bad name: $name" >&2; exit 2 ;; esac
for f in "$route" "$ROM" "$CORE" build/snesref/snesref.exe; do
  [ -f "$f" ] || { echo "run_route.sh: missing $f" >&2; exit 2; }
done
out="$WORK/ref/$name"; log="$WORK/logs/ref_$name.log"
rm -rf "$out"; mkdir -p "$out" "$WORK/logs"
SNESREF_HEADLESS=1 SNESREF_WRAM_FILL=0 SNESREF_SCRIPT="$route" SNESREF_DUMP_DIR="$out" \
  timeout "$limit" build/snesref/snesref.exe "$CORE" "$ROM" > "$log" 2>&1
rc=$?
grep -E 'until|quit|timed' "$log" | tail -4
echo "rc=$rc, $(ls "$out" | grep -c 'wram\.bin$') dumps in $out"
exit $rc
