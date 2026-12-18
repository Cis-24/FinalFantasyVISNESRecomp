"""Tests for mask_config.py: the checks of validation/masks.toml (issues #10 and #20), and the
versioned file against the route files."""
import os
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import mask_config as mc
import ref_scope

GOOD = {
    "mask": 'file = "wram"\nstart = 1\nend = 2\n',
    "fb_green": "",
    "fb_step": 'channel = "g"\nlines = [1, 2]\n',
    "ppuw": "reg = [0x2111]\nfirst = 1\nlast = 2\n",
}
COMMON = 'routes = ["r01"]\ntags = ["t"]\nreason = "x"\n'


def entry(table, body=None, common=COMMON):
    return f"[[{table}]]\n{GOOD[table] if body is None else body}{common}"


class ParseTest(unittest.TestCase):
    def problem(self, text):
        with self.assertRaises(mc.ConfigError) as e:
            mc.parse(text)
        return str(e.exception)

    def test_good_entries_of_every_table(self):
        cfg = mc.parse("".join(entry(t) for t in GOOD))
        self.assertEqual({t: len(v) for t, v in cfg.items()}, {t: 1 for t in GOOD})

    def test_rect_mask(self):
        self.assertEqual(len(mc.parse(entry("mask", 'file = "fb"\nrect = [0, 0, 255, 223]\n'))["mask"]), 1)

    def test_every_table_needs_routes_tags_and_reason(self):
        for t in GOOD:
            for key in ("routes", "tags", "reason"):
                common = "".join(s + "\n" for s in COMMON.splitlines() if not s.startswith(key))
                self.assertIn(key, self.problem(entry(t, common=common)), (t, key))

    def test_an_unknown_key_is_refused(self):
        # A misspelt `tag` would otherwise leave the entry with no tag filter of its own.
        self.assertIn("unknown key(s) tag", self.problem(entry("mask", 'file = "wram"\nstart = 1\nend = 2\ntag = ["u"]\n')))

    def test_route_ids(self):
        self.assertIn("routes", self.problem(entry("mask", common='routes = ["r01_boot"]\ntags = ["t"]\nreason = "x"\n')))
        self.assertIn("routes", self.problem(entry("mask", common='routes = []\ntags = ["t"]\nreason = "x"\n')))

    def test_mask_ranges(self):
        for body, why in (('file = "wram"\nstart = 3\nend = 2\n', "start <= end"),
                          ('file = "wram"\nstart = 1\n', "start <= end"),
                          ('file = "pal"\nstart = 1\nend = 2\n', "file must be"),
                          ('file = "wram"\nrect = [0, 0, 1, 1]\n', "fb only"),
                          ('file = "fb"\nrect = [0, 0, 256, 1]\n', "x1 < 256"),
                          ('file = "fb"\nrect = [0, 0, 1]\n', "rect must be"),
                          ('file = "fb"\nstart = 1\nend = 2\nrect = [0, 0, 1, 1]\n', "not both")):
            self.assertIn(why, self.problem(entry("mask", body)), body)

    def test_fb_step_and_ppuw_fields(self):
        self.assertIn("channel", self.problem(entry("fb_step", 'channel = "x"\nlines = [1, 2]\n')))
        self.assertIn("lines", self.problem(entry("fb_step", 'channel = "g"\nlines = [2, 1]\n')))
        self.assertIn("reg", self.problem(entry("ppuw", "reg = []\nfirst = 1\nlast = 2\n")))
        self.assertIn("first <= last", self.problem(entry("ppuw", "reg = [1]\nfirst = 3\nlast = 2\n")))

    def test_unknown_tables_and_bad_toml(self):
        self.assertIn("unknown table(s) maks", self.problem("[[maks]]\nfile = 1\n"))
        self.assertIn("not valid TOML", self.problem("[[mask]\n"))
        self.assertIn("array of tables", self.problem("[mask]\nfile = 1\n"))

    def test_the_message_names_the_entry(self):
        text = entry("mask") + entry("mask", common='routes = ["r01"]\ntags = []\nreason = "second one"\n')
        self.assertIn("[[mask]] entry 2 ('second one')", self.problem(text))

    def test_select(self):
        cfg = mc.parse(entry("mask") + entry("mask", common='routes = ["r02"]\ntags = ["t"]\nreason = "y"\n'))
        self.assertEqual([e["reason"] for e in mc.select(cfg["mask"], "r01_boot_title", "t")], ["x"])
        self.assertEqual([e["reason"] for e in mc.select(cfg["mask"], "r02", "t")], ["y"])
        self.assertEqual(mc.select(cfg["mask"], "r01", "u"), [])


class RepositoryMasksTest(unittest.TestCase):
    """validation/masks.toml: every entry names routes that exist and tags that one of them dumps."""

    def test_versioned_masks(self):
        gr = TOOLS.parents[1]
        with open(gr / "validation" / "masks.toml", encoding="utf-8") as f:
            cfg = mc.parse(f.read())
        routes = {p.stem.split("_")[0]: p.stem for p in (gr / "validation" / "routes").glob("*.txt")}
        dumps = {rid: set(ref_scope.route_dumps(r, gr=str(gr))) for rid, r in routes.items()}
        problems = []
        for table, entries in cfg.items():
            for n, e in enumerate(entries, 1):
                missing = [r for r in e["routes"] if r not in routes]
                stray = [t for t in e["tags"] if not any(t in dumps.get(r, ()) for r in e["routes"])]
                if missing or stray:
                    problems.append(f"[[{table}]] {n}: unknown routes {missing}, tags no route dumps {stray}")
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
