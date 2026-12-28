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
# SPC=1 also writes <tag>.spc.bin, the SPC RAM at every dump, for tools/ff6/compare_spc.py; the core must come from the
# build_snes9x.sh of 2026-12-28 or later. The trace it is taken from (about 100 KB per frame) is deleted afterwards.
#
# AUDIO=1 also writes audio.wav, the output of the S-DSP, for tools/ff6/compare_audio.py.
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
trace=""
if [ "${SPC:-0}" = 1 ]; then trace="$out/apuram.jsonl"; export SNESREF_APURAM_TRACE_FILE="$trace"; fi
[ "${AUDIO:-0}" = 1 ] && export SNESREF_WAV="$out/audio.wav"
SNESREF_HEADLESS=1 SNESREF_WRAM_FILL=0 SNESREF_SCRIPT="$route" SNESREF_DUMP_DIR="$out" \
  timeout "$limit" build/snesref/snesref.exe "$CORE" "$ROM" > "$log" 2>&1
rc=$?
if [ -n "$trace" ]; then
  if [ -s "$trace" ]; then python tools/ff6/compare_spc.py extract "$trace" "$out" || rc=3
  else echo "run_route.sh: no SPC trace, the core does not give out the SPC RAM" >&2; rc=3; fi
  rm -f "$trace"
fi
grep -E 'until|quit|timed' "$log" | tail -4
echo "rc=$rc, $(ls "$out" | grep -c 'wram\.bin$') dumps in $out"
exit $rc
