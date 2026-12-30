#!/usr/bin/env bash
# FF6 differential co-simulation (PLAN 5.2, snesrecomp docs/COSIM.md). DEV/DIAGNOSTICS ONLY.
# cwd = GR, MSYS2 MINGW64 (WS/tools/msys.ps1). Changes nothing in the snesrecomp submodule.
#
#   bash tools/ff6/cosim/cosim.sh build
#   bash tools/ff6/cosim/cosim.sh gate1|gate2|gate3a|gate3b|gate4a|gate4b [MAX]
#   bash tools/ff6/cosim/cosim.sh avb|avbram [MAX]
#   bash tools/ff6/cosim/cosim.sh route <route.txt> [MAX]
#
# A = the game exe built with SNES_COSIM=ON for developers in build-cosim/ (headless via the SDL
#     dummy drivers, EnableAudio = 0, deterministic audio consumer SNES_COSIM_AUDIO=1).
# B = the same exe with every compiled body turned off (SNESRECOMP_PROGRAM_FALLBACK=interpreter):
#     one frame driver, one set of devices, the 65816 code interpreted instruction by instruction.
# So a split is generated code against the interpreter. The frame driver and the devices are the
# same on both sides; what they do is checked against snes9x (regress.sh, reference rows).
# Generated code charges what the interpreter charges, with one known rest: the halt of a HDMA
# step is placed on the interpreter's bus cycle, and takes a fixed 18 clocks in generated code
# (snesrecomp runner/src/snes/snes.c, snes_hdma_halt). It moves a frame cut by an instruction now
# and then, which route_cmp.py reports as a transient. It can also move a CPU write to an APU port
# by one SPC cycle (frame 58 of the boot: 18 clocks); the SPC then runs one cycle apart for good,
# and a later handshake (`cmp $2140`) or `$4210` wait may end one pass apart on the two sides. So
# every route with the new-game opening splits for good in frame 3519 (docs/STATUS.md, "Pin session
# 12-20"); a stretch such as one battle compares from a save state both sides load.
# Gates: 1 = A vs A, 2 = B vs B, 3a/3b = one WRAM byte flipped after cp 20 (must halt at cp 21
# with only 'ram' split), 4a/4b = hash-vs-byte audit every 25 checkpoints. avb compares the full
# state, avbram only the 128 KiB WRAM. Logs: <work>/logs/cosim_<mode>.txt, stride 1 frame.
# For avb/avbram: COSIM_A_ENV="K=V ..." adds A-side environment, COSIM_B_ENV="K=V ..." B-side
# environment, COSIM_ARGS="..." adds coordinator options (e.g. "--compare cpu,ram
# --transient-grace 30").
# route: A against B, both playing the same route script. Pass 1 runs the script on A against A2
# (gate 1 over the route) and gives its length; pass 2 compares the WRAM of A and B with
# route_cmp.py: differences in the dead stack (at or below S) count as equal, live ones as
# transient up to GRACE checkpoints (default 120).
# The script copy (<work>/cosim/route_<r>.txt) drops dump lines (both sides would write their
# dumps into one directory).
# MAX defaults to the length of pass 1 minus 2 (A exits at quit).
# An until that times out in pass 1 fails the route (exit 1) before pass 2.
# COSIM_A_ENV and COSIM_B_ENV apply to pass 2, ROUTE_CMP_ARGS="..." adds route_cmp.py options
# (e.g. "--watch 0x131E,0x47 --watch-range 3640-3700"), ROUTE_REUSE_INPUT=1 skips pass 1 when
# its log exists. Logs: cosim_route1_<r>.txt and cosim_route_<r>.txt in <work>/logs.
# COSIM_PORT=<base> (default 4500): A listens on it, B on the next port. Runs at the same time in
# one workspace need base ports at least 2 apart; a port in use stops the script before it
# touches any file. With another base than 4500 every directory, log and route name of the run
# ends in _p<base>, and A runs from a copy of its build (two instances in one directory clash on
# the mod state); the copies (1.8 GB) stay until the next run on that port.
# A run ends only the processes it started (coord.py). Exit code 2: wrong command line, port in
# use, no build, or FATAL from the comparison.
# <work>: FF6_WORK, default work/ in this repository (git-ignored). Paths may contain spaces, not apostrophes.
set -u
GR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
WS="$(cd "$GR/.." && pwd)"
WORK="$(realpath -m "${FF6_WORK:-$GR/work}")"
W="$WORK/cosim"
LOGS="$WORK/logs"
cd "$GR"

