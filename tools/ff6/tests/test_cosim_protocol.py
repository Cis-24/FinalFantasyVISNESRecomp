"""Tests for the co-sim tools against a side that speaks the real protocol (issue #45).

The side is a stand-in for the game: a small server with the commands of snesrecomp
runner/src/cosim.c. route_cmp.py runs against it with its own client (cosim/side.py), and coord.py
with the real snes_cosim.py of the pinned submodule, so a pin whose coordinator takes other options,
starts its sides in another way or sends other commands fails here and not in the next long run.
"""
import contextlib
import io
import os
import re
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_coord import alive, free_base

COSIM = Path(__file__).resolve().parents[1] / "cosim"
sys.path.insert(0, str(COSIM))
import side as client
SNES = Path(__file__).resolve().parents[3] / "snesrecomp"

# SIDE_DIFF="LO-HI:OFFSET" changes one WRAM byte at these checkpoints, SIDE_DIE=N ends the process
# at checkpoint N. Every command is logged to SIDE_LOG, after the pid and the environment it saw.
SIDE = """import os, re, socket, zlib
lo, hi, off = map(int, re.split("[-:]", os.environ.get("SIDE_DIFF", "0-0:0")))
die = int(os.environ.get("SIDE_DIE", "0"))
log = open(os.environ["SIDE_LOG"], "a", buffering=1)
print(os.getpid(), os.environ["SNES_COSIM_STRIDE"], os.environ["SNESRECOMP_NO_AUDIO"], file=log)
print("side output", flush=True)
srv = socket.create_server(("127.0.0.1", int(os.environ["SNES_COSIM_PORT"])))
conn, _ = srv.accept()
cp, injected = 0, {}
def ram():
    mem = bytearray(0x20000)
    mem[0] = cp & 255
    if lo <= cp <= hi:
        mem[off] ^= 1
    for a, v in injected.items():
        mem[a] = v
    return bytes(mem)
for line in conn.makefile("r", newline="\\n"):
    line = line.strip()
    print(line, file=log)
    word = line.split()
    h = "%08X" % zlib.crc32(ram())
    if word[0] == "step":
        cp += int(word[1])
        if cp == die:
            os._exit(3)
        out = "cp=%d ruler=%d combined=1 chain=%08X" % (cp, cp, zlib.crc32(ram()))
    elif line == "sub":
        out = "combined=1 " + " ".join(k + "=0" for k in "cpu apu ppu dma cart sio dsp spc pace".split())
        out += " ram=%s cyc=%d mcyc=%d pc=C00000" % (h, cp, cp)
    elif line == "cpu":
        out = "A=0000 S=15F0 P=00"
    elif line == "dev":
        out = "dev=0"
    elif word[0] == "window":
        out = "win cp=%d\\nwin-end" % cp
    elif word[:2] == ["inject", "ram"]:
        injected[int(word[2], 16)] = int(word[3], 16) & 255
        out = "ok"
    elif word[0] == "dumpram":
        open(line.split(None, 1)[1], "wb").write(ram())
        out = "ok"
    else:
        out = "err unknown"
    conn.sendall((out + "\\n").encode())
"""


class Run(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="co sim ")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "side.py").write_text(SIDE)
        self.port = free_base()
        py, side = (str(p).replace("\\", "/") for p in (sys.executable, self.dir / "side.py"))
        self.cmd = f"'{py}' '{side}'"

    def run_tool(self, *args, a=(), b=()):
        """The finished run; `a` and `b` are the KEY=VALUE words for the environment of each side."""
        logs = [self.dir / "a.log", self.dir / "b.log"]
        for p in logs:
            p.unlink(missing_ok=True)
        env = []
        for opt, words, log in (("--a-env", a, logs[0]), ("--b-env", b, logs[1])):
            for w in (*words, f"SIDE_LOG={log}"):
                env += [opt, w]
        r = subprocess.run([sys.executable, *map(str, args), "--a-cmd", self.cmd, "--b-cmd", self.cmd, *env],
                           cwd=self.dir, capture_output=True, text=True)
        self.sides = [p.read_text().splitlines() for p in logs]
        self.assertEqual([s[0] for s in self.sides if alive(int(s[0].split()[0]))], [], "sides still running")
        return r


