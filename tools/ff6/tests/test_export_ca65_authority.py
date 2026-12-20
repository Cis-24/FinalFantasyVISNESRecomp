"""Tests for export_ca65_authority against a tiny synthetic ca65 build."""
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export_ca65_authority as ex

# C0:0000  lda #$12 (A9 12)   rep #$30 stops prefix; ldx #$1234 (A2 34 12); rts (60);
# C0:0006  .word $0102 (table after rts -> data); C0:0008 nop (EA); C0:0009 .byte $2C
# (data directly after fall-through nop -> unknown); C0:000A lda #$00 (A9 00)
ROM = bytes.fromhex("A912A2341260" "0201" "EA" "2C" "A900")
SRC = """.proc Start
        lda #$12
        ldx #$1234
        rts
.endproc
Tbl:    .word $0102
Nop:    nop
        .byte $2C
        lda #$00
"""
DBG = "\n".join([
    "version\tmajor=2,minor=0",
    'file\tid=0,name="src/t.asm",size=1,mtime=0x0,mod=0',
    'mod\tid=0,name="t.o",file=0',
    'seg\tid=0,name="CODE",start=0x000000,size=0x0000,addrsize=absolute,type=rw',
    'seg\tid=1,name="test_code",start=0xC00000,size=0x000B,addrsize=absolute,type=ro,oname="x.sfc",ooffs=0',
    "span\tid=0,seg=1,start=0,size=2",
    "span\tid=1,seg=1,start=2,size=3",
    "span\tid=2,seg=1,start=5,size=1",
    "span\tid=3,seg=1,start=6,size=2,type=2",
    "span\tid=4,seg=1,start=8,size=1",
    "span\tid=5,seg=1,start=9,size=1,type=1",
    "span\tid=6,seg=1,start=10,size=2",
    "line\tid=0,file=0,line=2,span=0",
    "line\tid=1,file=0,line=3,span=1",
    "line\tid=2,file=0,line=4,span=2",
    "line\tid=3,file=0,line=6,span=3",
    "line\tid=4,file=0,line=7,span=4",
    "line\tid=5,file=0,line=8,span=5",
    "line\tid=6,file=0,line=9,span=6",
    'scope\tid=0,name="",mod=0',
    'scope\tid=1,name="Start",mod=0,type=scope,parent=0,size=6,span=2+1+0',
    'sym\tid=0,name="Start",addrsize=absolute,scope=0,val=0xC00000,seg=1,type=lab',
    'sym\tid=1,name="@0006",addrsize=absolute,scope=0,val=0xC00006,seg=1,type=lab',
]) + "\n"


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "src").mkdir()
        (self.tmp / "src/t.asm").write_text(SRC)
        (self.tmp / "t.dbg").write_text(DBG)
        (self.tmp / "t.sfc").write_bytes(ROM)

    def run_export(self, assembled=None, **kw):
        out = self.tmp / "out"
        asm = self.tmp / "t.sfc"
        if assembled is not None:
            asm = self.tmp / "other.sfc"
            asm.write_bytes(assembled)
        return ex.export(self.tmp / "t.dbg", self.tmp, self.tmp / "t.sfc", asm, out / "a.json",
                         out / "s.toml", out / "r.txt", **kw)

    def write_overrides(self, text):
        p = self.tmp / "overrides.toml"
        p.write_text(text)
        return p

    def cli(self, *extra):
        out = self.tmp / "out"
        args = ["--dbg", self.tmp / "t.dbg", "--source-root", self.tmp, "--rom", self.tmp / "t.sfc",
                "--assembled-rom", self.tmp / "t.sfc", "--out-authority", out / "a.json",
                "--out-symbols", out / "s.toml", "--out-report", out / "r.txt", *extra]
        return subprocess.run([sys.executable, "-I", ex.__file__, *map(str, args)],
                              capture_output=True, text=True)

    def test_classification(self):
        auth, rep = self.run_export()
        self.assertEqual([i["pc24"] for i in auth["instructions"]], ["0xC00000", "0xC00002", "0xC00005", "0xC00008", "0xC0000A"])
        self.assertEqual(auth["instructions"][1]["bytes"], "a23412")
        self.assertEqual(auth["data_regions"], [dict(start_pc24="0xC00006", end_pc24="0xC00008")])
        self.assertEqual([u[0] for u in rep["unknown"]], [0xC00009])      # BIT-skip trick stays unknown
        self.assertEqual(rep["conflicts"], [])

    def test_entries_need_both_widths(self):
        auth, _ = self.run_export()
        self.assertEqual(auth["entries"], [dict(pc24="0xC00000", m=1, x=0)])

    def test_symbols_and_label_check(self):
        self.run_export()
        toml = (self.tmp / "out/s.toml").read_text()
        self.assertIn('name = "Start"', toml)
        self.assertIn('addr = "0000"', toml)
        self.assertIn("mismatches 0", (self.tmp / "out/r.txt").read_text())

    def test_image_mismatch_refused(self):
        with self.assertRaises(SystemExit):
            self.run_export(assembled=ROM[:-1] + b"\x01")

    def test_length_conflict_reported(self):
        (self.tmp / "t.dbg").write_text(DBG.replace("span\tid=0,seg=1,start=0,size=2", "span\tid=0,seg=1,start=0,size=4"))
        _, rep = self.run_export()
        self.assertTrue(any("length 4" in c for c in rep["conflicts"]))

    def report(self):
        summary, _, detail = (self.tmp / "out/r.txt").read_text().partition("\n\n")
        return summary.splitlines(), detail.splitlines()

    def test_a_complete_export_skips_nothing(self):
        self.run_export()
        summary, detail = self.report()
        self.assertIn("skipped spans 0 containers, 0 empty or beyond the ROM (of 7)", summary)
        self.assertIn("uncovered bytes 0 in 0 of 1 segments, 0 in code segments", summary)
        self.assertIn("table counts unlike the source 0", summary)
        self.assertFalse([d for d in detail if d.startswith(("uncovered", "count"))])

    def test_skipped_spans_and_uncovered_bytes_are_counted(self):
        # Span 4 (the nop at C0:0008) is gone, span 7 wraps spans 0 and 1, span 8 lies behind
        # the ROM. pics_lz reads bytes the spans of test_code describe; far_code has no span at all.
        (self.tmp / "t.dbg").write_text(DBG.replace("span\tid=4,seg=1,start=8,size=1\n", "")
                                        + "span\tid=7,seg=1,start=0,size=5\nspan\tid=8,seg=1,start=12,size=9\n"
                                        + 'seg\tid=2,name="pics_lz",start=0xC10000,size=0x0004,type=ro,ooffs=2\n'
                                        + 'seg\tid=3,name="far_code",start=0xC20000,size=0x0003,type=ro,ooffs=12\n')
        _, rep = self.run_export()
        self.assertEqual((rep["containers"], rep["skipped"]), (1, 1))
        summary, detail = self.report()
        self.assertIn("skipped spans 1 containers, 1 empty or beyond the ROM (of 8)", summary)
        self.assertIn("uncovered bytes 4 in 2 of 3 segments, 4 in code segments", summary)
        self.assertEqual([d for d in detail if d.startswith("uncovered")],
                         ["uncovered: test_code 1 of 11 bytes, first C00008",
                          "uncovered: far_code 3 of 3 bytes, first C20000"])

    def test_overrides_stay_out_of_import(self):
        # --out-symbols is the tracked import file: overrides must not leak into it, or
        # removing an override would no longer remove the entry from recomp/symbols.toml.
        ov = self.write_overrides('[[func]]\nname = "StartRenamed"\naddr = "0000"\nbank = 0xc0\n'
                                  'emit = true\nentry_m = 1\nentry_x = 0\nnote = "hand entry"\n\n'
                                  '[[func]]\nname = "Sub_C01234"\naddr = "1234"\nbank = 0xc0\nemit = false\n')
        out = self.tmp / "out"
        self.run_export(overrides=ov, out_merged=out / "m.toml")
        imp = tomllib.loads((out / "s.toml").read_text())["func"]
        self.assertEqual(imp, [dict(name="Start", addr="0000", bank=0xC0, emit=False)])
        merged = {(f["bank"], f["addr"]): f for f in tomllib.loads((out / "m.toml").read_text())["func"]}
        self.assertEqual(merged[(0xC0, "0000")], dict(name="StartRenamed", addr="0000", bank=0xC0, emit=True,
                                                      entry_m=1, entry_x=0, note="hand entry"))
        self.assertEqual(merged[(0xC0, "1234")]["name"], "Sub_C01234")
        self.assertEqual(len(merged), 2)

    def test_merged_takes_override_without_emit(self):
        ov = self.write_overrides('[[func]]\nname = "Sub_C01234"\naddr = "1234"\nbank = 0xc0\nnote = "x"\n')
        out = self.tmp / "out"
        self.run_export(overrides=ov, out_merged=out / "m.toml")
        merged = tomllib.loads((out / "m.toml").read_text())["func"]
        self.assertEqual(merged[1], dict(name="Sub_C01234", addr="1234", bank=0xC0, note="x"))
        self.assertEqual([f["name"] for f in tomllib.loads((out / "s.toml").read_text())["func"]], ["Start"])

    def test_symbol_files_use_lf(self):
        ov = self.write_overrides('[[func]]\nname = "Sub_C01234"\naddr = "1234"\nbank = 0xc0\nemit = false\n')
        out = self.tmp / "out"
        self.run_export(overrides=ov, out_merged=out / "m.toml")
        for name in ("s.toml", "m.toml"):
            self.assertNotIn(b"\r\n", (out / name).read_bytes(), name)

    def test_failed_export_writes_nothing(self):
        # A failure while the outputs are built must not leave a fresh authority next to
        # an old report: nothing is written until every output exists in memory.
        with mock.patch.object(ex, "toml_funcs", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.run_export()
        self.assertFalse((self.tmp / "out/a.json").exists())
        self.assertFalse((self.tmp / "out/r.txt").exists())

    def test_exit_codes(self):
        # 0 clean, CONFLICT_EXIT for conflicts; a crash exits 1 and must not look like either.
        self.assertEqual(self.cli().returncode, 0)
        (self.tmp / "t.dbg").write_text(DBG.replace("span\tid=0,seg=1,start=0,size=2", "span\tid=0,seg=1,start=0,size=4"))
        self.assertEqual(ex.CONFLICT_EXIT, 3)
        self.assertEqual(self.cli().returncode, ex.CONFLICT_EXIT)
        (self.tmp / "t.dbg").write_text(DBG)
        for p in (self.tmp / "out").iterdir():
            p.unlink()
        bad = self.write_overrides('[[func]]\nname = "NoBank"\naddr = "1234"\n')
        r = self.cli("--overrides", bad)
        self.assertNotIn(r.returncode, (0, ex.CONFLICT_EXIT), r.stderr)
        self.assertEqual(list((self.tmp / "out").iterdir()), [])

    def test_macro_aliases(self):
        # The bitmask and position macros of the ff6 sources: a wrapper takes the operation as
        # its first parameter, aliases fix it, clrflg is all code. ldaflg at C2/4600 (the
        # wound handler of SetStatusTbl) was unclassified before, so the dispatch dropped it.
        common = self.tmp / "src/common"
        common.mkdir(parents=True)
        (common / "bitmask.inc").write_text("""
.mac make_bitmask prefix, base_val, namespace, b1, b2
        @val .set 0
        prefix @val | base_val
.endmac
.mac opflg op, namespace, flags
        make_bitmask op, 0, namespace, flags
.endmac
.define ldaflg opflg lda #,
.define peaflg opflg pea,
.mac clrflg namespace, flags
        .if .asize = 8
                opflg and #$ff^, namespace, {flags}
        .else
                opflg and #$ffff^, namespace, {flags}
        .endif
.endmac
.define inx2 op_n inx, 2
""")
        (self.tmp / "src/menu").mkdir()
        (self.tmp / "src/menu/menu.mac").write_text("""
.mac op_pos op, screen, xy_pos
        _op_pos op, screen, xy_pos
.endmac
.define ldx_pos op_pos ldx #,
.define bg_pos op_pos .addr,
.mac window_pos screen, xy_pos
        bg_pos screen, xy_pos
        .byte 1, 2
.endmac
""")
        ex.load_op_aliases(self.tmp)
        for text in ("@4600:  ldaflg  STATUS12, {PETRIFY, CONDEMNED}", "peaflg STATUS12, {POISON}",
                     "clrflg STATUS34, {RERAISE}", "@9435:  ldx_pos BG3A, {9, 11}",
                     "opflg lda #, NS, {A}", "inx2", "lda #$12"):
            self.assertEqual(ex.text_kind(text), "code", text)
        self.assertEqual(ex.text_kind("bg_pos BG1A, {1, 2}"), "data")
        self.assertEqual(ex.text_kind("window_pos BG1A, {1, 2}"), "data")
        self.assertEqual(ex.text_kind("make_bitmask op, 0, namespace, flags"), "other")
        self.assertEqual(ex.text_kind("Tbl:    .word $0102"), "data")

    def test_opcode_table(self):
        for op, n in {0xA9: "M", 0xA2: "X", 0x22: "4", 0x60: "1", 0xD0: "2", 0x82: "3", 0xBF: "4"}.items():
            self.assertEqual(ex.OPLEN[op], n)
        self.assertTrue(ex.instruction_size_ok(0xA9, 3) and not ex.instruction_size_ok(0xA9, 4))


if __name__ == "__main__":
    unittest.main()
