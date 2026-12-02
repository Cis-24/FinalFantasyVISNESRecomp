"""Tests for miss_report.py: the skipped dispatches it reads from a run's stderr log, and where it
takes the coverage captures from."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import miss_report as mr


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.run, self.other = root / "run", root / "other"
        self.run.mkdir()
        # An earlier session in another directory, laid out like the interactive default.
        self.default = root / "snesrecomp-coverage" / "finalfantasyvi"
        for d in (self.other, self.default):
            d.mkdir(parents=True)
            (d / "old_s1.json").write_text("{}")
            (d / "old_s1.jsonl").write_text("")
        self.env = mock.patch.dict(os.environ, {"LOCALAPPDATA": str(root)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self._tmp.cleanup()

    def test_a_run_without_captures_fails_and_copies_nothing(self):
        with self.assertRaises(SystemExit) as e:
            mr.ensure_captures(str(self.run), None)
        self.assertTrue(e.exception.code)
        self.assertEqual(list(self.run.iterdir()), [])

    def test_the_run_dir_captures_are_used(self):
        (self.run / "route_s7.json").write_text("{}")
        self.assertEqual(mr.ensure_captures(str(self.run), str(self.other)), ["route_s7.json"])
        self.assertEqual(sorted(p.name for p in self.run.iterdir()), ["route_s7.json"])

    def test_capture_dir_is_the_explicit_fallback(self):
        self.assertEqual(mr.ensure_captures(str(self.run), str(self.other)), ["old_s1.json"])
        self.assertEqual(sorted(p.name for p in self.run.iterdir()), ["old_s1.json", "old_s1.jsonl"])


class SkippedDispatchTest(unittest.TestCase):
    def test_dispatch_oob_line(self):
        # The line snesrecomp patch 0015 prints in every build; the wound handler case of r05.
        lines = ["[dispatch-oob] first hit site=$C243AC value=$004600 frame=12408 "
                 "(target missing from the generated dispatch; ...)\n"]
        self.assertEqual(mr.skipped_dispatches(lines), [("dispatch-oob", 0xC243AC, 0x4600, 12408)])

    def test_unresolved_abandon_line_has_no_value(self):
        lines = ["[unresolved-abandon] first hit site=$C0FFEE frame=7 entry_s=$15F0 hrv=2 "
                 "(handler side effects SKIPPED -- authorize this dispatch)\n"]
        self.assertEqual(mr.skipped_dispatches(lines), [("unresolved-abandon", 0xC0FFEE, None, 7)])

    def test_other_lines_are_ignored(self):
        lines = ["exit: script quit after 13903 frames\n",
                 "  [dispatch-oob] first hit site=$C243AC value=$004600 frame=1\n",
                 "[dispatch-oob] later hit site=$C243AC value=$004600 frame=1\n"]
        self.assertEqual(mr.skipped_dispatches(lines), [])


if __name__ == "__main__":
    unittest.main()
