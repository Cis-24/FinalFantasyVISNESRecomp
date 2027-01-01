#!/usr/bin/env bash
# Regression suite (PLAN 5.3). cwd = GR, MSYS2 MINGW64 (WS/tools/msys.ps1).
#
#   bash tools/ff6/regress.sh --quick | --full [--no-regen] [--no-build] [--update]
#
# Steps: tool tests (tools/ff6/tests) -> regen -> build -> per route: run without gamepad and without real-time
# throttle (validation/regress.ini), tripwire search in the log, script events and dump hashes
# against validation/expected/<route>.toml (tools/ff6/regress_check.py), comparison with
# the reference dumps <work>/ref/<rNN> (compare_dumps.py, PPU writes: compare_ppuw.py; only where
# present; which dumps and kinds: validation/reference.toml, tools/ff6/ref_scope.py), miss report,
# SPC RAM after every transfer of the sound program against the ROM (compare_spc.py),
# sound against <work>/ref/<rNN>/audio.wav where present (compare_audio.py, needs numpy).
# A route that loads save states compares the dumps it repeats after a load with the first ones
# (compare_replay.py); it has no reference.
# Before each run tools/ff6/route_check.py checks the route script against the rules of the host
# and the reference oracle; a route with a bad line fails and is not run.
# Output: PASS/FAIL table. Logs: <work>/logs/regress_*, dumps: <work>/regress/<rNN> (replaced by each run).
# <work>: FF6_WORK, default work/ in this repository (git-ignored); "work/..." in the rows means it.
# Needs bash, python, cmake and timeout on PATH and the ROM (SNESRECOMP_ROM, default ../rom).
# Exit 0 only when everything is green (rule: no commit on main while the quick suite is red).
#
#   --quick     quick suite (the routes in QUICK; r09 follows with its phase)
#   --full      all routes in validation/routes
#   --no-regen  do not generate src/gen again
#   --no-build  do not build
#   --update    rewrite the expectations (needs an entry in validation/CHANGELOG.md);
#               only for routes whose tripwire, miss, SPC, audio and save state rows passed, the others
#               are compared
set -uo pipefail

GR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WS="$(cd "$GR/.." && pwd)"
cd "$GR"

QUICK=(r01_boot_title r03_field_walk r04_menu_tour r05_first_battle)
SUITE=""; REGEN=1; BUILD=1; UPDATE=()
while [ $# -gt 0 ]; do
  case "$1" in
    --quick) SUITE=quick ;;
    --full) SUITE=full ;;
    --no-regen) REGEN=0 ;;
    --no-build) BUILD=0 ;;
    --update) UPDATE=(--update) ;;
    -h|--help) sed -n '2,/^set -uo/p' "$0" | sed -n 's/^# \{0,1\}//p'; exit 0 ;;
    *) echo "regress.sh: unknown switch: $1" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$SUITE" ] || { echo "regress.sh: give --quick or --full" >&2; exit 2; }
if [ "$SUITE" = quick ]; then
  ROUTES=("${QUICK[@]}")
