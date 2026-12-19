"""Tests for tools/ff6/routes: every generated route of validation/routes is what its generator writes
(issue #27). The generators that read the ROM are skipped without one."""
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROUTES = Path(__file__).resolve().parents[1] / "routes"
sys.path.insert(0, str(ROUTES))
import make_routes as mr
import route_env


class MakeRoutesTest(unittest.TestCase):
    def test_every_route_equals_its_generator(self):
        have_rom = os.path.isfile(route_env.ROM)
        result = mr.check([r for r in mr.TABLE if have_rom or not mr.needs_rom(r)])
        self.assertEqual({r: m for r, m in result.items() if m}, {})

    def test_every_route_that_names_a_generator_is_in_the_table(self):
        for path in Path(route_env.ROUTES).glob("r*.txt"):
            m = re.search(r"^# (?:Generated|Erzeugt) .*", path.read_text(encoding="utf-8"), re.M)
            if m:
                gen = mr.TABLE[path.name[:3]][0]
                self.assertIn(f"tools/ff6/routes/{gen}.py", m[0], path.name)

    def test_the_table_and_the_files_agree(self):
        self.assertEqual({p.stem for p in ROUTES.glob("*_gen.py")}, {g for g, _, _ in mr.TABLE.values()})
        order = list(mr.TABLE)
        for route, base in mr.BASED_ON.items():
            if base in order:
                self.assertLess(order.index(base), order.index(route))
        for p in ROUTES.glob("r*_gen.py"):      # a base in the code is a base in the table
            for base in re.findall(r"ROUTES \+ '(r\d\d)_", p.read_text(encoding="utf-8")):
                self.assertEqual(mr.BASED_ON.get(p.name[:3]), base, p.name)

    def test_draft_options_in_the_environment_do_not_reach_the_route(self):
        with mock.patch.dict(os.environ, R43_B1="18", R43_DBG="8"):
            self.assertIsNone(mr.check(["r43"])["r43"])

    def test_a_changed_route_and_a_failing_generator_are_reported(self):
        with mock.patch.object(mr, "path_of", return_value=str(ROUTES / "r14_header.txt")):
            self.assertIn("differs", mr.check(["r14"])["r14"])
        with mock.patch.dict(mr.TABLE, r16=("r16_gen", ["missing.json", mr.OUT], "")):
            self.assertIn("missing.json", mr.check(["r16"])["r16"])


if __name__ == "__main__":
    unittest.main()
