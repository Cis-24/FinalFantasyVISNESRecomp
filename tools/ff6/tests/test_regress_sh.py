"""Tests for regress.sh: the per-route decisions around the miss report and --update.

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
print(f"{sys.argv[1]:<16} Ereignisse       PASS")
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
        game = self.gr / "build" / "FinalFantasyViSNESRecomp.exe"
        game.write_text(GAME, newline="\n")
        game.chmod(0o755)
        (self.gr / "validation" / "routes" / "r01_test.txt").write_text("quit\n")
        self.calls = ws / "calls.txt"

    def tearDown(self):
        self._tmp.cleanup()

    def run_suite(self, **fake):
        env = dict(os.environ, FAKE_CALLS=str(self.calls), SNESRECOMP_ROM="rom.sfc",
                   **{k: str(v) for k, v in fake.items()})
        r = subprocess.run([find_bash(), "tools/ff6/regress.sh", "--full", "--no-regen", "--no-build",
                            "--update"], cwd=self.gr, env=env, capture_output=True, text=True)
        calls = self.calls.read_text().splitlines() if self.calls.exists() else []
        return r.returncode, r.stdout, calls

    def game_ran(self):
        return Path(str(self.calls) + ".game").exists()

    def test_green_route_is_updated(self):
        rc, out, calls = self.run_suite()
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(calls), 1, out)
        self.assertTrue(calls[0].endswith("--update"), calls)

    def test_run_without_capture_fails_and_is_not_updated(self):
        rc, out, calls = self.run_suite(FAKE_CAPTURE=0)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Miss-Report\s+FAIL\s+no coverage capture")
        self.assertNotIn("--update", calls[0])

    def test_tripwire_blocks_the_update(self):
        rc, out, calls = self.run_suite(FAKE_TRIP=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Tripwires\s+FAIL")
        self.assertNotIn("--update", calls[0])

    def test_rom_misses_block_the_update(self):
        rc, out, calls = self.run_suite(FAKE_MISS_RC=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Miss-Report\s+FAIL\s+rc=1")
        self.assertNotIn("--update", calls[0])

    def test_bad_route_line_fails_before_the_run(self):
        # Issue #25: the host skipped `poke 00BE 109` without a message and the route stayed
        # green. The route is checked first and not run at all.
        (self.gr / "validation" / "routes" / "r01_test.txt").write_text("poke 00BE 109\nquit\n")
        rc, out, calls = self.run_suite()
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Skript\s+FAIL\s+route_check: 1 file\(s\), 1 finding\(s\)")
        self.assertFalse(self.game_ran(), out)
        self.assertEqual(calls, [])

    def test_clean_route_passes_the_check(self):
        rc, out, _ = self.run_suite()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"Skript\s+PASS")
        self.assertTrue(self.game_ran())

    def test_host_script_message_is_a_tripwire(self):
        # The host prints `script: unknown command` and goes on without the line.
        rc, out, calls = self.run_suite(FAKE_SCRIPT_MSG=1)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"Tripwires\s+FAIL\s+1 Meldungen")
        self.assertNotIn("--update", calls[0])


if __name__ == "__main__":
    unittest.main()
