"""Tests for regress_check.py: which script events of a run log it compares."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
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


if __name__ == "__main__":
    unittest.main()
