#!/usr/bin/env bash
# Builds the ff6 disassembly and checks it against the reference ROM (MSYS2 MINGW64). Exit 0 = byte-identical.
#
#   bash tools/ff6/build_disasm.sh
#
# Expects https://github.com/everything8215/ff6 next to this repository as ../ff6, at the commits below (with its
# submodule tools/romtools), and the ROM at SNESRECOMP_ROM or ../rom. The output (ff6-en.sfc, .dbg, .map) is the input
# of tools/ff6/authority.sh. Keep ff6/build (it holds the extracted assets), and do not run `make rip`: it updates the
# submodules past the pinned commits. Nothing the build writes belongs into this repository.
# Log: logs/build_disasm.log in FF6_WORK (default work/ in this repository).
set -eu
GR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WS="$(cd "$GR/.." && pwd)"
WORK="$(realpath -m "${FF6_WORK:-$GR/work}")"
ROM="${SNESRECOMP_ROM:-$WS/rom/Final Fantasy III (USA).sfc}"
FF6="$WS/ff6"
OUT="$FF6/build/en/rom/ff6-en.sfc"
LOG="$WORK/logs/build_disasm.log"
EXP_CRC=a27f1c7a
EXP_SHA=0f51b4fca41b7fd509e4b8f9d543151f68efa5e97b08493e4b2a0c06f5d8d5e2
EXP_DISASM=813013276c95
EXP_ROMTOOLS=f023d6b
mkdir -p "$WORK/logs"
fail() { echo "build_disasm.sh: $*" >&2; exit 1; }
export PYTHONUTF8=1 PYTHONPATH=tools/romtools

[ -f "$ROM" ] || fail "ROM missing: $ROM"
read -r sha _ < <(sha256sum "$ROM")
[ "$sha" = "$EXP_SHA" ] || fail "the ROM has another SHA-256"

# 1. Pins
h=$(git -C "$FF6" rev-parse HEAD); [[ "$h" == $EXP_DISASM* ]] || fail "ff6 is at $h, expected $EXP_DISASM"
h=$(git -C "$FF6/tools/romtools" rev-parse HEAD); [[ "$h" == $EXP_ROMTOOLS* ]] || fail "romtools is at $h, expected $EXP_ROMTOOLS"

cd "$FF6"
# 2. Extract the assets only when they are missing
if [ ! -d build/en/assets ] || [ -z "$(ls -A build/en/assets 2>/dev/null)" ]; then
    echo "Extracting assets ..."
    [ -f vanilla/ff3u-1.0.sfc ] || cp "$ROM" vanilla/ff3u-1.0.sfc
    python tools/extract_assets.py >>"$LOG" 2>&1 || fail "extract_assets (see $LOG)"
fi

# 3. Build
make PYTHON=python PYTHONPATH=tools/romtools >"$LOG" 2>&1 || { tail -20 "$LOG"; fail "make"; }

# 4. Compare
[ -f "$OUT" ] || fail "$OUT missing"
for f in build/en/rom/ff6-en.dbg build/en/rom/ff6-en.map; do [ -s "$f" ] || fail "$f missing"; done
crc=$(python -c "import zlib,sys;print('%08x'%zlib.crc32(open(sys.argv[1],'rb').read()))" "$OUT")
[ "$crc" = "$EXP_CRC" ] || fail "CRC32 $crc, expected $EXP_CRC"
cmp "$OUT" "$ROM" || fail "not byte-identical"
echo "OK: byte-identical, CRC32 0x${crc^^}"
