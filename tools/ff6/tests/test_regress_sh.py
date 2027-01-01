"""Tests for regress.sh: the per-route decisions around the miss report and --update, the tool
tests it runs first (issue #19), and the arguments it gives the comparison tools.

regress.sh runs in a copy of the repository layout where the game, miss_report.py and
regress_check.py are stand-ins; no ROM, build or reference is needed. Needs bash (MSYS2 or
Git Bash) on PATH.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]

GAME = """#!/usr/bin/env bash
[ "${FAKE_TRIP:-0}" = 1 ] && echo '[dispatch-oob] first hit site=$C00000 value=$000000 frame=1'
[ "${FAKE_SCRIPT_MSG:-0}" = 1 ] && echo "script: unknown command 'pres'"
echo "script: loaded 1 entries from 'route.txt'"
echo ran >> "$FAKE_CALLS.game"
: > "$FF6_SPC_DUMP_DIR/told"
[ -z "$FF6_AUDIO_DUMP" ] || : > "$FF6_AUDIO_DUMP"
for t in ${FAKE_DUMPS:-}; do printf x > "$SNESRECOMP_DUMP_DIR/$t.wram.bin"; done
if [ "${FAKE_CAPTURE:-1}" = 1 ]; then
  mkdir -p "$SNESRECOMP_COVERAGE_DIR/finalfantasyvi"
  echo '{}' > "$SNESRECOMP_COVERAGE_DIR/finalfantasyvi/route_s1.json"
