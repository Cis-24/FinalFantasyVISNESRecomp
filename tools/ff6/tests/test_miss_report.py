"""Tests for miss_report.py: the skipped dispatches it reads from a run's stderr log, where it
takes the coverage captures from, the allowlist checks (issue #20) and the counts file (issue #35)."""
import json
import os
import subprocess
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


class ManifestArgTest(unittest.TestCase):
    def test_relative_on_the_same_drive(self):
        run = os.path.join(mr.GR, "work", "run", "x")
        self.assertFalse(os.path.isabs(mr.manifest_arg(run)))
        self.assertEqual(os.path.normpath(os.path.join(run, mr.manifest_arg(run))), os.path.normpath(mr.MANIFEST))

    def test_absolute_when_the_run_is_on_another_drive(self):
        """Issue #41: relpath raises ValueError between two drives."""
        with mock.patch.object(mr.os.path, "relpath", side_effect=ValueError("path is on mount 'D:'")):
            self.assertEqual(mr.manifest_arg("D:/run"), mr.MANIFEST)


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


class AllowlistTest(unittest.TestCase):
    ENTRY = 'target = 0xC0BEBC\nmx = "M1X0"\nreason = "r"\nresolve = "s"\n'

    def load(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "miss_allowlist.toml"
            p.write_text(text)
            return mr.load_allowlist(str(p))

    def refused(self, text):
        with self.assertRaises(SystemExit) as e:
            self.load(text)
        self.assertIsInstance(e.exception.code, str)
        return e.exception.code

    def test_good_entry(self):
        self.assertEqual(list(self.load("[[miss]]\n" + self.ENTRY)), [(0xC0BEBC, "M1X0")])

    def test_entry_without_target_gets_a_message(self):
        # Issue #20: formatting the missing target as hex raised ValueError instead of the message.
        msg = self.refused('[[miss]]\nmx = "M1X0"\nreason = "r"\n')
        self.assertIn("[[miss]] entry 1", msg)
        self.assertIn("target must be an integer", msg)
        self.assertIn("needs reason and resolve", msg)

    def test_other_malformed_entries(self):
        for text, why in (("[[miss]]\n" + self.ENTRY.replace("M1X0", "m1x0"), "mx must be"),
                          ("[[miss]]\n" + self.ENTRY.replace('resolve = "s"', 'resolve = " "'), "reason and resolve"),
                          ("[[miss]]\n" + self.ENTRY + 'note = "n"\n', "unknown key(s) note"),
                          ("[[miss]\n", "not valid TOML")):
            self.assertIn(why, self.refused(text), text)


class CountsTest(unittest.TestCase):
    """miss_counts.json: written next to the captures, removed when the report stops early."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.run = Path(self._tmp.name) / "run"
        self.run.mkdir()
        (self.run / "miss_counts.json").write_text('{"rom": 99}')   # from an earlier report

    def tearDown(self):
        self._tmp.cleanup()

    def report(self, discoveries):
        ingest = json.dumps({"discoveries": discoveries, "interpreted_instructions": 40,
                             "interpreted_guest_cycles": 80, "warnings": []})
        done = subprocess.CompletedProcess([], 0, stdout=ingest, stderr="")
        with mock.patch.object(mr.subprocess, "run", return_value=done), \
             mock.patch.object(mr, "load_symbols", return_value={}), \
             mock.patch.object(mr, "ALLOWLIST", str(Path(self._tmp.name) / "none.toml")), \
             mock.patch.object(sys, "argv", ["miss_report.py", str(self.run)]), \
             mock.patch("sys.stdout"):
            with self.assertRaises(SystemExit) as e:
                mr.main()
        return e.exception.code

    def counts(self):
        return json.loads((self.run / "miss_counts.json").read_text())

    def test_counts_of_a_clean_run(self):
        (self.run / "route_s1.json").write_text("{}")
        ram = {"target_pc24": "7E1234", "entry_mx": "M1X1", "observed_hits": 1}
        self.assertEqual(self.report([ram]), 0)
        self.assertEqual(self.counts(), {"discoveries": 1, "rom": 0, "allowlist": 0, "wram": 1, "interpreted": 40})

    def test_counts_with_a_rom_miss(self):
        (self.run / "route_s1.json").write_text("{}")
        rom = {"target_pc24": "C0BEBC", "entry_mx": "M1X0", "observed_hits": 3, "fallback_reason": "x",
               "site_kind": "call_gap", "emulation": 0, "site_pc24": "C00000"}
        self.assertEqual(self.report([rom]), 1)
        self.assertEqual(self.counts()["rom"], 1)

    def test_a_report_that_stops_early_leaves_no_counts(self):
        self.assertTrue(self.report([]))      # no captures in the run directory
        self.assertFalse((self.run / "miss_counts.json").exists())


if __name__ == "__main__":
    unittest.main()
