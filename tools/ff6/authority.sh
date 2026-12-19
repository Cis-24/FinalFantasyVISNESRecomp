#!/usr/bin/env bash
# Disassembly-Authority pipeline (PLAN 3.1): export -> ingest -> emit -> audit -> layout -> short report.
# Run in MSYS2 MINGW64 with cwd = game repo (GR). Needs the ff6 build: bash tools/ff6/build_disasm.sh
# Generated files land in FF6_WORK, default work/ in this repository (never versioned; the authority JSON holds ROM bytes), except two that are tracked
# and hold no ROM bytes: tools/ff6/symbols_import.toml and recomp/disassembly-layout.json, the layout that
# tools/regen.sh reads. The layout is replaced only when its content changes, not for a new exporter checksum alone.
set -euo pipefail
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

GR=$PWD
WS=$(cd .. && pwd)
WORK="$(realpath -m "${FF6_WORK:-$GR/work}")"
ROM=${SNESRECOMP_ROM:-$WS/rom/Final Fantasy III (USA).sfc}
FF6=$WS/ff6
DBG=$FF6/build/en/rom/ff6-en.dbg
IMG=$FF6/build/en/rom/ff6-en.sfc
OUT=$WORK/authority
OVERLAY=$WORK/cfg-overlay
EMIT=$WORK/gen-candidate
AUDIT_GEN=$WORK/gen-audit
SNES=snesrecomp/tools
PY=${PYTHON:-python}

for f in "$DBG" "$IMG" "$ROM"; do [ -f "$f" ] || { echo "authority.sh: missing $f" >&2; exit 1; }; done
mkdir -p "$OUT" "$WORK/logs"
# Reused output dirs are refused by the framework; they live under $WORK only. The old
# export outputs go too, so a failed run cannot leave the numbers of an earlier one.
rm -rf "$OVERLAY" "$EMIT" "$AUDIT_GEN" "$OUT/audit.json" "$OUT/ff6-en.authority.json" \
  "$OUT/export_report.txt" "$OUT/symbols.merged.toml" "$OUT/disassembly-layout.json"

echo "== 1/5 export =="
# Exit 3 means conflicts, which the report lists; any other non-zero status is a failure.
rc=0
"$PY" -I tools/ff6/export_ca65_authority.py --dbg "$DBG" --source-root "$FF6" --rom "$ROM" --assembled-rom "$IMG" \
  --out-authority "$OUT/ff6-en.authority.json" --out-symbols tools/ff6/symbols_import.toml \
  --out-report "$OUT/export_report.txt" --sites tools/ff6/dispatch_sites.toml \
  --overrides tools/ff6/symbols_overrides.toml --out-merged "$OUT/symbols.merged.toml" || rc=$?
case $rc in
  0) ;;
  3) echo "export: conflicts (see $OUT/export_report.txt)" ;;
  *) echo "authority.sh: export failed with exit $rc" >&2; exit 1 ;;
esac
[ -f "$OUT/export_report.txt" ] || { echo "authority.sh: export wrote no report" >&2; exit 1; }

echo "== 2/5 ingest =="
"$PY" "$SNES/ingest_disassembly_authority.py" --rom "$ROM" --authority "$OUT/ff6-en.authority.json" \
  --cfg-dir recomp --out-dir "$OVERLAY" > "$WORK/logs/authority_ingest.log" 2>&1 || { tail -n 20 "$WORK/logs/authority_ingest.log"; exit 1; }

echo "== 3/5 emit (cfg-roots, entry modes) =="
"$PY" "$SNES/v2_emit.py" --rom "$ROM" --cfg-dir "$OVERLAY" --out-dir "$EMIT" --source-root src \
  --cfg-roots --disassembly-entry-modes > "$WORK/logs/authority_emit.log" 2>&1 || { tail -n 20 "$WORK/logs/authority_emit.log"; exit 1; }

echo "== 4/5 audit =="
"$PY" "$SNES/audit_disassembly.py" --rom "$ROM" --authority "$OUT/ff6-en.authority.json" --cfg-dir "$OVERLAY" \
  --source-root src --out-dir "$AUDIT_GEN" --report "$OUT/audit.json" --disassembly-entry-modes \
  > "$WORK/logs/authority_audit.log" 2>&1 || echo "audit exit $? (findings; see report)"
[ -f "$OUT/audit.json" ] || { tail -n 20 "$WORK/logs/authority_audit.log"; exit 1; }

echo "== 5/5 layout =="
"$PY" "$SNES/disassembly_layout.py" --authority "$OUT/ff6-en.authority.json" --out "$OUT/disassembly-layout.json" \
  > "$WORK/logs/authority_layout.log" 2>&1 || { tail -n 20 "$WORK/logs/authority_layout.log"; exit 1; }
"$PY" -I tools/ff6/layout_update.py "$OUT/disassembly-layout.json" recomp/disassembly-layout.json

"$PY" -I tools/ff6/authority_report.py --export "$OUT/export_report.txt" --audit "$OUT/audit.json" \
  --manifest "$EMIT/program_manifest.json" --baseline src/gen/program_manifest.json | head -n 40
