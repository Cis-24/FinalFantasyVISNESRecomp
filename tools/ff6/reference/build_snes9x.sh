#!/usr/bin/env bash
# Builds the reference core: snes9x with the framework's debug exports (CGRAM, OAM, PPU writes, registers)
# and the SPC RAM and DSP registers for the frontend's audio traces.
# MSYS2 MINGW64, cwd = this repository:
#
#   bash tools/ff6/reference/build_snes9x.sh [--check]     --check: apply the patch only, do not build
#
# Source: https://github.com/libretro/snes9x at fae2fea08f74180759ef540ee94259213f503480, unpacked to SNES9X_SRC
# (default <work>/dl/snes9x-src-fae2fea/src/snes9x-<commit>). Build directory: SNES9X_OUT (default
# <work>/build/snes9x-patched). <work>: FF6_WORK, default work/ in this repository. Copy the resulting libretro/snes9x_libretro.dll to
# ../toolchain/cores/snes9x_debug_libretro.dll, where run_route.sh looks for it.
set -u
GR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
WORK="$(realpath -m "${FF6_WORK:-$GR/work}")"
SRC="${SNES9X_SRC:-$WORK/dl/snes9x-src-fae2fea/src/snes9x-fae2fea08f74180759ef540ee94259213f503480}"
OUT="${SNES9X_OUT:-$WORK/build/snes9x-patched}"
PATCH="$GR/snesrecomp/tools/snesref/patches/snes9x-snesref-debug-exports.patch"
LOGS="$WORK/logs"
CHECK=0
case "${1:-}" in "") ;; --check) CHECK=1 ;; *) echo "build_snes9x.sh: unknown argument: $1" >&2; exit 2 ;; esac
for f in "$SRC/ppu.cpp" "$PATCH"; do [ -f "$f" ] || { echo "build_snes9x.sh: missing $f" >&2; exit 2; }; done
mkdir -p "$LOGS"
if [ ! -f "$OUT/.patched" ]; then
  rm -rf "$OUT"; mkdir -p "$OUT"
  cp -r "$SRC/." "$OUT/"
  cd "$OUT" || exit 2
  # The patch is made for upstream b5cc765. On this source only the context of the include hunks and the encoding of
  # the Makefile hunk do not match; --reject applies the rest, and the sed lines below set those places.
  git apply --reject --verbose --whitespace=nowarn "$PATCH" > "$LOGS/snes9x_patched_apply.log" 2>&1
  sed -i 's|^#include "crosshairs.h"$|&\n#include "snesref_debug.h"|' libretro/libretro.cpp
  sed -i '0,/^#include "display.h"$/s||&\n#include "libretro/snesref_debug.h"|' ppu.cpp
  sed -i '0,/^#include "apu\/apu.h"$/s||&\n#include "libretro/snesref_debug.h"|' dma.cpp
  sed -i 's|^\(\s*\)\$(CORE_DIR)/libretro/libretro.cpp\s*$|\1$(CORE_DIR)/libretro/libretro.cpp \\\n\1$(CORE_DIR)/libretro/snesref_debug.cpp|' libretro/Makefile.common
  sed -i 's|SHARED := -shared -static-libgcc -static-libstdc++ -s -Wl,--version-script=link.T|SHARED := -shared -static -static-libgcc -static-libstdc++ -s -Wl,--version-script=link.T|' libretro/Makefile
  # The SPC RAM (memory id 0x100) and the DSP registers as the SPC reads them (0x101): the frontend's SNESREF_APURAM_TRACE_FILE
  # and SNESREF_DSPREG_TRACE_FILE ask for these ids, which upstream does not know.
  sed -i -e '/^void\* retro_get_memory_data(unsigned type)/{n;s|{|{\n    if (type == 0x100) return SNES::smp.apuram;\n    if (type == 0x101) { static uint8 r[0x80]; for (int i = 0; i < 0x80; i++) r[i] = SNES::dsp.read(i); return r; }|}' \
         -e '/^size_t retro_get_memory_size(unsigned type)/{n;s|{|{\n    if (type == 0x100) return 0x10000;\n    if (type == 0x101) return 0x80;|}' libretro/libretro.cpp
  for p in "snesref_debug.h libretro/libretro.cpp" "snesref_debug.h ppu.cpp" "snesref_debug.h dma.cpp" \
           "snesref_debug.cpp libretro/Makefile.common" "SNESREF_PPUW ppu.cpp" "SNESREF_PPUW dma.cpp" \
           "snesref_on_retro_run libretro/libretro.cpp" "snesref_hdma_init_snapshot dma.cpp" \
           "SNES::smp.apuram libretro/libretro.cpp" "return.0x80; libretro/libretro.cpp" \
           "snesref_dbg libretro/link.T" "shared.-static.-static-libgcc libretro/Makefile"; do
    grep -q -- "${p%% *}" "${p#* }" || { echo "build_snes9x.sh: the patch is incomplete: no ${p%% *} in ${p#* }" >&2; exit 3; }
  done
  echo "patched: $OUT"
  [ $CHECK = 1 ] && exit 0
  touch .patched
fi
[ $CHECK = 1 ] && { echo "already patched: $OUT"; exit 0; }
cd "$OUT" || exit 2
command -v mingw32-make >/dev/null || { echo "build_snes9x.sh: mingw32-make missing" >&2; exit 4; }
mingw32-make -C libretro platform=win CC=gcc CXX=g++ -j"$(nproc)" > "$LOGS/snes9x_patched_build.log" 2>&1 \
  || { tail -5 "$LOGS/snes9x_patched_build.log"; echo "build_snes9x.sh: build failed, log $LOGS/snes9x_patched_build.log" >&2; exit 1; }
ls -la libretro/*.dll
