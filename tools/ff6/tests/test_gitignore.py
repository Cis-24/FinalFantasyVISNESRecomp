"""Tests for .gitignore: no file that a run or a tool derives from the ROM can be added by accident
(issue #48). Needs git and a checkout."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

GR = Path(__file__).resolve().parents[3]
DUMP = GR / "snesrecomp" / "runner" / "src" / "state_dump.c"
FRONTEND = GR / "snesrecomp" / "tools" / "snesref" / "frontend.cpp"

# Names as their writers form them, in the root and below a directory.
WRITTEN = """
game.sfc game.smc game.srm save.srm.bak quick.sav save1.sav resume.sav route.sav
frame_000001.bmp frame_000001.raw frame_000001_256x224.raw f000001.raw present_000001.ppm presents.csv
frame_000001.json frame_000001_ppu.json frame_000001_vram.bin frame_000001_cgram.bin frame_000001_wram.bin
menu-main-1.bmp debug_screenshot.bmp screenshot_20261219_120000.bmp mmx_state_1.bin
title.raster.json trace-001.csv wramwatch.log writewatch.log writewatch16.log net_diag.jsonl
snesref_audio.wav snesref_trace.jsonl tier2_a_b_001.json crash_minidump_1.dmp crash_report_1.json
finalfantasyvi_1797709529_p26212_s1.json finalfantasyvi_1797709529_p26212_s1.jsonl
ff6-en.authority.json
""".split()


def git(*args, text=""):
    # Bytes: text mode would send CR LF on Windows, and git would take the CR as part of a name.
    r = subprocess.run(["git", "-C", str(GR), *args], input=text.encode(), capture_output=True)
    r.stdout, r.stderr = r.stdout.decode().replace("\r\n", "\n"), r.stderr.decode()
    return r


@unittest.skipUnless(shutil.which("git") and (GR / ".git").exists(), "needs git and a checkout")
class GitignoreTest(unittest.TestCase):
    def not_ignored(self, names):
        # --no-index: the rules alone decide, not what is tracked.
        r = git("check-ignore", "--no-index", "--stdin", text="\n".join(names) + "\n")
        self.assertIn(r.returncode, (0, 1), r.stderr)
        return sorted(set(names) - set(r.stdout.split("\n")))

    def both(self, names):
        return [d + n for n in names for d in ("", "some/dir/")]

    def test_files_written_by_a_run(self):
        self.assertEqual(self.not_ignored(self.both(WRITTEN)), [])

    @unittest.skipUnless(DUMP.exists() and FRONTEND.exists(), "needs the snesrecomp submodule")
    def test_text_files_have_lf_in_every_clone(self):
        """Issue #36: .gitattributes decides the line ends, not core.autocrlf of the clone."""
        out = subprocess.run(["git", "ls-files", "--eol"], cwd=GR, capture_output=True, text=True, check=True).stdout
        rows = [line.split("\t")[0].split() + [line.split("\t")[1]] for line in out.splitlines()]
        rows = [r for r in rows if r[0] != "i/"]                       # submodules
        self.assertEqual([r[-1] for r in rows if r[0] in ("i/crlf", "i/mixed")], [])
        self.assertEqual([r[-1] for r in rows if "eol=lf" not in r], [])

    def test_every_dump_kind_of_the_framework(self):
        kinds = re.findall(r'"\.((?:\w+\.)+(?:bin|tsv|json|bmp|bgrx))"', DUMP.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(kinds), 12, kinds)       # the pattern still finds the writers
        more = re.findall(r'"((?:wram|vram|sram|cgram|oam|fb|regs|info|ppuw)\.\w+)"', FRONTEND.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(more), 8, more)
        self.assertEqual(self.not_ignored(self.both("title." + k for k in {*kinds, *more})), [])

    def test_generated_code_and_scratch(self):
        self.assertEqual(self.not_ignored(["src/gen/bank_c0.c", "recomp/funcs.h", "recomp/coverage/a.json",
                                           "recomp/generate.toml", "work/a.txt", "saves/save.srm", "build/a.txt",
                                           "build-cosim/a.txt"]), [])

    def test_no_tracked_file_matches_a_rule(self):
        r = git("ls-files", "-ci", "--exclude-standard")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


if __name__ == "__main__":
    unittest.main()