usage() {
  [ $# -eq 0 ] || echo "cosim.sh: $*" >&2
  echo "usage: cosim.sh build | gate1|gate2|gate3a|gate3b|gate4a|gate4b|avb|avbram [MAX]" \
       "| route <route.txt> [MAX]" >&2
  exit 2
}
# The command line is checked as a whole before the first side effect.
mode=${1:-}; MAX=; PORT=${COSIM_PORT:-4500}
case $mode in
  build) [ $# -le 1 ] || usage "build takes no argument" ;;
  route)
    # The route path is relative to GR (the cwd here) or absolute.
    RT=${2:-}; MAX=${3:-}
    [ -f "$RT" ] || usage "no route file '$RT'"
    RT=$(realpath "$RT") ;;
  gate1|gate2|gate3a|gate3b|gate4a|gate4b|avb|avbram) MAX=${2:-4000} ;;
  "") usage ;;
  *) usage "unknown mode '$mode'" ;;
esac
[[ $MAX =~ ^[0-9]*$ ]] || usage "MAX is not a number: '$MAX'"
[[ $PORT =~ ^[1-9][0-9]{3,4}$ ]] && [ "$PORT" -le 65534 ] \
  || usage "COSIM_PORT is not a port from 1000 to 65534: '$PORT'"

mkdir -p "$W" "$LOGS"
if [ "$mode" = build ]; then
  # A cache from before the developer builds lacks the purpose, and B would run compiled code there.
  if [ ! -f build-cosim/build.ninja ] ||
     ! grep -q '^SNESRECOMP_BUILD_PURPOSE:[A-Z]*=developer' build-cosim/CMakeCache.txt; then
    cmake -S . -B build-cosim -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo \
      -DCMAKE_PREFIX_PATH=/mingw64 -DCMAKE_C_COMPILER_LAUNCHER=ccache \
      -DSNESRECOMP_BUILD_PURPOSE=developer -DSNES_COSIM=ON > "$LOGS/cosim_a_configure.txt" 2>&1 \
      || { echo "configure FAIL"; tail -20 "$LOGS/cosim_a_configure.txt"; exit 1; }
  fi
  T=$SECONDS
  cmake --build build-cosim > "$LOGS/cosim_a_build.txt" 2>&1 && echo "build OK ($((SECONDS - T)) s)" \
    || { echo "build FAIL"; tail -20 "$LOGS/cosim_a_build.txt"; exit 1; }
  exit 0
fi

