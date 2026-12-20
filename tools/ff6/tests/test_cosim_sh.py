"""Tests for cosim.sh: how pass 1's end of the script decides a route run, the check of the
command line before the first side effect (issue #11) and runs at the same time (issue #12).

cosim.sh runs in a copy of the workspace layout where the coordinator, route_cmp.py and python
are stand-ins (coord.py is the real one); no ROM, build or reference is needed. A powershell
stand-in records that the script no longer stops processes by path. Needs bash (MSYS2 or Git
Bash) on PATH. The workspace of the tests has a space in its path (issue #38).
"""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cosim"))
from coord import port_free
from test_coord import free_base, listen_like_cosim

TOOLS = Path(__file__).resolve().parents[1]

# Stand-in for snes_cosim.py. In pass 1 of a route (both sides play a script) it prints the end of
# the script for A and A2 (FAKE_ENDS, one word per side: quit or timeout); in the other modes it
# passes. A side that is told to interpret says so, unless FAKE_NO_INTERP is set.
COORD = """import os, shlex, sys
def main():
    args = sys.argv[1:]
    a_cmd = shlex.split(args[args.index("--a-cmd") + 1])[0]
    for side in ("--a-cmd", "--b-cmd"):          # as snes_cosim.py starts them
        exe = shlex.split(args[args.index(side) + 1])[0]
        if not os.path.exists(exe):
            sys.exit("no such file: " + exe)
    with open(os.environ["FAKE_CALLS"], "a") as f:
        f.write("snes_cosim.py --a-port " + args[args.index("--a-port") + 1] + "\\n")
        f.write("A " + a_cmd + "\\n")
    if "SNESRECOMP_PROGRAM_FALLBACK=interpreter" in args and not os.environ.get("FAKE_NO_INTERP"):
        print("[program-sources] developer reference: interpreter; using counted interpreter fallback")
    if "--script" not in shlex.split(args[args.index("--a-cmd") + 1]):
        print("no divergence in 1 checkpoints")
        return 0
    for end in os.environ.get("FAKE_ENDS", "quit quit").split():
        if end == "quit":
            print("exit: script quit after 1000 frames")
        else:
            print("script f=1000 until 0628D timed out after 6000 frames")
    print("FATAL: A: connection closed unexpectedly", file=sys.stderr)
    sys.exit(2)
"""
ROUTE_CMP = """import os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_CALLS"], "a") as f:
    f.write("route_cmp.py --port " + args[args.index("--port") + 1]
            + " --max " + args[args.index("--max") + 1] + "\\n")
    f.write("B " + args[args.index("--b-cmd") + 1] + "\\n")
if "SNESRECOMP_PROGRAM_FALLBACK=interpreter" in args and not os.environ.get("FAKE_NO_INTERP"):
    print("[program-sources] developer reference: interpreter; using counted interpreter fallback")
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
class CosimShTest(unittest.TestCase):
    def setUp(self):
        self.port = free_base()
        self._tmp = tempfile.TemporaryDirectory(prefix="co sim ")
        self.ws = Path(self._tmp.name)
        self.gr = self.ws / "gr"
        cosim = self.gr / "tools" / "ff6" / "cosim"
        snes = self.gr / "snesrecomp" / "tools"
        build = self.gr / "build-cosim"
        routes = self.gr / "validation" / "routes"
        stubs = self.ws / "bin"
        for d in (cosim, snes, build / "assets", routes, stubs):
            d.mkdir(parents=True)
        for name in ("cosim.sh", "coord.py"):
            shutil.copy(TOOLS / "cosim" / name, cosim / name)
        (cosim / "route_cmp.py").write_text(ROUTE_CMP)
        (snes / "snes_cosim.py").write_text(COORD)
        for p in (build / "FinalFantasyViSNESRecomp.exe", build / "SDL3.dll"):
            p.write_bytes(b"build")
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
        return self.run_sh("route", "validation/routes/rx_test.txt", **fake)

    def run_sh(self, *args, **fake):
        fake.setdefault("COSIM_PORT", self.port)
        env = dict(os.environ, FAKE_CALLS=str(self.calls).replace("\\", "/"),
                   FF6_WORK=str(self.ws / "work"), SNESRECOMP_ROM=str(self.ws / "rom.sfc").replace("\\", "/"),
                   PATH=str(self.stubs) + os.pathsep + os.environ.get("PATH", ""))
        env.update((k, str(v)) for k, v in fake.items())
        for k in ("ROUTE_REUSE_INPUT", "ROUTE_CMP_ARGS", "COSIM_A_ENV", "COSIM_B_ENV", "A_BUILD",
                  "GRACE", "COSIM_ARGS"):
            if k not in fake:
                env.pop(k, None)
        r = subprocess.run([find_bash(), "tools/ff6/cosim/cosim.sh", *args], cwd=self.gr, env=env,
                           capture_output=True, text=True)
        calls = self.calls.read_text().splitlines() if self.calls.exists() else []
        self.calls.unlink(missing_ok=True)
        return r.returncode, r.stdout + r.stderr, calls

    def files(self):
        """Every path below the workspace with its size, without the python caches."""
        return {str(p.relative_to(self.ws)): p.stat().st_size if p.is_file() else None
                for p in self.ws.rglob("*") if "__pycache__" not in p.parts}

    def test_quit_runs_pass_two(self):
        rc, out, calls = self.run_route()
        self.assertEqual(rc, 0, out)
        self.assertIn(f"route_cmp.py --port {self.port} --max 998", calls)
        b = [c for c in calls if c.startswith("B ")]           # B plays the same script
        self.assertTrue(b and "--script" in b[0] and "route_rx_test" in b[0], calls)

    def test_a_side_b_that_does_not_interpret_is_fatal(self):
        # Without a trace build both sides would run the compiled code and agree.
        for args in (("route", "validation/routes/rx_test.txt"), ("avb", "5"), ("gate2", "5")):
            with self.subTest(args=args):
                rc, out, _ = self.run_sh(*args, FAKE_NO_INTERP=1)
                self.assertEqual(rc, 2, out)
                self.assertIn("B did not run on the interpreter", out)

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
        self.assertFalse([c for c in calls if c.startswith("snes_cosim.py")], calls)
        self.assertFalse([c for c in calls if c.startswith("route_cmp.py")], calls)

    def test_a_wrong_command_line_changes_nothing(self):
        # A run before leaves the directories that the next one would delete and rebuild.
        self.run_sh("gate1", "5")
        before = self.files()
        for args in ((), ("help",), ("gate5",), ("gate1", "4k"), ("build", "a"), ("route",),
                     ("route", "validation/routes/rx_missing.txt"),
                     ("route", "validation/routes/rx_test.txt", "all")):
            with self.subTest(args=args):
                rc, out, calls = self.run_sh(*args)
                self.assertEqual(rc, 2, out)
                self.assertIn("usage: cosim.sh build", out)
                self.assertEqual(calls, [])
                self.assertEqual(self.files(), before)

    def test_a_wrong_command_line_creates_no_work_directory(self):
        rc, out, _ = self.run_sh("avbrm")
        self.assertEqual(rc, 2, out)
        self.assertIn("unknown mode 'avbrm'", out)
        self.assertFalse((self.ws / "work").exists())

    def test_every_mode_gets_whole_paths(self):
        for mode in ("gate1", "gate2", "gate3a", "gate3b", "gate4a", "gate4b", "avb", "avbram"):
            with self.subTest(mode=mode):
                rc, out, calls = self.run_sh(mode, "5")
                self.assertEqual(rc, 0, out)
                self.assertTrue([c for c in calls if c.startswith("A ") and "/co sim " in c], calls)

    def test_the_default_work_directory_is_in_the_repository(self):
        rc, out, _ = self.run_sh("gate1", "5", FF6_WORK="")
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.gr / "work" / "logs").is_dir())
        self.assertFalse((self.ws / "work").exists())

    def test_a_wrong_port_is_refused(self):
        for port in ("0", "80", "04500", "65535", "99999", "a2"):
            with self.subTest(port=port):
                rc, out, calls = self.run_sh("gate1", "5", COSIM_PORT=port)
                self.assertEqual(rc, 2, out)
                self.assertIn("COSIM_PORT", out)
                self.assertEqual(calls, [])

    def test_a_port_in_use_changes_nothing(self):
        self.run_sh("gate1", "5")
        before = self.files()
        for port in (self.port, self.port + 1):
            with self.subTest(port=port), listen_like_cosim(port):
                for args in (("gate1", "5"), ("route", "validation/routes/rx_test.txt")):
                    rc, out, calls = self.run_sh(*args)
                    self.assertEqual(rc, 2, out)
                    self.assertIn(f"port {port} in use", out)
                    self.assertEqual(calls, [])
                    self.assertEqual(self.files(), before)

    def test_another_base_port_shares_no_file_with_the_default(self):
        work = self.ws / "work" / "cosim"
        mine = [work / "a2" / "x", work / "run_gate1" / "x", work / "run_route" / "x",
                work / "route_rx_test.txt", work / "cosim.ini"]
        logs = [self.ws / "work" / "logs" / n for n in
                ("cosim_gate1.txt", "cosim_route1_rx_test.txt", "cosim_route_rx_test.txt")]
        for p in mine + logs:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("default run")
        self.assertEqual(self.run_sh("gate1", "5")[0], 0)
        rc, out, calls = self.run_route()
        self.assertEqual(rc, 0, out)
        for p in mine + logs:
            self.assertEqual(p.read_text(), "default run", p)
        tag = f"_p{self.port}"
        self.assertTrue((self.ws / "work" / "logs" / f"cosim_route_rx_test{tag}.txt").exists())
        # A runs from its own copy of the build.
        a = [c for c in calls if c.startswith("A ")]
        self.assertTrue(a and all(f"/work/cosim/a{tag}/" in c for c in a), calls)

    def test_the_default_port_keeps_the_names(self):
        if not all(map(port_free, (4500, 4501))):
            self.skipTest("a co-sim runs on the default ports")
        rc, out, calls = self.run_route(COSIM_PORT=4500)
        self.assertEqual(rc, 0, out)
        self.assertIn("snes_cosim.py --a-port 4500", calls)
        self.assertIn("route_cmp.py --port 4500 --max 998", calls)
        self.assertTrue(any(c.startswith("A ") and "/build-cosim/" in c for c in calls), calls)
        self.assertTrue((self.ws / "work" / "logs" / "cosim_route_rx_test.txt").exists())

    def test_no_process_is_stopped_by_path(self):
        for args in (("gate1", "5"), ("route", "validation/routes/rx_test.txt")):
            self.assertNotIn("powershell", self.run_sh(*args)[2])

    def test_a_missing_build_is_named(self):
        (self.gr / "build-cosim" / "SDL3.dll").unlink()
        rc, out, calls = self.run_sh("gate1", "5")
        self.assertEqual(rc, 2, out)
        self.assertIn("no complete co-sim build", out)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
