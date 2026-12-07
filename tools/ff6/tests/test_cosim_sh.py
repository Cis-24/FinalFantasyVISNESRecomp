"""Tests for cosim.sh route: how pass 1's end of the script decides the run.

cosim.sh runs in a copy of the workspace layout where the coordinator, route_cmp.py, python
and powershell are stand-ins; no ROM, build or reference is needed, and stop_cosim reaches the
powershell stand-in, not the real one. Needs bash (MSYS2 or Git Bash) on PATH and a temp
directory without spaces (cosim.sh does not quote every path yet, issue #38).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]

# Stand-in for snes_cosim.py in pass 1: writes A's input and poke logs and prints the end of
# the script for A and A2 (FAKE_ENDS, one word per side: quit or timeout).
COORD = """import os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_CALLS"], "a") as f:
    f.write("snes_cosim.py\\n")
env = dict(args[i + 1].split("=", 1) for i, a in enumerate(args) if a == "--a-env")
open(env["FF6_COSIM_INPUT_LOG"], "w").write("1 0080\\n")
open(env["FF6_COSIM_POKE_LOG"], "w").write("")
for end in os.environ.get("FAKE_ENDS", "quit quit").split():
    if end == "quit":
        print("script f=1000 quit")
    else:
        print("script f=1000 until 0628D timed out after 6000 frames")
print("FATAL: A: connection closed unexpectedly", file=sys.stderr)
sys.exit(2)
"""
ROUTE_CMP = """import os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_CALLS"], "a") as f:
    f.write("route_cmp.py --max " + args[args.index("--max") + 1] + "\\n")
print("no live divergence beyond grace in " + args[args.index("--max") + 1] + " checkpoints")
"""
POWERSHELL = """#!/bin/sh
echo powershell >> "$FAKE_CALLS"
"""


def find_bash():
    bash = shutil.which("bash")
    # C:\\Windows\\System32\\bash.exe is WSL, which does not see this layout.
    if not bash or "system32" in bash.lower():
        return None
    return bash


@unittest.skipUnless(find_bash(), "needs bash from MSYS2 or Git Bash")
@unittest.skipIf(" " in tempfile.gettempdir(), "needs a temp directory without spaces (#38)")
class CosimRouteTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name)
        self.gr = self.ws / "gr"
        cosim = self.gr / "tools" / "ff6" / "cosim"
        snes = self.gr / "snesrecomp" / "tools"
        build = self.gr / "build-cosim"
        routes = self.gr / "validation" / "routes"
        stubs = self.ws / "bin"
        for d in (cosim, snes, build / "assets", routes, stubs):
            d.mkdir(parents=True)
        shutil.copy(TOOLS / "cosim" / "cosim.sh", cosim / "cosim.sh")
        (cosim / "route_cmp.py").write_text(ROUTE_CMP)
        (snes / "snes_cosim.py").write_text(COORD)
        for p in (build / "FinalFantasyViSNESRecomp.exe", build / "SDL3.dll"):
            p.write_bytes(b"")
        (self.gr / "validation" / "regress.ini").write_text("EnableAudio = 1\n", newline="\n")
        (routes / "rx_test.txt").write_text("wait 10\ndump rx_a\nquit\n", newline="\n")
        py = sys.executable.replace("\\", "/")
        (stubs / "python").write_text(f'#!/bin/sh\nexec "{py}" "$@"\n', newline="\n")
        (stubs / "powershell").write_text(POWERSHELL, newline="\n")
        self.stubs = stubs
        self.calls = self.ws / "calls.txt"

    def tearDown(self):
        self._tmp.cleanup()

    def run_route(self, **fake):
        env = dict(os.environ, FAKE_CALLS=str(self.calls).replace("\\", "/"),
                   SNESRECOMP_ROM=str(self.ws / "rom.sfc").replace("\\", "/"),
                   PATH=str(self.stubs) + os.pathsep + os.environ.get("PATH", ""),
                   **{k: str(v) for k, v in fake.items()})
        for k in ("ROUTE_REUSE_INPUT", "ROUTE_CMP_ARGS", "COSIM_A_ENV", "COSIM_B_ENV", "A_BUILD",
                  "GRACE"):
            if k not in fake:
                env.pop(k, None)
        r = subprocess.run([find_bash(), "tools/ff6/cosim/cosim.sh", "route",
                            "validation/routes/rx_test.txt"], cwd=self.gr, env=env,
                           capture_output=True, text=True)
        calls = self.calls.read_text().splitlines() if self.calls.exists() else []
        self.calls.unlink(missing_ok=True)
        return r.returncode, r.stdout + r.stderr, calls

    def test_quit_runs_pass_two(self):
        rc, out, calls = self.run_route()
        self.assertEqual(rc, 0, out)
        self.assertIn("route_cmp.py --max 998", calls)
        # stop_cosim must have reached the stand-in, never the real powershell.
        self.assertIn("powershell", calls)

    def test_timeout_fails_before_pass_two(self):
        rc, out, calls = self.run_route(FAKE_ENDS="timeout timeout")
        self.assertEqual(rc, 1, out)
        self.assertIn("timed out", out)
        self.assertFalse([c for c in calls if c.startswith("route_cmp.py")], calls)

    def test_timeout_after_a_quit_fails(self):
        # The first end line in the log is a quit; a timeout of the other side still counts.
        rc, out, calls = self.run_route(FAKE_ENDS="quit timeout")
        self.assertEqual(rc, 1, out)
        self.assertFalse([c for c in calls if c.startswith("route_cmp.py")], calls)

    def test_reused_pass_one_with_timeout_fails(self):
        self.run_route(FAKE_ENDS="timeout timeout")
        rc, out, calls = self.run_route(ROUTE_REUSE_INPUT=1)
        self.assertEqual(rc, 1, out)
        self.assertIn("pass 1 reused", out)
        self.assertNotIn("snes_cosim.py", calls)
        self.assertFalse([c for c in calls if c.startswith("route_cmp.py")], calls)


if __name__ == "__main__":
    unittest.main()
