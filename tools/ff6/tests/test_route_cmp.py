"""Tests for the dead-stack rule of the co-sim's route comparison (cosim/route_cmp.py, issue #19)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cosim"))
import route_cmp as rcmp


class ClassifyTest(unittest.TestCase):
    def test_at_or_below_both_stack_pointers_is_dead(self):
        dead, beam, live = rcmp.classify([0x1508, 0x15E0, 0x15EC], 0x15EC, 0x15F0)
        self.assertEqual((dead, beam, live), ([0x1508, 0x15E0, 0x15EC], [], []))

    def test_the_lower_stack_pointer_decides(self):
        # Above the stack pointer of one side the byte is live on that side.
        dead, _, live = rcmp.classify([0x15ED, 0x15F0], 0x15EC, 0x15F0)
        self.assertEqual((dead, live), ([], [0x15ED, 0x15F0]))

    def test_outside_the_stack_area_is_live(self):
        # $1500-$1507 hold the NMI and IRQ jumps; a stack pointer above $15FF changes nothing.
        dead, _, live = rcmp.classify([0x1507, 0x1600, 0x0100], 0x1700, 0x1700)
        self.assertEqual((dead, live), ([], [0x1507, 0x1600, 0x0100]))
        dead, _, live = rcmp.classify([0x15FF], 0x1700, 0x1700)
        self.assertEqual((dead, live), ([0x15FF], []))

    def test_the_load_gauge_and_its_copy_are_beam(self):
        dead, beam, live = rcmp.classify([0x0630, 0x0632, 0xF231, 0x0633], 0x15FF, 0x15FF)
        self.assertEqual((dead, beam, live), ([], [0x0630, 0x0632, 0xF231], [0x0633]))


if __name__ == "__main__":
    unittest.main()