fi
echo 'exit: script quit after 5 frames'
"""
MISS = """import sys
print("Discoveries: 0 (ROM-Misses 0, ROM-Allowlist 0, WRAM-Allowlist 0)")
sys.exit(int(__import__("os").environ.get("FAKE_MISS_RC", "0")))
"""
CHECK = """import os, sys
with open(os.environ["FAKE_CALLS"], "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
print(f"{sys.argv[1]:<16} Events           PASS")
"""

# compare_spc.py: the run directory must have a place for the images, and the game must be told.
SPC = """import os, sys
with open(os.environ["FAKE_CALLS"] + ".spc", "a") as f:
    f.write(" ".join(sys.argv[1:2] + sys.argv[3:]) + "\\n")
print("spc: 1 transfers" if os.path.exists(os.path.join(sys.argv[2], "spc", "told")) else "no image")
sys.exit(int(os.environ.get("FAKE_SPC_RC", "0")))
"""
# compare_audio.py: the game must have been told to write the sound.
AUDIO = """import os, sys
print("audio: 1 parts" if os.path.exists(os.path.join(sys.argv[1], "audio.s16")) else "no sound")
sys.exit(int(os.environ.get("FAKE_AUDIO_RC", "0")))
"""
# compare_replay.py: the run directory must hold the dumps of the run.
REPLAY = """import os, sys
n = sum("__" in f for f in os.listdir(sys.argv[1]))
print(f"replay: {n} of {n} repeated dumps equal")
sys.exit(int(os.environ.get("FAKE_REPLAY_RC", "0")))
"""
# compare_dumps.py and compare_ppuw.py: record the call, pass.
COMPARE = """import os, sys
with open(os.environ["FAKE_CALLS"] + ".cmp", "a") as f:
    f.write(os.path.basename(sys.argv[0]) + " " + " ".join(sys.argv[3:]) + "\\n")
print("fb: 0 pixels differ")
"""
PASSING_TEST = """import unittest


class T(unittest.TestCase):
    def test_ok(self):
        pass
"""
SCOPE = """[routes.r01_test]
kinds = ["vram", "fb"]
tags = ["a"]
ppuw = []
reason = "test"
[routes.r01_test.skip]
b = "differs"
"""


def find_bash():
    bash = shutil.which("bash")
    # C:\\Windows\\System32\\bash.exe is WSL, which does not see this layout.
    if not bash or "system32" in bash.lower():
        return None
    return bash


@unittest.skipUnless(find_bash(), "needs bash from MSYS2 or Git Bash")
class RegressShTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        ws = Path(self._tmp.name)
        self.gr = ws / "gr"
        (self.gr / "tools" / "ff6").mkdir(parents=True)
        (self.gr / "build").mkdir()
        (self.gr / "validation" / "routes").mkdir(parents=True)
        shutil.copy(TOOLS / "regress.sh", self.gr / "tools" / "ff6" / "regress.sh")
        shutil.copy(TOOLS / "route_check.py", self.gr / "tools" / "ff6" / "route_check.py")
        (self.gr / "tools" / "ff6" / "miss_report.py").write_text(MISS)
        (self.gr / "tools" / "ff6" / "regress_check.py").write_text(CHECK)
        (self.gr / "tools" / "ff6" / "compare_spc.py").write_text(SPC)
        (self.gr / "tools" / "ff6" / "compare_audio.py").write_text(AUDIO)
        (self.gr / "tools" / "ff6" / "compare_replay.py").write_text(REPLAY)
        game = self.gr / "build" / "FinalFantasyViSNESRecomp.exe"
        game.write_text(GAME, newline="\n")
        game.chmod(0o755)
        (self.gr / "validation" / "routes" / "r01_test.txt").write_text("quit\n")
        (self.gr / "tools" / "ff6" / "tests").mkdir()
        (self.gr / "tools" / "ff6" / "tests" / "test_ok.py").write_text(PASSING_TEST)
        (self.gr / "rom.sfc").write_bytes(b"")
        self.work = ws / "work"
        self.calls = ws / "calls.txt"

    def tearDown(self):
        self._tmp.cleanup()

    def run_suite(self, **fake):
        env = dict(os.environ, FAKE_CALLS=str(self.calls), SNESRECOMP_ROM="rom.sfc",
                   FF6_WORK=str(self.work))
        env.update((k, str(v)) for k, v in fake.items())
        r = subprocess.run([find_bash(), "tools/ff6/regress.sh", "--full", "--no-regen", "--no-build",
                            "--update"], cwd=self.gr, env=env, capture_output=True, text=True)
        calls = self.calls.read_text().splitlines() if self.calls.exists() else []
        return r.returncode, r.stdout + r.stderr, calls

    def game_ran(self):
        return Path(str(self.calls) + ".game").exists()

    def with_reference(self, scope):
        """Two dumps a and b, a reference for both, the comparison tools as stand-ins."""
        (self.gr / "validation" / "routes" / "r01_test.txt").write_text("dump a\ndump b\nquit\n")
        shutil.copy(TOOLS / "ref_scope.py", self.gr / "tools" / "ff6" / "ref_scope.py")
        for tool in ("compare_dumps.py", "compare_ppuw.py"):
            (self.gr / "tools" / "ff6" / tool).write_text(COMPARE)
        ref = self.gr.parent / "work" / "ref" / "r01"
        ref.mkdir(parents=True)
        for t in ("a", "b"):
            (ref / f"{t}.wram.bin").write_bytes(b"x")
        if scope is not None:
            (self.gr / "validation" / "reference.toml").write_text(scope)
        return ref

    def compared(self):
        p = Path(str(self.calls) + ".cmp")
        return p.read_text().splitlines() if p.exists() else []

    def test_the_default_work_directory_is_in_the_repository(self):
        """Issue #7: without FF6_WORK nothing is written beside the repository."""
        before = sorted(p.name for p in self.gr.parent.iterdir())
        rc, out, _ = self.run_suite(FF6_WORK="")
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.gr / "work" / "logs" / "regress_r01_test.log").exists(), out)
        self.assertIn("/gr/work", out)
        new = [p.name for p in self.gr.parent.iterdir() if p.name not in before]
        self.assertEqual([n for n in new if not n.startswith("calls.txt")], [])

    def test_a_work_directory_with_a_space(self):
        self.work = self.gr.parent / "my work"
        rc, out, calls = self.run_suite()
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.work / "regress" / "r01").is_dir())
        self.assertEqual(len(calls), 1)

    def test_a_missing_rom_stops_before_anything_is_written(self):
        rc, out, calls = self.run_suite(SNESRECOMP_ROM="nowhere.sfc")
        self.assertEqual(rc, 2, out)
        self.assertIn("set SNESRECOMP_ROM", out)
        self.assertFalse(self.work.exists())

    def test_green_route_is_updated(self):
        rc, out, calls = self.run_suite()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"suite\s+Tests\s+PASS")
        self.assertEqual(len(calls), 1, out)
        self.assertTrue(calls[0].endswith("--update"), calls)
        # Issue #35: regress_check.py reads the counts file of miss_report.py, not its text.
        self.assertTrue(calls[0].split()[-2].endswith("/r01/miss_counts.json"), calls)

    def test_a_failing_tool_test_fails_the_suite_and_the_routes_still_run(self):
        (self.gr / "tools" / "ff6" / "tests" / "test_bad.py").write_text(
            PASSING_TEST.replace("pass", "self.fail('decision changed')"))
        rc, out, calls = self.run_suite()
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"suite\s+Tests\s+FAIL\s+work/logs/regress_tests.txt")
        self.assertTrue(self.game_ran(), out)
        self.assertNotIn("--update", calls[0])
        self.assertIn("decision changed", (self.gr.parent / "work" / "logs" / "regress_tests.txt").read_text())

    def test_run_without_capture_fails_and_is_not_updated(self):
        rc, out, calls = self.run_suite(FAKE_CAPTURE=0)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Miss report\s+FAIL\s+no coverage capture")
        self.assertNotIn("--update", calls[0])

    def test_the_spc_images_are_checked(self):
        rc, out, _ = self.run_suite()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"SPC RAM\s+PASS\s+spc: 1 transfers")
        self.assertEqual(Path(str(self.calls) + ".spc").read_text(), "check\n")

    def test_reference_images_are_used_when_there_are_any(self):
        ref = self.with_reference(None)
        (ref / "a.spc.bin").write_bytes(b"x")
        self.run_suite(FAKE_DUMPS="a b")
        self.assertRegex(Path(str(self.calls) + ".spc").read_text(), r"^check --ref \S+/ref/r01\n$")

    def test_a_wrong_spc_image_fails_and_blocks_the_update(self):
        rc, out, calls = self.run_suite(FAKE_SPC_RC=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"SPC RAM\s+FAIL\s+work/logs/regress_r01_test_spc.txt")
        self.assertNotIn("--update", calls[0])

    def test_the_sound_is_compared_only_with_a_reference(self):
        rc, out, _ = self.run_suite()
        self.assertNotIn("Audio", out)
        ref = self.with_reference(None)
        (ref / "audio.wav").write_bytes(b"x")
        rc, out, _ = self.run_suite(FAKE_DUMPS="a b")
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"Audio\s+PASS\s+audio: 1 parts")

    def test_a_wrong_sound_fails_and_blocks_the_update(self):
        ref = self.with_reference(None)
        (ref / "audio.wav").write_bytes(b"x")
        rc, out, calls = self.run_suite(FAKE_DUMPS="a b", FAKE_AUDIO_RC=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Audio\s+FAIL\s+work/logs/regress_r01_test_audio.txt")
        self.assertNotIn("--update", calls[0])

    def with_save_states(self):
        (self.gr / "validation" / "routes" / "r01_test.txt").write_text(
            "# host only: no reference\nsavestate 1\ndump a\nloadstate 1\ndump a__2\nquit\n")

    def test_repeated_dumps_are_compared_only_in_a_route_with_save_states(self):
        rc, out, _ = self.run_suite(FAKE_DUMPS="a a__2")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Save states", out)

    def test_equal_repeated_dumps_pass(self):
        self.with_save_states()
        rc, out, calls = self.run_suite(FAKE_DUMPS="a a__2")
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"Save states\s+PASS\s+replay: 1 of 1 repeated dumps equal")
        self.assertIn("--update", calls[0])

    def test_a_state_that_does_not_come_back_fails_and_blocks_the_update(self):
        self.with_save_states()
        rc, out, calls = self.run_suite(FAKE_DUMPS="a a__2", FAKE_REPLAY_RC=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Save states\s+FAIL\s+work/logs/regress_r01_test_replay.txt")
        self.assertNotIn("--update", calls[0])

    def test_tripwire_blocks_the_update(self):
        rc, out, calls = self.run_suite(FAKE_TRIP=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Tripwires\s+FAIL")
        self.assertNotIn("--update", calls[0])

    def test_rom_misses_block_the_update(self):
        rc, out, calls = self.run_suite(FAKE_MISS_RC=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Miss report\s+FAIL\s+rc=1")
        self.assertNotIn("--update", calls[0])

    def test_bad_route_line_fails_before_the_run(self):
        # Issue #25: the host skipped `poke 00BE 109` without a message and the route stayed
        # green. The route is checked first and not run at all.
        (self.gr / "validation" / "routes" / "r01_test.txt").write_text("poke 00BE 109\nquit\n")
        rc, out, calls = self.run_suite()
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Script\s+FAIL\s+route_check: 1 file\(s\), 1 finding\(s\)")
        self.assertFalse(self.game_ran(), out)
        self.assertEqual(calls, [])

    def test_clean_route_passes_the_check(self):
        rc, out, _ = self.run_suite()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"Script\s+PASS")
        self.assertTrue(self.game_ran())

    def test_host_script_message_is_a_tripwire(self):
        # The host prints `script: unknown command` and goes on without the line.
        rc, out, calls = self.run_suite(FAKE_SCRIPT_MSG=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Tripwires\s+FAIL\s+1 messages")
        self.assertNotIn("--update", calls[0])

    def test_route_without_scope_compares_every_dump(self):
        ref = self.with_reference(None)
        (ref / "a.ppuw.tsv").write_text("")
        rc, out, _ = self.run_suite(FAKE_DUMPS="a b")
        self.assertEqual(rc, 0, out)
        self.assertEqual(sorted(self.compared()), ["compare_dumps.py a --route r01", "compare_dumps.py b --route r01",
                                                   "compare_ppuw.py a --route r01"])

    def test_scoped_route_compares_only_its_dumps_and_kinds(self):
        ref = self.with_reference(SCOPE)
        (ref / "a.ppuw.tsv").write_text("")
        rc, out, _ = self.run_suite(FAKE_DUMPS="a b")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.compared(), ["compare_dumps.py a --route r01 --kinds vram,fb"])
        self.assertRegex(out, r"Reference\s+SKIP\s+1 dumps outside the reference scope")

    def test_scoped_ppu_writes_missing_in_the_reference_fail(self):
        self.with_reference(SCOPE.replace("ppuw = []", 'ppuw = ["a"]'))
        rc, out, _ = self.run_suite(FAKE_DUMPS="a b")
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"PPU writes a\s+FAIL\s+reference scope names it")

    def test_malformed_scope_fails_and_compares_nothing(self):
        # Dump b is neither compared nor skipped: a changed route must not quietly drop a comparison.
        self.with_reference(SCOPE.replace('b = "differs"\n', ""))
        rc, out, _ = self.run_suite(FAKE_DUMPS="a b")
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Reference scope\s+FAIL\s+ref_scope: r01_test: dumps neither compared nor skipped")
        self.assertEqual(self.compared(), [])


if __name__ == "__main__":
    unittest.main()
