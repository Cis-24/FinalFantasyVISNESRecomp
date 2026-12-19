"""Tests for bisect_promotions.py: it restores the tracked files however it ends and starts the
route like regress.sh (issue #18), and it tests its starting assumptions (issue #40).

The search runs on a temporary layout; regen, build and the game are a stand-in that reads the
written override file and decides whether the set boots.
"""
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import bisect_promotions as bp

ORIGINAL = b"# tracked, uncommitted edit\r\nx = 1\n"
SYMBOLS = b"# symbols before\n"


def entry(key):
    return f'[[func]]\nname = "F_{key}"\naddr = "{key[2:]}"\nbank = 0x{key[:2]}\nemit = true\n\n'


def keys(text):
    return {b + a for a, b in re.findall(r'addr = "(\w{4})"\nbank = 0x(\w{2})', text)}


GOOD = ["c01000", "c01001"]
NEW = [f"c0200{i}" for i in range(8)]


class BisectTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        gr = self.ws / "gr"
        (gr / "recomp").mkdir(parents=True)
        (self.ws / "work" / "logs").mkdir(parents=True)
        self.ovr, self.sym = gr / "overrides.toml", gr / "recomp" / "symbols.toml"
        self.ovr.write_bytes(ORIGINAL)
        self.sym.write_bytes(SYMBOLS)
        self.breaks = lambda s: False     # set of keys -> does the boot break?
        self.step_rc = {}                 # program -> exit code of a build step
        self.route = None                 # replaces the verdict of the game: (rc, log text) or exception
        self.calls, self.sets = [], []
        for name, value in dict(GR=str(gr), WORK=str(self.ws / "work"), OVR=str(self.ovr),
                                SYMBOLS=str(self.sym)).items():
            p = mock.patch.object(bp, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(bp.subprocess, "call", self.call)
        p.start()
        self.addCleanup(p.stop)

    def call(self, cmd, cwd, stdout, stderr, env=None, timeout=None):
        self.calls.append((cmd, cwd, env))
        if cmd[0] != bp.EXE:
            self.sym.write_bytes(b"# written by symbols_sync\n")
            return self.step_rc.get(cmd[0], 0)
        self.sets.append(keys(self.ovr.read_text()))
        if isinstance(self.route, BaseException):
            raise self.route
        bad = self.breaks(self.sets[-1])
        rc, text = self.route or ((3, "until timeout") if bad else (0, "exit: script quit after 5 frames"))
        stdout.write(text + "\n")
        return rc

    def toml(self, name, ks):
        p = self.ws / name
        p.write_text("# hand part\n" + bp.BEGIN + "\n" + "".join(map(entry, ks)) + bp.END + "\n")
        return str(p)

    def run_main(self, *opts, new=NEW):
        argv = ["x", self.toml("good.toml", GOOD), self.toml("bad.toml", GOOD + new), "t", *opts]
        out = io.StringIO()
        try:
            with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
                rc = bp.main()
        except SystemExit as e:
            rc = e.code
        finally:
            self.assertEqual(self.ovr.read_bytes(), ORIGINAL)
            self.assertEqual(self.sym.read_bytes(), SYMBOLS)
        return rc, out.getvalue()

    def test_one_culprit(self):
        self.breaks = lambda s: NEW[5] in s
        rc, out = self.run_main()
        self.assertEqual(rc, 0)
        self.assertIn(f"Set: {NEW[5]}\n", out)
        self.assertIn("without the set: boots", out)

    def test_first_and_last_candidate(self):
        for k in (NEW[0], NEW[-1]):
            self.breaks = lambda s: k in s
            self.assertIn(f"Set: {k}\n", self.run_main()[1])

    def test_two_entries_that_only_break_together(self):
        self.breaks = lambda s: {NEW[2], NEW[6]} <= s
        self.assertIn(f"Set: {NEW[6]},{NEW[2]}\n", self.run_main()[1])

    def test_a_second_independent_culprit_shows_in_the_cross_check(self):
        self.breaks = lambda s: NEW[1] in s or NEW[6] in s
        rc, out = self.run_main()
        self.assertIn(f"Set: {NEW[1]}\n", out)
        self.assertIn("breaks AS WELL", out)

    def test_a_whole_set_that_boots_stops_the_search(self):
        rc, out = self.run_main()
        self.assertEqual(rc, 1)
        self.assertEqual(self.sets, [set(GOOD + NEW)])     # tested first, and nothing after it
        self.assertNotIn("Set:", out)

    def test_a_good_set_that_breaks_stops_the_search(self):
        self.breaks = lambda s: True
        rc, out = self.run_main()
        self.assertEqual(rc, 1)
        self.assertEqual(self.sets, [set(GOOD + NEW), set(GOOD)])
        self.assertNotIn("Set:", out)

    def test_resume(self):
        self.breaks = lambda s: {NEW[2], NEW[6]} <= s
        rc, out = self.run_main("--fest", NEW[6], "--prefix", "6")
        self.assertIn(f"Set: {NEW[6]},{NEW[2]}\n", out)
        self.assertEqual(self.sets[0], set(GOOD + NEW[:6] + [NEW[6]]))

    def test_resume_with_fixed_entries_that_break_alone(self):
        self.breaks = lambda s: NEW[6] in s
        self.assertIn(f"Set: {NEW[6]}\n", self.run_main("--fest", NEW[6], "--prefix", "6")[1])

    def test_unknown_fixed_key_and_empty_candidates_run_nothing(self):
        self.assertIn("not a candidate", self.run_main("--fest", "c09999")[0])
        self.assertIn("no candidates", self.run_main(new=[])[0])
        self.assertEqual(self.calls, [])

    def test_files_come_back_after_a_failed_step(self):     # run_main checks the files
        self.step_rc = {"cmake": 1}
        self.assertEqual(self.run_main()[0], 2)

    def test_files_come_back_after_ctrl_c(self):
        self.route = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_main()

    def test_a_run_without_the_script_quit_is_bad(self):
        self.route = (0, "window closed")
        self.assertEqual(bp.run_route("rom", str(self.ws / "run"), str(self.ws / "log"))[0], False)
        self.route = subprocess.TimeoutExpired("x", 600)
        self.assertEqual(bp.run_route("rom", str(self.ws / "run"), str(self.ws / "log"))[0], False)

    def test_the_route_starts_like_in_regress_sh(self):
        run = self.ws / "run"
        (run / "saves").mkdir(parents=True)                # left over from an earlier run
        self.assertTrue(bp.run_route("rom", str(run), str(self.ws / "log"))[0])
        self.assertFalse((run / "saves").exists())
        cmd, cwd, env = self.calls[-1]
        self.assertEqual(cwd, str(run))
        self.assertEqual(Path(cmd[cmd.index("--config") + 1]), TOOLS.parents[1] / "validation" / "regress.ini")
        sh = (TOOLS / "regress.sh").read_text(encoding="utf-8")
        call = re.search(r'\( cd "\$R" && (.*?)\) > "\$LOG"', sh, re.S).group(1)
        self.assertEqual(re.findall(r"--[a-z-]+", call), [a for a in cmd if a.startswith("--")])
        names = re.findall(r"\b((?:SDL|SNESRECOMP)_\w+)=(\S+)", call)
        self.assertGreaterEqual(len(names), 5)
        for name, value in names:
            self.assertEqual(env[name], str(run) if value == '"$R"' else value, name)


if __name__ == "__main__":
    unittest.main()
