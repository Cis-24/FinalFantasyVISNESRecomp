"""Tests for route_check.py: which script lines both parsers read the same way."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import route_check as rc

ROUTES = Path(__file__).resolve().parents[3] / "validation" / "routes"


class LineTest(unittest.TestCase):
    def reasons(self, text):
        return [reason for _, reason in rc.check_text(text)]

    def assertClean(self, text):
        self.assertEqual(rc.check_text(text), [], text)

    def assertFinding(self, text, part):
        found = self.reasons(text)
        self.assertEqual(len(found), 1, (text, found))
        self.assertIn(part, found[0])

    def test_odd_poke_data_is_a_finding(self):
        # Issue #25: the host's ParseHexBytes returns NULL for an odd length, and the poke
        # branch skips the line without a message (r15 to r21 had 50 such lines).
        self.assertFinding("poke 00BE 109\n", "odd number of hex digits")
        self.assertFinding("pokefor 00BE 101 5\n", "odd number of hex digits")
        self.assertFinding("forcepoke 3220 0\n", "odd number of hex digits")

    def test_valid_lines(self):
        self.assertClean("# comment\n\nwait 20\npress a 2\npress down+a\npress up,b|x 3\n"
                         "poke 00BE 09\npokefor 3220 00 300\nforcepoke 201F 01\n"
                         "until 7BC2 == 38 300\nuntil 0082 != 13\nuntil16 1501 == 0182 1200\n"
                         "dump ai_start\nreset\nquit   # end\n")

    def test_line_endings_do_not_matter(self):
        self.assertClean("wait 20\r\npoke 00BE 09\r\nquit\r\n")

    def test_poke_past_wram(self):
        self.assertFinding("poke 1FFFF 0000\n", "ends past")
        self.assertClean("poke 1FFFE 0000\n")

    def test_poke_needs_hex(self):
        self.assertFinding("poke 00BE 0G\n", "not hex")
        self.assertFinding("poke 0x00BE 09\n", "not hex")
        self.assertFinding("poke 00BE\n", "missing operand")

    def test_pokefor_needs_its_frame_count(self):
        # The oracle refuses a pokefor without a count; the host takes 1.
        self.assertFinding("pokefor 00BE 09\n", "missing operand")
        self.assertFinding("pokefor 00BE 09 0\n", "below 1")

    def test_until(self):
        self.assertFinding("until 7BC2 = 38\n", "operator")
        self.assertFinding("until 7BC2 == 138\n", "does not fit 8 bit")
        self.assertFinding("until16 1501 == 10182\n", "does not fit 16 bit")
        self.assertFinding("until16 1FFFF == 00\n", "ends past")
        self.assertFinding("until 7BC2 == 38 -1\n", "not a decimal")
        self.assertFinding("until 7BC2 ==\n", "missing operand")

    def test_buttons(self):
        self.assertFinding("press A 2\n", "unknown button 'A'")
        self.assertFinding("press a+ 2\n", "empty button")
        self.assertFinding("press p2:right\n", "host only")
        self.assertFinding("press a 0\n", "below 1")

    def test_numbers_are_decimal(self):
        self.assertFinding("wait -3\n", "not a decimal")
        self.assertFinding("wait 1A\n", "not a decimal")

    def test_commands(self):
        self.assertFinding("Press a\n", "not lower case")
        self.assertFinding("pres a\n", "unknown command")
        self.assertFinding("turbo on\n", "no effect on the reference oracle")
        self.assertFinding("loadstate 1\n", "no effect on the reference oracle")

    def test_save_states_need_a_host_only_route(self):
        self.assertFinding("savestate 1\n", "no effect on the reference oracle")
        self.assertFinding("# host only:\nsavestate 1\n", "no effect on the reference oracle")
        self.assertClean("# host only: no reference\nsavestate 1\nwait 5\nloadstate 1\nquit\n")
        self.assertFinding("# host only: no reference\nturbo on\n", "no effect on the reference oracle")

    def test_state_slots(self):
        mark = "# host only: no reference\n"
        self.assertClean(mark + "savestate 0\nsavestate 15\nloadstate 15\nloadstate 0\n")
        self.assertFinding(mark + "savestate\n", "missing operand")
        self.assertFinding(mark + "savestate 16\n", "slot 16 is above 15")
        self.assertFinding(mark + "savestate x\n", "not a decimal")
        self.assertFinding(mark + "savestate 1 2\n", "extra operand '2'")

    def test_a_slot_is_saved_before_it_is_loaded(self):
        mark = "# host only: no reference\n"
        self.assertFinding(mark + "loadstate 1\n", "slot 1 is loaded before the route saves it")
        self.assertFinding(mark + "savestate 2\nloadstate 1\n", "slot 1 is loaded before")
        self.assertFinding(mark + "loadstate 1\nsavestate 1\n", "slot 1 is loaded before")

    def test_extra_operands(self):
        self.assertFinding("press a 2 5\n", "extra operand '5'")
        self.assertFinding("poke 00BE 09 5\n", "extra operand")
        self.assertFinding("quit now\n", "extra operand")

    def test_dump_tag(self):
        self.assertFinding("dump a/b\n", "path separator")
        self.assertFinding("dump " + "t" * 64 + "\n", "longer than 63")

    def test_long_line(self):
        # The host reads 255 bytes per fgets; a longer line, comment included, is split and its
        # rest becomes a command line of its own.
        self.assertClean("#" * 254 + "\n")
        found = rc.check_text("#" * 250 + " poke 00BE 09\n")
        self.assertEqual([n for n, _ in found], [1])
        self.assertIn("more than 254", found[0][1])

    def test_line_numbers(self):
        found = rc.check_text("wait 1\npoke 00BE 101\nquit\npoke 00BE 111\n")
        self.assertEqual([n for n, _ in found], [2, 4])


class MainTest(unittest.TestCase):
    def run_main(self, *texts):
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for i, t in enumerate(texts):
                p = Path(d) / ("r%02d.txt" % i)
                p.write_text(t, encoding="utf-8")
                paths.append(str(p))
            out = io.StringIO()
            with redirect_stdout(out):
                code = rc.main(paths)
            return code, out.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.run_main("quit\n")[0], 0)
        code, out = self.run_main("quit\n", "poke 00BE 101\nquit\n")
        self.assertEqual(code, 1)
        self.assertRegex(out, r"r01\.txt:1: data '101'")
        self.assertIn("2 file(s), 1 finding(s)", out)

    def test_missing_file(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(rc.main(["does/not/exist.txt"]), 2)


@unittest.skipUnless(ROUTES.is_dir(), "needs validation/routes")
class RoutesTest(unittest.TestCase):
    def test_every_route_is_clean(self):
        routes = sorted(ROUTES.glob("*.txt"))
        self.assertTrue(routes)
        for p in routes:
            self.assertEqual(rc.check_text(p.read_text(encoding="utf-8")), [], p.name)


if __name__ == "__main__":
    unittest.main()