else
  ROUTES=(); for f in validation/routes/*.txt; do ROUTES+=("$(basename "$f" .txt)"); done
fi

export SNESRECOMP_ROM="${SNESRECOMP_ROM:-$WS/rom/Final Fantasy III (USA).sfc}"
EXE=build/FinalFantasyViSNESRecomp.exe
CFG="$GR/validation/regress.ini"
WORK="$(realpath -m "${FF6_WORK:-$GR/work}")"
LOGS="$WORK/logs"; RUNS="$WORK/regress"
# Everything the suite needs is checked before it writes anything.
need=(python timeout); [ $BUILD = 0 ] || need+=(cmake)
for t in "${need[@]}"; do
  command -v "$t" > /dev/null || { echo "regress.sh: $t is not on PATH (README, Development)" >&2; exit 2; }
done
[ -f "$SNESRECOMP_ROM" ] || { echo "regress.sh: no ROM at $SNESRECOMP_ROM, set SNESRECOMP_ROM" >&2; exit 2; }
echo "work directory: $WORK"
mkdir -p "$LOGS" "$RUNS"
FAIL=0
PRE=0   # 1 when regen or build failed: then no route runs
row() { printf '%-16s %-16s %-5s %s\n' "$1" "$2" "$3" "$4"; [ "$3" = FAIL ] && FAIL=1; return 0; }
gen_hash() { find src/gen -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16; }

T0=$SECONDS
# The tests of the check and comparison tools (issue #19). A failure makes the suite red and keeps
# --update from rewriting any expectation; the routes still run, their rows are worth reading.
# Their output: work/logs/regress_tests.txt.
TESTS_OK=1
if [ -d tools/ff6/tests ] && python -I -m unittest discover -s tools/ff6/tests -t tools/ff6/tests \
     > "$LOGS/regress_tests.txt" 2>&1; then
  row suite Tests PASS "$((SECONDS - T0)) s, work/logs/regress_tests.txt"
else
  row suite Tests FAIL "work/logs/regress_tests.txt"; TESTS_OK=0
fi
if [ $REGEN = 1 ]; then
  T1=$SECONDS
  if bash tools/regen.sh --rom "$SNESRECOMP_ROM" > "$LOGS/regress_regen.log" 2>&1; then
    row suite Regen PASS "src/gen $(gen_hash), $((SECONDS - T1)) s"
  else
    row suite Regen FAIL "Log work/logs/regress_regen.log"; PRE=1
  fi
fi
if [ $BUILD = 1 ] && [ $PRE = 0 ]; then
  T1=$SECONDS
  if cmake --build build > "$LOGS/regress_build.log" 2>&1; then
    row suite Build PASS "$((SECONDS - T1)) s"
  else
    row suite Build FAIL "Log work/logs/regress_build.log"; PRE=1
  fi
fi
[ $PRE = 0 ] && [ ! -x "$EXE" ] && { row suite Build FAIL "$EXE missing"; PRE=1; }

for r in "${ROUTES[@]}"; do
  [ $PRE = 0 ] || break
  short=${r%%_*}; R="$RUNS/$short"; LOG="$LOGS/regress_$r.log"; MISS="$LOGS/regress_${r}_miss.txt"
  rm -rf "$R"; mkdir -p "$R/spc"
  # The host skips a bad script line, often without a message, and the run stays green while
  # the route does less than it says (issue #25). Such a route is not run at all.
  if python tools/ff6/route_check.py "validation/routes/$r.txt" > "$LOGS/regress_${r}_route.txt" 2>&1; then
    row "$r" Script PASS "route_check clean"
  else
    row "$r" Script FAIL "$(tail -1 "$LOGS/regress_${r}_route.txt"), work/logs/regress_${r}_route.txt"; continue
  fi
  # The sound is written only where the reference has it (tools/ff6/reference/run_route.sh with AUDIO=1).
  audio=""; [ -f "$WORK/ref/$short/audio.wav" ] && audio="$R/audio.s16"
  T1=$SECONDS
  # cwd = run directory: saves/save.srm is relative to the cwd. So every route starts with an
  # empty SRAM; a new game writes into it and would otherwise change the next route.
  ( cd "$R" && SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy SNESRECOMP_DUMP_DIR="$R" \
    SNESRECOMP_COVERAGE_DIR="$R" SNESRECOMP_TIER2_CAPTURE=1 FF6_SPC_DUMP_DIR="$R/spc" FF6_AUDIO_DUMP="$audio" \
    timeout 600 "$GR/$EXE" --no-launcher --rom "$SNESRECOMP_ROM" --config "$CFG" \
      --script "$GR/validation/routes/$r.txt" ) > "$LOG" 2>&1
  rc=$?
  quit=$(grep -o 'exit: script quit after [0-9]* frames' "$LOG" | head -1)
  if [ $rc = 0 ] && [ -n "$quit" ]; then
    row "$r" Run PASS "${quit#exit: }, $((SECONDS - T1)) s"
  else
    row "$r" Run FAIL "rc=$rc, Log work/logs/regress_$r.log"; continue
  fi
  # ok: the tool tests and the tripwire, miss, SPC, audio and save state rows of this route passed. Only then may --update
  # rewrite its expectation; a red run must not leave new hashes behind that look like a normal update.
  ok=$TESTS_OK
  # dispatch-oob: a dispatch value missing from a generated switch (always on,
  # snesrecomp patch 0009); unresolved-abandon: an unresolved transfer whose handler
  # was skipped. Both print one line per site on its first hit. `script: ` lines other than
  # `script: loaded` are the host's messages for a script line it did not run as written
  # (unknown command or button, bad until or turbo line, missing file).
  trip=$(grep -ciE 'tripwire|stack_drift|offrails|off-rails|\[dispatch-oob\]|\[unresolved-abandon\]|script: (unknown|bad |expected|cannot)' "$LOG")
  [ "$trip" = 0 ] && row "$r" Tripwires PASS "0 messages" || { row "$r" Tripwires FAIL "$trip messages in the log"; ok=0; }

  # The run writes its coverage capture to $R/finalfantasyvi (SNESRECOMP_COVERAGE_DIR). Without
  # one the row fails: the miss report must never describe another session.
  caps=("$R"/finalfantasyvi/*_s[0-9]*.json)
  if [ -f "${caps[0]}" ]; then
    cp "$R"/finalfantasyvi/*.json* "$R"/
    python tools/ff6/miss_report.py "$R" --top 40 --log "$LOG" > "$MISS" 2>&1
    mrc=$?
    # Exit 0 means no ROM miss and no skipped dispatch; the counts are in $R/miss_counts.json.
    [ $mrc = 0 ] && row "$r" "Miss report" PASS "no ROM miss, no skipped dispatch" \
                 || { row "$r" "Miss report" FAIL "rc=$mrc, work/logs/regress_${r}_miss.txt"; ok=0; }
  else
    echo "regress.sh: the run wrote no coverage capture to $R/finalfantasyvi" > "$MISS"
    row "$r" "Miss report" FAIL "no coverage capture written by the run"; ok=0
  fi

  # Every route starts with InitSound, so every run has transfers. The reference part only where
  # tools/ff6/reference/run_route.sh wrote SPC images (SPC=1).
  spcref=(); compgen -G "$WORK/ref/$short/*.spc.bin" > /dev/null && spcref=(--ref "$WORK/ref/$short")
  if python tools/ff6/compare_spc.py check "$R" "${spcref[@]}" > "$LOGS/regress_${r}_spc.txt" 2>&1; then
    row "$r" "SPC RAM" PASS "$(tail -1 "$LOGS/regress_${r}_spc.txt" | tr -d '\r')"
  else
    row "$r" "SPC RAM" FAIL "work/logs/regress_${r}_spc.txt"; ok=0
  fi

  if [ -n "$audio" ]; then
    if python tools/ff6/compare_audio.py "$R" "$WORK/ref/$short" > "$LOGS/regress_${r}_audio.txt" 2>&1; then
      row "$r" Audio PASS "$(tail -1 "$LOGS/regress_${r}_audio.txt" | tr -d '\r')"
    else
      row "$r" Audio FAIL "work/logs/regress_${r}_audio.txt"; ok=0
    fi
  fi

  if grep -qE '^[[:space:]]*loadstate' "validation/routes/$r.txt"; then
    if python tools/ff6/compare_replay.py "$R" > "$LOGS/regress_${r}_replay.txt" 2>&1; then
      row "$r" "Save states" PASS "$(tail -1 "$LOGS/regress_${r}_replay.txt" | tr -d '\r')"
    else
      row "$r" "Save states" FAIL "work/logs/regress_${r}_replay.txt"; ok=0
    fi
  fi

  upd=()
  if [ ${#UPDATE[@]} -gt 0 ]; then
    if [ $ok = 1 ]; then upd=("${UPDATE[@]}")
    else row "$r" Expectation SKIP "not rewritten: tool tests, tripwire, miss, SPC, audio or save state row failed, compared instead"; fi
  fi
  python tools/ff6/regress_check.py "$r" "$R" "$LOG" "$R/miss_counts.json" "${upd[@]}" > "$LOGS/regress_${r}_check.txt"
  crc=$?
  cat "$LOGS/regress_${r}_check.txt"; [ $crc = 0 ] || FAIL=1

  REF="$WORK/ref/$short"
  # Reference scope (validation/reference.toml, tools/ff6/ref_scope.py): a route without an entry
  # compares every dump the reference has, with every kind; a scoped route only the dumps and kinds
  # its entry names, and a dump or kind the entry names must then be in the reference.
  unset SCOPE; declare -A SCOPE=(); scoped=0; nscope=0
  if [ -d "$REF" ]; then
    # tr: the Windows Python of MINGW64 ends its lines with CR LF, which `read` would keep.
    if python tools/ff6/ref_scope.py "$r" 2>&1 | tr -d '\r' > "$LOGS/regress_${r}_scope.txt"; then
      while read -r k a b c; do
        case "$k" in mode) [ "$a" = scoped ] && scoped=1 ;; tag) SCOPE[$a]="$b $c" ;; esac
      done < "$LOGS/regress_${r}_scope.txt"
    else
      row "$r" "Reference scope" FAIL "$(tail -1 "$LOGS/regress_${r}_scope.txt")"; REF=""
    fi
  fi
  if [ -n "$REF" ] && [ -d "$REF" ]; then
    for w in "$R"/*.wram.bin; do
      tag=$(basename "$w" .wram.bin)
      kinds=(); ppuw=1
      if [ $scoped = 1 ]; then
        [ -n "${SCOPE[$tag]+x}" ] || { nscope=$((nscope + 1)); continue; }
        read -r k ppuw <<< "${SCOPE[$tag]}"; kinds=(--kinds "$k")
      elif [ ! -f "$REF/$tag.wram.bin" ]; then
        row "$r" "Reference $tag" SKIP "no reference dumps"; continue
      fi
      out="$LOGS/regress_${r}_ref_$tag.txt"
      if python tools/ff6/compare_dumps.py "$REF" "$R" "$tag" --route "$short" "${kinds[@]}" > "$out" 2>&1; then
        row "$r" "Reference $tag" PASS "$(grep -E '^(wram|vram|cgram|oam|sram|fb):' "$out" | grep -v 'not compared' | cut -d' ' -f1-2 | tr '\n' ' ')"
      else
        row "$r" "Reference $tag" FAIL "work/logs/regress_${r}_ref_$tag.txt"
      fi
      [ "$ppuw" = 1 ] || continue
      if [ ! -f "$REF/$tag.ppuw.tsv" ]; then
        [ $scoped = 1 ] && row "$r" "PPU writes $tag" FAIL "reference scope names it, $REF/$tag.ppuw.tsv missing"
        continue
      fi
      out="$LOGS/regress_${r}_ppuw_$tag.txt"
      if python tools/ff6/compare_ppuw.py "$REF" "$R" "$tag" --route "$short" > "$out" 2>&1; then
        row "$r" "PPU writes $tag" PASS "$(grep -cE 'INFO' "$out") INFO, work/logs/regress_${r}_ppuw_$tag.txt"
      else
        row "$r" "PPU writes $tag" FAIL "work/logs/regress_${r}_ppuw_$tag.txt"
      fi
    done
    [ $nscope = 0 ] || row "$r" Reference SKIP "$nscope dumps outside the reference scope, validation/reference.toml"
  elif [ -z "$REF" ]; then
    :  # the scope row above failed; nothing is compared
  else
    row "$r" Reference SKIP "work/ref/$short missing"
  fi
done

[ $FAIL = 0 ] && row suite "$SUITE" PASS "$((SECONDS - T0)) s" || row suite "$SUITE" FAIL "$((SECONDS - T0)) s"
exit $FAIL
