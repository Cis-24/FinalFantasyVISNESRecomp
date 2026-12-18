"""Tests for regress_check.py: which script events of a run log it compares, the hashes of the dumps
(issue #10), the miss counts it reads (issue #35) and a malformed expectation (issue #20)."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import regress_check as rc


class EventsTest(unittest.TestCase):
    def events(self, text):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "run.log"
            log.write_text(text, encoding="utf-8")
            return rc.events(str(log))

    def test_repeated_lines_are_kept(self):
        # After the console reset of r04 the frame counter starts again, and two conditions on
        # one address in the same frame print the same text; each one is an event of its own.
        # The text holds frame, address and wait, not the operator or the value (r04 log).
        log = ("script f=3615 until 000CF ok after 0 frames\n"
               "script f=3620 dump menu\n"
               "script f=3615 until 000CF ok after 0 frames\n"
               "script f=3615 until 000CF ok after 0 frames\n")
        self.assertEqual(self.events(log), ["f=3615 until 000CF ok after 0 frames", "f=3620 dump menu",
                                            "f=3615 until 000CF ok after 0 frames",
                                            "f=3615 until 000CF ok after 0 frames"])

    def test_a_dropped_repeat_changes_the_sequence(self):
        full = "script f=5 dump a\nscript f=9 dump b\nscript f=5 dump a\n"
        self.assertNotEqual(self.events(full), self.events("script f=5 dump a\nscript f=9 dump b\n"))

    def test_other_lines_are_ignored(self):
        log = "exit: script quit after 3 frames\nscript f=2 quit\nnote: script f=3 dump x\n"
        self.assertEqual(self.events(log), ["f=2 quit"])


COUNTS = {"discoveries": 3, "rom": 0, "allowlist": 1, "wram": 2, "interpreted": 40}


class HashTest(unittest.TestCase):
    def test_dumps_are_hashed_as_written(self):
        # Issue #10: no mask zeroes a byte before hashing, so a change in a range that the reference
        # comparison masks (here the frame counter $45) still changes the hash.
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.wram.bin"
            p.write_bytes(bytes(0x100))
            first = rc.dump_hashes(d)
            self.assertEqual(first, {"t": {"wram": hashlib.sha256(bytes(0x100)).hexdigest()}})
            p.write_bytes(bytes(0x45) + b"\1" + bytes(0xBA))
            self.assertNotEqual(rc.dump_hashes(d), first)


class MissCountsTest(unittest.TestCase):
    def counts(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "miss_counts.json"
            if text is not None:
                p.write_text(text)
            return rc.miss_counts(str(p))

    def test_counts_are_read_from_the_json_file(self):
        self.assertEqual(self.counts(json.dumps(dict(COUNTS, extra=7))), (COUNTS, ""))

    def test_missing_unreadable_or_incomplete_file(self):
        for text, why in ((None, "missing"), ("Discoveries: 3", "unreadable"), ("[]", "no JSON object"),
                          (json.dumps(dict(COUNTS, rom=None)), "lacks rom")):
            c, msg = self.counts(text)
            self.assertIsNone(c)
            self.assertIn(why, msg)


class MainTest(unittest.TestCase):
    """regress_check.py in a copy of the repository layout, with its own validation/expected."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        tools = self.root / "gr" / "tools" / "ff6"
        tools.mkdir(parents=True)
        shutil.copy(TOOLS / "regress_check.py", tools)
        self.script = tools / "regress_check.py"
        self.expected = self.root / "gr" / "validation" / "expected" / "r01_t.toml"
        self.run_dir = self.root / "run"
        self.run_dir.mkdir()
        (self.run_dir / "a.wram.bin").write_bytes(b"\1\2")
        self.log = self.root / "run.log"
        self.log.write_text("script f=1 dump a\nscript f=2 quit\n")
        self.counts = self.run_dir / "miss_counts.json"
        self.counts.write_text(json.dumps(COUNTS))

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, *extra):
        r = subprocess.run([sys.executable, "-I", str(self.script), "r01_t", str(self.run_dir), str(self.log),
                            str(self.counts), *extra], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_update_then_check_passes(self):
        rc_, out = self.check("--update")
        self.assertEqual(rc_, 0, out)
        self.assertIn("# Hashes: SHA-256 of the dump files as the run wrote them, no masks.", self.expected.read_text())
        rc_, out = self.check()
        self.assertEqual(rc_, 0, out)
        self.assertRegex(out, r"Miss-Zahlen\s+PASS\s+ROM 0, geduldet 1, WRAM 2")

    def test_changed_dump_fails(self):
        self.check("--update")
        (self.run_dir / "a.wram.bin").write_bytes(b"\1\3")
        rc_, out = self.check()
        self.assertEqual(rc_, 1, out)
        self.assertRegex(out, r"Hashes a\s+FAIL\s+abweichend: wram")

    def test_missing_counts_fail_and_update_writes_nothing(self):
        # Issue #35: without the counts the row used to read INFO "rom 0->None" and pass.
        self.counts.unlink()
        rc_, out = self.check("--update")
        self.assertEqual(rc_, 1, out)
        self.assertRegex(out, r"Miss-Zahlen\s+FAIL\s+miss_counts.json missing")
        self.assertFalse(self.expected.exists())
        self.counts.write_text(json.dumps(COUNTS))
        self.check("--update")
        self.counts.write_text("{}")
        rc_, out = self.check()
        self.assertEqual(rc_, 1, out)
        self.assertRegex(out, r"Ereignisse\s+PASS")
        self.assertRegex(out, r"Miss-Zahlen\s+FAIL\s+miss_counts.json lacks discoveries")

    def test_malformed_expectation_fails_with_a_message(self):
        self.expected.parent.mkdir(parents=True)
        self.expected.write_text("events = [\n")
        rc_, out = self.check()
        self.assertEqual(rc_, 1, out)
        self.assertRegex(out, r"Erwartung\s+FAIL\s+.*not valid TOML")
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
