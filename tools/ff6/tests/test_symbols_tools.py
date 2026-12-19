"""Tests for symbols_sync.py and promote_misses.py (issue #19).

Both write files under the repository, so they run as copies in a temporary layout with a small
symbols.toml, import file, override file and run directory.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
HEAD = "# head of symbols.toml\n[options]\nx = 1\n"
IMPORT = """[[func]]
name = "Alpha"
addr = "1000"
bank = 0xc0
entry_m = 1

[[func]]
name = "CreateThread"
addr = "2000"
bank = 0xc0

[[func]]
name = "Locked"
addr = "3000"
bank = 0xc1
"""
HAND = """# hand part
[[func]]
name = "Alpha"
addr = "1000"
bank = 0xc0
emit = true
note = "hand"

[[func]]
name = "Locked"
addr = "3000"
bank = 0xc1
emit = false
"""


class Layout:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.gr = Path(self._tmp.name) / "gr"
        ff6 = self.gr / "tools" / "ff6"
        ff6.mkdir(parents=True)
        (self.gr / "recomp").mkdir()
        for tool in ("symbols_sync.py", "promote_misses.py"):
            shutil.copy(TOOLS / tool, ff6)
        (ff6 / "symbols_import.toml").write_text(IMPORT, newline="\n")
        (ff6 / "symbols_overrides.toml").write_text(HAND, newline="\n")
        (self.gr / "recomp" / "symbols.toml").write_text(HEAD + "\n[[func]]\nname = \"Old\"\naddr = \"9\"\nbank = 0\n",
                                                         newline="\n")

    def tearDown(self):
        self._tmp.cleanup()

    def tool(self, name, *args):
        r = subprocess.run([sys.executable, "-I", str(self.gr / "tools" / "ff6" / name), *args],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def symbols(self):
        text = (self.gr / "recomp" / "symbols.toml").read_text()
        return text, {(f["bank"], f["addr"]): f for f in tomllib.loads(text)["func"]}


class SymbolsSyncTest(Layout, unittest.TestCase):
    def test_overrides_win_and_the_head_stays(self):
        out = self.tool("symbols_sync.py")
        self.assertIn("aktualisiert (3 Funktionen)", out)
        text, funcs = self.symbols()
        self.assertTrue(text.startswith(HEAD))
        self.assertEqual(funcs[(0xc0, "1000")], {"name": "Alpha", "addr": "1000", "bank": 0xc0, "entry_m": 1,
                                                 "emit": True, "note": "hand"})
        self.assertNotIn((0, "9"), funcs)

    def test_a_clashing_name_gets_a_suffix(self):
        self.tool("symbols_sync.py")
        self.assertEqual(self.symbols()[1][(0xc0, "2000")]["name"], "CreateThread_ff6")

    def test_a_second_run_changes_nothing(self):
        self.tool("symbols_sync.py")
        self.assertIn("unveraendert", self.tool("symbols_sync.py"))


class PromoteMissesTest(Layout, unittest.TestCase):
    def run_dir(self, discoveries):
        run = Path(self._tmp.name) / "run"
        run.mkdir()
        (run / "ingest.json").write_text(json.dumps({"discoveries": discoveries}))
        return str(run)

    @staticmethod
    def miss(target, kind="call_gap", mx="M1X0", hits=1):
        return {"target_pc24": target, "site_kind": kind, "entry_mx": mx, "observed_hits": hits}

    def block(self):
        text = (self.gr / "tools" / "ff6" / "symbols_overrides.toml").read_text()
        self.assertTrue(text.startswith(HAND.rstrip()), text[:200])
        return text[text.index("# >>> BEGIN"):]

    def test_call_gaps_are_promoted_with_the_most_frequent_width(self):
        run = self.run_dir([self.miss("C04000", mx="M0X0", hits=2), self.miss("C04000", mx="M1X1", hits=5)])
        self.tool("promote_misses.py", run)
        block = self.block()
        self.assertIn('name = "Sub_C04000"\naddr = "4000"\nbank = 0xc0\nemit = true\nentry_m = 1\nentry_x = 1\n'
                      'note = "Promoted from a miss (promote_misses.py)"', block)
        self.assertIn((0xc0, "4000"), self.symbols()[1])          # symbols_sync ran

    def test_other_landings_wram_and_locked_targets_are_not_promoted(self):
        self.tool("symbols_sync.py")              # Alpha's name is then in symbols.toml
        run = self.run_dir([self.miss("C05000", kind="goto_gap"), self.miss("7E1234"), self.miss("C13000"),
                            self.miss("C01000")])
        out = self.tool("promote_misses.py", run)
        block = self.block()
        self.assertNotIn('addr = "5000"', block)
        self.assertNotIn('addr = "1234"', block)
        self.assertNotIn('addr = "3000"', block)   # emit = false by hand
        self.assertIn('name = "Alpha"', block)    # a known target keeps its name
        self.assertIn("landings skipped: C05000", out)

    def test_the_block_keeps_earlier_promotions(self):
        self.tool("promote_misses.py", self.run_dir([self.miss("C04000")]))
        shutil.rmtree(Path(self._tmp.name) / "run")
        self.tool("promote_misses.py", self.run_dir([self.miss("C06000")]))
        block = self.block()
        self.assertIn('addr = "4000"', block)
        self.assertIn('addr = "6000"', block)
        self.assertEqual(block.count("# >>> BEGIN"), 1)

    def test_a_carried_over_entry_stays_as_it_was(self):
        """Issue #17: its note must not change because this run did not observe the target."""
        self.tool("promote_misses.py", self.run_dir([self.miss("C04000", mx="M0X1", hits=7)]))
        before = self.block()
        shutil.rmtree(Path(self._tmp.name) / "run")
        self.tool("promote_misses.py", self.run_dir([]))
        self.assertEqual(self.block(), before)


if __name__ == "__main__":
    unittest.main()