class RouteCmpTest(Run):
    def cmp(self, *args, **sides):
        return self.run_tool(COSIM / "route_cmp.py", "--port", self.port, "--max", "12", "--grace", "4", *args, **sides)

    def test_equal_sides(self):
        r = self.cmp()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("no live divergence beyond grace in 12 checkpoints", r.stdout)
        for side in self.sides:
            self.assertEqual(side[0].split()[1:], ["1", "1"])       # stride 1, no audio
            self.assertEqual(side[1:], ["step 1", "sub"] * 12)

    def test_a_short_difference_is_transient(self):
        r = self.cmp(b=["SIDE_DIFF=5-7:4096"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("LIVE at cp 5: 01000-01000 A=00 B=01", r.stdout)
        self.assertIn("TRANSIENT live divergence cp 5-7 (3 checkpoint(s))", r.stdout)

    def test_a_lasting_difference_halts(self):
        r = self.cmp(b=["SIDE_DIFF=5-99:4096"])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("=== LIVE DIVERGENCE from cp 5, still live at cp 9 (grace 4) ===", r.stdout)

    def test_the_dead_stack_counts_as_equal(self):
        r = self.cmp(b=[f"SIDE_DIFF=5-99:{0x15E0}"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("8 checkpoint(s) with dead-stack or beam differences only", r.stdout)

    def test_a_side_that_dies_is_fatal_and_not_a_divergence(self):
        r = self.cmp(b=["SIDE_DIE=3"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("FATAL", r.stderr)

    def test_side_logs_take_the_output_of_the_sides(self):
        r = self.cmp("--side-logs", self.dir / "logs")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("side output", r.stdout)
        for s in "AB":
            self.assertIn("side output", (self.dir / "logs" / f"stderr_{s}.txt").read_text())


class SideTest(unittest.TestCase):
    def test_a_silent_side_is_fatal_and_not_a_divergence(self):
        port, err = free_base(), io.StringIO()
        with socket.create_server(("127.0.0.1", port)), mock.patch.object(client, "REPLY_TIMEOUT", 0.2):
            s = client.Side("A", port, f"'{sys.executable}' -c 0".replace("\\", "/"))
            self.addCleanup(s.proc.wait)
            self.addCleanup(s.close)
            s.connect()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as end:
                s.cmd("sub")
        self.assertEqual(end.exception.code, 2)
        self.assertIn("A: no reply to 'sub'", err.getvalue())

    def test_host_path(self):
        with mock.patch.object(client.os.path, "abspath", lambda p: p):
            self.assertEqual(client.host_path("/c/a b/x.bin"), "C:/a b/x.bin")
            self.assertEqual(client.host_path("C:\\a\\x.bin"), "C:/a/x.bin")


@unittest.skipUnless((SNES / "tools" / "snes_cosim.py").exists(), "needs the snesrecomp submodule")
class PinnedCoordinatorTest(Run):
    """The options are those cosim.sh passes on."""

    def coord(self, *args, **sides):
        return self.run_tool(COSIM / "coord.py", SNES / "tools", "--port", self.port, "--stride", "1", *args, **sides)

    def test_equal_sides_pass_the_gate(self):
        r = self.coord("--max", "5", "--audit", "25")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("no divergence in 5 checkpoints", r.stdout)

    def test_an_injected_fault_halts(self):
        r = self.coord("--max", "20", "--inject", "ram:1000:255", "--inject-at", "3")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FIRST DIVERGENCE at checkpoint 4", r.stdout)
        self.assertRegex(r.stdout, r"that split: \['ram'\]")

    def test_the_ram_comparison_takes_a_grace(self):
        r = self.coord("--max", "8", "--compare", "ram", "--transient-grace", "3", b=["SIDE_DIFF=4-5:4096"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("no UNMASKED PERSISTENT divergence in 8 checkpoints", r.stdout)

    def test_the_server_knows_the_commands_of_the_client(self):
        server = (SNES / "runner" / "src" / "cosim.c").read_text(encoding="utf-8")
        for name in ("step", "sub", "cpu", "dumpram", "SNES_COSIM_PORT", "SNES_COSIM_STRIDE"):
            self.assertRegex(server, rf'(strn?cmp\(line, |getenv\()"{re.escape(name)}"')


if __name__ == "__main__":
    unittest.main()