python "$(cygpath -m "$GR/tools/ff6/cosim/coord.py")" --check-ports "$PORT" || exit 2
TAG=; [ "$PORT" = 4500 ] || TAG=_p$PORT
# stage <build dir> <dir>: a fresh copy of a co-sim build.
stage() {
  rm -rf "$2"; mkdir -p "$2"
  cp -r "$1/FinalFantasyViSNESRecomp.exe" "$1"/*.dll "$1/assets" "$2/" \
    || { echo "no complete co-sim build in $1 (cosim.sh build)"; exit 2; }
}
ROM=$(cygpath -m "${SNESRECOMP_ROM:-$WS/rom/Final Fantasy III (USA).sfc}")
INI="$W/cosim$TAG.ini"
sed 's/^EnableAudio = 1/EnableAudio = 0/' validation/regress.ini > "$INI"
# A_BUILD=<dir> runs A from another co-sim build (e.g. one with SNESRECOMP_ENABLE_TRACE=ON);
# A2 always comes from build-cosim.
DIR_A=${A_BUILD:-$GR/build-cosim}
if [ -n "$TAG" ]; then stage "$DIR_A" "$W/a$TAG"; DIR_A="$W/a$TAG"; fi
EXE_A=$(cygpath -m "$DIR_A/FinalFantasyViSNESRecomp.exe")
# The coordinator splits these command strings with shlex, so every path in them is quoted.
A="'$EXE_A' --no-launcher --rom '$ROM' --config '$(cygpath -m "$INI")'"
# Second A instance with its own exe directory: two instances in one directory clash on the
# mod state ("mods: plan rejected: cannot write mod state", exit code 1).
A2DIR="$W/a2$TAG"; stage "$GR/build-cosim" "$A2DIR"
A2="'$(cygpath -m "$A2DIR/FinalFantasyViSNESRecomp.exe")' --no-launcher --rom '$ROM' --config '$(cygpath -m "$INI")'"
B=$A2
COORD=(python "$(cygpath -m "$GR/tools/ff6/cosim/coord.py")" "$(cygpath -m "$GR/snesrecomp/tools")" --port "$PORT")
AENV=(--a-env SNES_COSIM_AUDIO=1)
# Extra A-side environment for avb/avbram, e.g. COSIM_A_ENV="SNES_COSIM_ACCURATE_APU=1".
for kv in ${COSIM_A_ENV:-}; do AENV+=(--a-env "$kv"); done
INTERP=SNESRECOMP_PROGRAM_FALLBACK=interpreter
BENV=(--b-env SNES_COSIM_AUDIO=1 --b-env "$INTERP")
for kv in ${COSIM_B_ENV:-}; do BENV+=(--b-env "$kv"); done
AAENV=(--a-env SNES_COSIM_AUDIO=1 --b-env SNES_COSIM_AUDIO=1)
BBENV=("${AAENV[@]}" --a-env "$INTERP" --b-env "$INTERP")
INJ=(--max 200 --inject ram:1000:255 --inject-at 20)
# saves/save.srm is relative to the cwd: every run starts with empty SRAM.
RUN="$W/run_$mode$TAG"; rm -rf "$RUN"; mkdir -p "$RUN"; cd "$RUN"
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
LOG="$LOGS/cosim_$mode$TAG.txt"
# Only a trace build obeys SNESRECOMP_PROGRAM_FALLBACK. Without it B would be a second A, and the
# comparison would pass without having compared anything.
b_interprets() {
  grep -a -q 'developer reference: interpreter' "$LOG" && return 0
  echo "$mode: FATAL, B did not run on the interpreter (no line of its own in $LOG)"; return 1
}
summary() {
  grep -a -e 'injected' -e 'no divergence' -e 'no UNMASKED' -e 'FIRST DIVERGENCE' -e 'that split' \
    -e 'AUDIT-FAIL' -e 'FATAL' -e 'clk/label' -e 'halted at' "$1" | head -8 | cut -c1-200
}

if [ "$mode" = route ]; then
  r=$(basename "$RT" .txt)$TAG
  RC="$W/route_$r.txt"
  LOG1="$LOGS/cosim_route1_$r.txt"; LOG="$LOGS/cosim_route_$r.txt"
  grep -v -E '^[[:space:]]*dump([[:space:]]|$)' "$RT" > "$RC"
  SCR="--script '$(cygpath -m "$RC")'"
  if [ "${ROUTE_REUSE_INPUT:-0}" = 1 ] && [ -s "$LOG1" ]; then
    echo "pass 1 reused (ROUTE_REUSE_INPUT=1)"
  else
    # Pass 1: A and A2 play the script. A exits at the script's quit (or an until timeout), which
    # ends the coordinator with FATAL; a divergence before that means the scripted run is not
    # deterministic.
    "${COORD[@]}" --a-cmd "$A $SCR" --b-cmd "$A2 $SCR" "${AAENV[@]}" --stride 1 --max 1000000 > "$LOG1" 2>&1
  fi
  # The length counts on over a console reset, where the frame of the script line starts again.
  END=$(grep -m1 -E -o 'script quit after [0-9]+ frames|script f=[0-9]+ until [0-9A-F]+ timed out' "$LOG1")
  QF=$(echo "$END" | grep -o -E 'after [0-9]+' | cut -c7-)
  echo "pass 1 (A vs A2): ${END:-no script end} | log=$LOG1"
  summary "$LOG1" | grep -v FATAL
  # An until that timed out ends the host with exit code 3: the route broke there, and a
  # comparison up to that frame would pass a part of the route as the whole.
  if grep -q -E 'script f=[0-9]+ until [0-9A-F]+ timed out' "$LOG1"; then
    echo "route $r: pass 1 FAIL (an until timed out, the route did not reach its quit)"; exit 1
  fi
  if grep -q 'FIRST DIVERGENCE' "$LOG1" || [ -z "$QF" ]; then
    echo "route $r: pass 1 FAIL"; exit 1
  fi
  MAX=${MAX:-$((QF - 2))}
  # Pass 2: compiled code against the interpreter, WRAM with the dead-stack rule of route_cmp.py;
  # live differences up to GRACE checkpoints count as transient.
  cd "$W"; rm -rf "$RUN"; mkdir -p "$RUN"; cd "$RUN"
  python "$(cygpath -m "$GR/tools/ff6/cosim/route_cmp.py")" \
    --port "$PORT" --a-cmd "$A $SCR" --b-cmd "$B $SCR" "${AENV[@]}" "${BENV[@]}" --max "$MAX" \
    --grace "${GRACE:-120}" ${ROUTE_CMP_ARGS:-} > "$LOG" 2>&1
  rc=$?
  b_interprets || rc=2
  echo "route $r (A vs B, $MAX checkpoints) rc=$rc log=$LOG"
  grep -e 'LIVE' -e 'TRANSIENT' -e 'dead stack at' "$LOG" | head -12 | cut -c1-200
  grep -e '^  live:' -e 'cpu:' -e 'halted at' -e 'no live divergence' -e 'live divergence open' \
    -e 'FATAL' "$LOG" | cut -c1-240
  exit $rc
fi

case $mode in
  gate1)  "${COORD[@]}" --a-cmd "$A" --b-cmd "$A2" "${AAENV[@]}" --stride 1 --max "$MAX" ;;
  gate2)  "${COORD[@]}" --a-cmd "$A" --b-cmd "$B" "${BBENV[@]}" --stride 1 --max "$MAX" ;;
  gate3a) "${COORD[@]}" --a-cmd "$A" --b-cmd "$A2" "${AAENV[@]}" --stride 1 "${INJ[@]}" ;;
  gate3b) "${COORD[@]}" --a-cmd "$A" --b-cmd "$B" "${BBENV[@]}" --stride 1 "${INJ[@]}" ;;
  gate4a) "${COORD[@]}" --a-cmd "$A" --b-cmd "$A2" "${AAENV[@]}" --stride 1 --max "$MAX" --audit 25 ;;
  gate4b) "${COORD[@]}" --a-cmd "$A" --b-cmd "$B" "${BBENV[@]}" --stride 1 --max "$MAX" --audit 25 ;;
  avb)    "${COORD[@]}" --a-cmd "$A" --b-cmd "$B" "${AENV[@]}" "${BENV[@]}" --stride 1 --max "$MAX" ${COSIM_ARGS:-} ;;
  avbram) "${COORD[@]}" --a-cmd "$A" --b-cmd "$B" "${AENV[@]}" "${BENV[@]}" --stride 1 --max "$MAX" --compare ram ${COSIM_ARGS:-} ;;
esac > "$LOG" 2>&1
rc=$?
case $mode in gate2|gate3b|gate4b|avb|avbram) b_interprets || rc=2 ;; esac
echo "$mode rc=$rc log=$LOG"
summary "$LOG"
exit $rc
