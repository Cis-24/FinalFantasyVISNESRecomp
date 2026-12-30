"""Tests for ref_scope.py: the reference scope of a route (validation/reference.toml)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
GR = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
import ref_scope  # noqa: E402

ENTRY = """[routes.r99_test]
kinds = ["vram", "fb"]
tags = ["a_start", "a_after"]
ppuw = ["a_start"]
reason = "WRAM follows the lag frames."
[routes.r99_test.skip]
a_victory = "differs: fb 12 px"
"""


class ScopeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.gr = Path(self._tmp.name)
        (self.gr / "validation" / "routes").mkdir(parents=True)
        (self.gr / "validation" / "routes" / "r99_test.txt").write_text(
            "wait 1\ndump a_start\nwait 1\ndump a_victory\ndump a_after\nquit\n")
        self.file = self.gr / "validation" / "reference.toml"

    def tearDown(self):
        self._tmp.cleanup()

    def scope(self, text, route="r99_test"):
        self.file.write_text(text)
        return ref_scope.scope(route, str(self.file), str(self.gr))

    def refused(self, text):
        with self.assertRaises(SystemExit) as e:
            self.scope(text)
        self.assertEqual(e.exception.code, 2)

    def test_route_without_entry_compares_everything(self):
        self.assertIsNone(self.scope(ENTRY, "r98_other"))

    def test_missing_file_compares_everything(self):
        self.assertIsNone(ref_scope.scope("r99_test", str(self.gr / "none.toml"), str(self.gr)))

    def test_entry_lists_the_compared_dumps(self):
        self.assertEqual(self.scope(ENTRY), [("a_start", ["vram", "fb"], True), ("a_after", ["vram", "fb"], False)])

    def test_a_dump_neither_compared_nor_skipped_is_refused(self):
        self.refused(ENTRY.replace('a_victory = "differs: fb 12 px"\n', ""))

    def test_a_dump_both_compared_and_skipped_is_refused(self):
        self.refused(ENTRY + 'a_start = "differs"\n')

    def test_a_dump_the_route_does_not_take_is_refused(self):
        self.refused(ENTRY.replace('"a_after"]', '"a_after", "a_end"]'))

    def test_ppuw_outside_tags_is_refused(self):
        self.refused(ENTRY.replace('ppuw = ["a_start"]', 'ppuw = ["a_victory"]'))

    def test_wram_is_compared_at_the_dumps_named_for_it(self):
        text = ENTRY.replace('ppuw = ["a_start"]', 'ppuw = ["a_start"]\nwram = ["a_after"]')
        self.assertEqual(self.scope(text), [("a_start", ["vram", "fb"], True), ("a_after", ["wram", "vram", "fb"], False)])

    def test_wram_outside_tags_or_beside_the_kind_is_refused(self):
        self.refused(ENTRY.replace('ppuw = ["a_start"]', 'ppuw = ["a_start"]\nwram = ["a_victory"]'))
        self.refused(ENTRY.replace('"vram", "fb"', '"wram", "vram"').replace('ppuw = ["a_start"]', 'ppuw = []\nwram = ["a_start"]'))

    def test_an_entry_without_reason_is_refused(self):
        self.refused(ENTRY.replace('reason = "WRAM follows the lag frames."\n', ""))

    def test_an_unknown_kind_is_refused(self):
        self.refused(ENTRY.replace('"vram", "fb"', '"vram", "pal"'))

    def test_an_unknown_key_is_refused(self):
        self.refused(ENTRY.replace("kinds =", "kind ="))

    def test_a_skip_without_text_is_refused(self):
        self.refused(ENTRY.replace('"differs: fb 12 px"', '""'))

    def test_the_command_prints_mode_and_tags(self):
        self.file.write_text(ENTRY)
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "ref_scope.py"), "r98_other", "--file", str(self.file)],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "mode all\n"))


class RepositoryScopeTest(unittest.TestCase):
    """The checked-in reference.toml accounts for every dump of every route it names."""

    def test_every_entry_matches_its_route(self):
        path = GR / "validation" / "reference.toml"
        if not path.exists():
            self.skipTest("no validation/reference.toml")
        import tomllib
        routes = tomllib.loads(path.read_text(encoding="utf-8")).get("routes", {})
        self.assertTrue(routes)
        for route in routes:
            with self.subTest(route=route):
                s = ref_scope.scope(route, str(path), str(GR))
                self.assertIsNotNone(s)


if __name__ == "__main__":
    unittest.main()
