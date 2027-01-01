"""Tests for compare_replay.py: dumps repeated after a save state was loaded (issue #23)."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compare_replay as cr  # noqa: E402


class CompareReplayTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.run = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def dump(self, tag, **change):
        for kind in cr.KINDS:
            data = change.get(kind.split(".")[0], b"0123456789")
            if data is not None:
                (self.run / (tag + "." + kind)).write_bytes(data)

    def check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cr.main([str(self.run)])
        return rc, out.getvalue()

    def test_equal_dumps_pass(self):
        for tag in ("beam", "beam__2", "beam__3", "field", "field__2", "menu"):
            self.dump(tag)
        self.assertEqual(self.check(), (0, "replay: 3 of 3 repeated dumps equal\n"))

    def test_one_changed_byte_fails_in_every_kind(self):
        for kind in cr.KINDS:
            with self.subTest(kind):
                self.dump("beam")
                self.dump("beam__2", **{kind.split(".")[0]: b"01234x6789"})
                rc, out = self.check()
                self.assertEqual(rc, 1)
                self.assertIn("beam__2: %s differs from beam in 1 bytes, first at $5" % kind, out)
                self.assertIn("replay: 0 of 1 repeated dumps equal", out)

    def test_a_different_length_fails(self):
        self.dump("beam")
        self.dump("beam__2", info=b"012345678")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("info.json has 9 bytes, beam has 10", out)

    def test_a_missing_file_fails(self):
        self.dump("beam")
        self.dump("beam__2", fb=None)
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("beam__2.fb.bgrx is missing", out)

    def test_a_missing_first_dump_fails(self):
        self.dump("beam__2")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("beam.wram.bin is missing", out)

    def test_a_run_without_a_repeated_dump_fails(self):
        # Dump tags of other routes that only look alike: judge1_a, judge1_b.
        self.dump("judge1_a")
        self.dump("judge1_b")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("no repeated dump", out)

    def test_a_missing_directory_is_an_error(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cr.main([str(self.run / "none")]), 2)


if __name__ == "__main__":
    unittest.main()
