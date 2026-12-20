"""Tests for cosim/coord.py: which processes a co-sim run ends, and its port check (issue #12)."""
import os
import random
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

COORD = Path(__file__).resolve().parents[1] / "cosim" / "coord.py"

# Stand-in for snes_cosim.py: starts two sides that would run for a minute, writes their pids
# and ends the way FAKE_END says. os.environ["FAKE_OUT"] gets the arguments and the pids.
SNES_COSIM = """import os, subprocess, sys
def main():
    sides = [subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
             for _ in range(2)]
    with open(os.environ["FAKE_OUT"], "w") as f:
        print(*sys.argv[1:], file=f)
        print(*[p.pid for p in sides], file=f)
    end = os.environ["FAKE_END"]
    if end == "fatal":
        print("FATAL: A: connection closed unexpectedly", file=sys.stderr)
        sys.exit(2)
    if end == "reset":
        raise ConnectionResetError("reset by peer")
    if end == "raise":
        raise KeyError("cp")
    return int(end)
"""


def alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
    import ctypes
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(0x00100000, False, pid)    # SYNCHRONIZE
    if not handle:
        return False
    try:
        return k32.WaitForSingleObject(handle, 0) == 0x102    # WAIT_TIMEOUT: still running
    finally:
        k32.CloseHandle(handle)


def free_base():
    """A base port with the next one free as well.

    Below the dynamic ranges of Windows (from 49152) and Linux (from 32768): in there the system
    can hand the neighbor to any other process between this check and the test.
    """
    while True:
        base = random.randrange(20000, 32000)
        with socket.socket() as a, socket.socket() as b:
            try:
                a.bind(("127.0.0.1", base))
                b.bind(("127.0.0.1", base + 1))
            except OSError:
                continue
            return base


def listen_like_cosim(port):
    """A listener with the socket option of runner/src/cosim.c."""
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(1)
    return s


class CoordTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        (self.dir / "snes_cosim.py").write_text(SNES_COSIM)
        self.out = self.dir / "out.txt"
        self.base = free_base()

    def tearDown(self):
        self._tmp.cleanup()

    def run_coord(self, *args, end="0"):
        env = dict(os.environ, FAKE_OUT=str(self.out), FAKE_END=end)
        return subprocess.run([sys.executable, str(COORD), *args], env=env,
                              capture_output=True, text=True)

    def run_sides(self, end):
        r = self.run_coord(str(self.dir), "--port", str(self.base), "--max", "5", end=end)
        args, pids = self.out.read_text().splitlines()
        return r, args, [int(p) for p in pids.split()]

    def test_every_end_stops_both_sides(self):
        for end, rc in (("0", 0), ("1", 1), ("fatal", 2), ("reset", 2), ("raise", 1)):
            with self.subTest(end=end):
                r, _, pids = self.run_sides(end)
                self.assertEqual(r.returncode, rc, r.stderr)
                self.assertEqual([p for p in pids if alive(p)], [])

    def test_a_side_that_dies_is_named(self):
        self.assertIn("FATAL: lost the connection to a side", self.run_sides("reset")[0].stderr)

    def test_a_process_of_another_run_survives(self):
        # The same executable as the two sides, started by somebody else.
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            self.run_sides("fatal")
            self.assertTrue(alive(other.pid))
        finally:
            other.kill()
            other.wait()

    def test_the_base_port_reaches_the_coordinator(self):
        _, args, _ = self.run_sides("0")
        self.assertEqual(args, f"--a-port {self.base} --b-port {self.base + 1} --max 5")

    def test_a_port_in_use_stops_before_anything_starts(self):
        for port in (self.base, self.base + 1):
            with self.subTest(port=port), listen_like_cosim(port):
                r = self.run_coord(str(self.dir), "--port", str(self.base))
                self.assertEqual(r.returncode, 2)
                self.assertIn(f"port {port} in use", r.stderr)
                self.assertFalse(self.out.exists())

    def test_check_ports(self):
        self.assertEqual(self.run_coord("--check-ports", str(self.base)).returncode, 0)
        with listen_like_cosim(self.base):
            self.assertEqual(self.run_coord("--check-ports", str(self.base)).returncode, 2)

    def test_ports_are_free_again_after_a_connection(self):
        # Pass 2 of a route starts right after pass 1 on the same ports.
        with listen_like_cosim(self.base) as srv:
            with socket.create_connection(("127.0.0.1", self.base)) as c:
                conn, _ = srv.accept()
                conn.close()
                c.recv(1)
        self.assertEqual(self.run_coord("--check-ports", str(self.base)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
