"""Tests for the comparison helpers: HDMAEN collapsing (compare_ppuw), rect masks (compare_dumps),
how both tools treat a file that only one side has, and which masks apply to a dump (issue #10)."""
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import compare_dumps as cd
import compare_ppuw as cp


class CollapseTest(unittest.TestCase):
    def test_repeated_hdmaen_counts_once(self):
        ws = [(0x420C, 0x00), (0x2100, 0x0F), (0x420C, 0x00), (0x420C, 0x00), (0x420C, 0x00), (0x420C, 0xFE)]
        out, n = cp.collapse_hdmaen(ws)
        self.assertEqual(out, [(0x420C, 0x00), (0x2100, 0x0F), (0x420C, 0x00), (0x420C, 0xFE)])
        self.assertEqual(n, 2)

    def test_other_registers_and_values_stay(self):
        # Scroll registers are double-write latches: two equal writes are two halves, never collapsed.
        ws = [(0x210D, 0x30), (0x210D, 0x30), (0x420C, 0x00), (0x420C, 0x80)]
        out, n = cp.collapse_hdmaen(ws)
        self.assertEqual(out, ws)
        self.assertEqual(n, 0)


class RectMaskTest(unittest.TestCase):
    MASKS = [
        {"file": "fb", "rect": [10, 2, 12, 3], "routes": ["r01"], "tags": ["a"], "reason": "x"},
        {"file": "fb", "start": 5, "end": 6, "routes": ["r01"], "tags": ["a", "b"], "reason": "y"},
        {"file": "wram", "start": 0x10, "end": 0x11, "routes": ["r01", "r02"], "tags": ["a"], "reason": "z"},
    ]

    def test_rect_expands_per_row(self):
        r = cd.mask_ranges(self.MASKS, "fb", "r01", "a")
        self.assertIn((2 * 256 + 10, 2 * 256 + 12), r)
        self.assertIn((3 * 256 + 10, 3 * 256 + 12), r)
        self.assertIn((5, 6), r)
        self.assertEqual(len(r), 3)

    def test_tags_filter(self):
        self.assertEqual(cd.mask_ranges(self.MASKS, "fb", "r01", "b"), [(5, 6)])
        self.assertEqual(cd.mask_ranges(self.MASKS, "wram", "r01", "a"), [(0x10, 0x11)])

    def test_routes_filter(self):
        # Issue #10: a tag alone is shared by many routes; the route decides as well.
        self.assertEqual(cd.mask_ranges(self.MASKS, "fb", "r02", "a"), [])
        self.assertEqual(cd.mask_ranges(self.MASKS, "wram", "r02_other_name", "a"), [(0x10, 0x11)])
        self.assertEqual(cd.mask_ranges(self.MASKS, "wram", "r03", "a"), [])

    def test_flags_mark_exactly_the_ranges(self):
        """mask_flags (issue #22) says for each position what a scan of the ranges says."""
        for kind, tag in (("fb", "a"), ("fb", "b"), ("wram", "a"), ("wram", "b")):
            r = cd.mask_ranges(self.MASKS, kind, "r01", tag)
            size = 256 * 224
            flags = cd.mask_flags(self.MASKS, kind, "r01", tag, size)
            self.assertEqual(len(flags), size)
            self.assertEqual([i for i, f in enumerate(flags) if f],
                             [i for i in range(size) if any(s <= i <= e for s, e in r)])


def bmp(w=2, h=2):
    """A black 24-bit BMP without compression, as the dumps write it."""
    stride = (w * 3 + 3) & ~3
    px = bytes(stride * h)
    return (b"BM" + struct.pack("<IHHI", 54 + len(px), 0, 0, 54)
            + struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(px), 0, 0, 0, 0) + px)


class MissingFileTest(unittest.TestCase):
    """A file the reference has and the run lacks fails; one the reference lacks is skipped."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.ref, self.run = root / "ref", root / "run"
        self.ref.mkdir(); self.run.mkdir()
        self.no_masks = str(root / "no_masks.toml")

    def tearDown(self):
        self._tmp.cleanup()

    def put(self, side, name, data):
        (side / name).write_bytes(data)

    def dumps(self, *extra):
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "compare_dumps.py"), str(self.ref),
                            str(self.run), "t", "--route", "r01", "--masks", self.no_masks, *extra],
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def ppuw(self):
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "compare_ppuw.py"), str(self.ref),
                            str(self.run), "t", "--route", "r01", "--masks", self.no_masks],
                           capture_output=True, text=True)
        return r.returncode, r.stdout

    def test_equal_dumps_pass_with_an_fb_line(self):
        for side in (self.ref, self.run):
            self.put(side, "t.wram.bin", b"\1\2"); self.put(side, "t.fb.bmp", bmp())
        rc, out = self.dumps()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"(?m)^fb: 0 ")

    def test_memory_kind_missing_in_the_run_fails(self):
        for side in (self.ref, self.run):
            self.put(side, "t.wram.bin", b"\1\2")
        self.put(self.ref, "t.vram.bin", b"\3")
        rc, out = self.dumps()
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"(?m)^vram: ")

    def test_framebuffer_missing_in_the_run_fails(self):
        for side in (self.ref, self.run):
            self.put(side, "t.wram.bin", b"\1\2")
        self.put(self.ref, "t.fb.bmp", bmp())
        rc, out = self.dumps()
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"(?m)^fb: ")

    def test_files_missing_in_the_reference_are_skipped(self):
        self.put(self.ref, "t.wram.bin", b"\1\2")
        self.put(self.run, "t.wram.bin", b"\1\2")
        self.put(self.run, "t.vram.bin", b"\3")
        self.put(self.run, "t.fb.bmp", bmp())
        rc, out = self.dumps()
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"(?m)^vram: ")
        self.assertRegex(out, r"(?m)^fb: ")

    def test_kinds_leave_the_other_kinds_out(self):
        # The reference scope of a battle route compares video memory and the picture, not WRAM.
        self.put(self.ref, "t.wram.bin", b"\1\2"); self.put(self.run, "t.wram.bin", b"\1\3")
        for side in (self.ref, self.run):
            self.put(side, "t.vram.bin", b"\4"); self.put(side, "t.fb.bmp", bmp())
        rc, out = self.dumps("--kinds", "vram,fb")
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"(?m)^wram: not compared")
        self.assertRegex(out, r"(?m)^vram: 0 ")
        self.assertRegex(out, r"(?m)^fb: 0 ")
        rc, out = self.dumps()
        self.assertEqual(rc, 1, out)

    def test_kinds_still_fail_on_a_named_kind(self):
        for side in (self.ref, self.run):
            self.put(side, "t.wram.bin", b"\1\2")
        self.put(self.ref, "t.vram.bin", b"\4"); self.put(self.run, "t.vram.bin", b"\5")
        rc, out = self.dumps("--kinds", "vram")
        self.assertEqual(rc, 1, out)

    def test_a_named_kind_missing_in_the_reference_fails(self):
        # Without --kinds a kind the reference lacks is skipped; a scope that names it must not pass.
        for side in (self.ref, self.run):
            self.put(side, "t.wram.bin", b"\1\2")
        self.put(self.run, "t.fb.bmp", bmp())
        rc, out = self.dumps("--kinds", "fb")
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"(?m)^fb: missing in the reference")

    def test_unknown_kind_stops(self):
        rc, out = self.dumps("--kinds", "fb,pal")
        self.assertNotEqual(rc, 0)
        self.assertIn("--kinds", out)

    def test_ppu_writes_missing_in_the_run_fail(self):
        self.put(self.ref, "t.ppuw.tsv", b"")
        rc, out = self.ppuw()
        self.assertEqual(rc, 1, out)

    def test_ppu_writes_missing_in_the_reference_are_skipped(self):
        self.put(self.run, "t.ppuw.tsv", b"")
        rc, out = self.ppuw()
        self.assertEqual(rc, 0, out)


def bmp_px(rows):
    """A 24-bit BMP from rows of (r, g, b) pixels, top row first (stored bottom-up like the dumps)."""
    w, h = len(rows[0]), len(rows)
    stride = (w * 3 + 3) & ~3
    px = b"".join(bytes(c for r, g, b in row for c in (b, g, r)).ljust(stride, b"\0") for row in reversed(rows))
    return (b"BM" + struct.pack("<IHHI", 54 + len(px), 0, 0, 54)
            + struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(px), 0, 0, 0, 0) + px)


class FbCase:
    """Two 2x3 frame buffers against an RGB565 reference that differ in one pixel."""
    BASE = (64, 64, 64)

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.ref, self.run = root / "ref", root / "run"
        self.ref.mkdir(); self.run.mkdir()
        self.masks = root / "masks.toml"
        (self.ref / "t.info.json").write_text('{"fb_core_pixel_format": "RGB565"}')

    def tearDown(self):
        self._tmp.cleanup()

    def compare(self, run_px, line=1, entry=None):
        rows = [[self.BASE, self.BASE] for _ in range(3)]
        (self.ref / "t.fb.bmp").write_bytes(bmp_px(rows))
        rows[line][0] = run_px
        (self.run / "t.fb.bmp").write_bytes(bmp_px(rows))
        self.masks.write_text(entry if entry is not None else
                              '[[fb_step]]\nchannel = "b"\nlines = [1, 1]\nroutes = ["r01"]\ntags = ["t"]\n'
                              'reason = "x"\n')
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "compare_dumps.py"), str(self.ref), str(self.run),
                            "t", "--route", "r01", "--masks", str(self.masks)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


class FbStepTest(FbCase, unittest.TestCase):
    """[[fb_step]]: one 5-bit step in the named channel, in the named lines, for the named tags only."""

    def test_one_step_in_the_channel_is_tolerated(self):
        for b in (56, 72):   # one 5-bit step down and up
            rc, out = self.compare((64, 64, b))
            self.assertEqual(rc, 0, out)
            self.assertIn("1 tolerated (one step, fb_step)", out)

    def test_two_steps_fail(self):
        rc, out = self.compare((64, 64, 80))
        self.assertEqual(rc, 1, out)

    def test_another_channel_fails(self):
        rc, out = self.compare((64, 72, 64))
        self.assertEqual(rc, 1, out)

    def test_a_second_channel_fails(self):
        rc, out = self.compare((72, 64, 72))
        self.assertEqual(rc, 1, out)

    def test_outside_the_lines_fails(self):
        rc, out = self.compare((64, 64, 72), line=2)
        self.assertEqual(rc, 1, out)

    def test_other_tags_fail(self):
        rc, out = self.compare((64, 64, 72), entry='[[fb_step]]\nchannel = "b"\nlines = [1, 1]\n'
                                                  'routes = ["r01"]\ntags = ["u"]\nreason = "x"\n')
        self.assertEqual(rc, 1, out)

    def test_other_routes_fail(self):
        rc, out = self.compare((64, 64, 72), entry='[[fb_step]]\nchannel = "b"\nlines = [1, 1]\n'
                                                  'routes = ["r02"]\ntags = ["t"]\nreason = "x"\n')
        self.assertEqual(rc, 1, out)

    def test_an_entry_without_reason_tags_or_routes_stops(self):
        for e in ('[[fb_step]]\nchannel = "b"\nlines = [1, 1]\nroutes = ["r01"]\ntags = ["t"]\n',
                  '[[fb_step]]\nchannel = "b"\nlines = [1, 1]\nroutes = ["r01"]\nreason = "x"\n',
                  '[[fb_step]]\nchannel = "b"\nlines = [1, 1]\ntags = ["t"]\nreason = "x"\n',
                  '[[fb_step]]\nchannel = "x"\nlines = [1, 1]\nroutes = ["r01"]\ntags = ["t"]\nreason = "x"\n'):
            rc, out = self.compare((64, 64, 72), entry=e)
            self.assertEqual(rc, 2, out)
            self.assertIn("fb_step", out)


class FbGreenTest(FbCase, unittest.TestCase):
    """[[fb_green]]: green exactly one 5-bit step above in the reference, for the named routes and tags."""
    BASE = (64, 72, 64)

    def test_green_one_below_is_tolerated_for_the_route(self):
        rc, out = self.compare((64, 64, 64), entry='[[fb_green]]\nroutes = ["r01"]\ntags = ["t"]\nreason = "x"\n')
        self.assertEqual(rc, 0, out)
        self.assertIn("tolerated (green +1", out)

    def test_another_route_fails(self):
        rc, out = self.compare((64, 64, 64), entry='[[fb_green]]\nroutes = ["r02"]\ntags = ["t"]\nreason = "x"\n')
        self.assertEqual(rc, 1, out)


class MemoryMaskTest(unittest.TestCase):
    """A differing WRAM byte with and without a covering mask, and masks that do not fit the dump."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.ref, self.run = root / "ref", root / "run"
        self.ref.mkdir(); self.run.mkdir()
        self.masks = root / "masks.toml"
        (self.ref / "t.wram.bin").write_bytes(bytes(16))
        (self.run / "t.wram.bin").write_bytes(bytes(5) + b"\1" + bytes(10))

    def tearDown(self):
        self._tmp.cleanup()

    def compare(self, masks, route="r01"):
        self.masks.write_text(masks)
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "compare_dumps.py"), str(self.ref), str(self.run),
                            "t", "--route", route, "--masks", str(self.masks)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    @staticmethod
    def mask(start=5, end=5, routes='["r01"]', tags='["t"]', extra=""):
        return (f'[[mask]]\nfile = "wram"\nstart = {start}\nend = {end}\nroutes = {routes}\ntags = {tags}\n'
                f'reason = "x"\n{extra}')

    def test_an_unmasked_difference_fails(self):
        rc, out = self.compare("")
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"(?m)^wram: 1 bytes")

    def test_a_covering_mask_passes(self):
        rc, out = self.compare(self.mask())
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"(?m)^wram: 0 bytes")

    def test_the_route_name_selects_like_its_id(self):
        rc, out = self.compare(self.mask(), route="r01_boot_title")
        self.assertEqual(rc, 0, out)

    def test_a_mask_of_another_route_does_not_apply(self):
        # Issue #10: the mask of another route with the same tag must not hide this difference.
        rc, out = self.compare(self.mask(routes='["r02"]'))
        self.assertEqual(rc, 1, out)

    def test_a_mask_of_another_tag_does_not_apply(self):
        rc, out = self.compare(self.mask(tags='["u"]'))
        self.assertEqual(rc, 1, out)

    def test_a_mask_beyond_the_dump_stops(self):
        # Issue #20: a range past the end is a typing error, not a tolerance.
        rc, out = self.compare(self.mask(start=5, end=16))
        self.assertEqual(rc, 2, out)
        self.assertIn("beyond the dump", out)

    def test_a_mask_beyond_the_dump_of_another_route_is_not_checked(self):
        rc, out = self.compare(self.mask(start=5, end=16, routes='["r02"]'))
        self.assertEqual(rc, 1, out)

    def test_malformed_files_stop_with_a_message(self):
        for text, why in ((self.mask(extra='tag = ["t"]\n'), "unknown key"),
                          (self.mask().replace('routes = ["r01"]\n', ""), "routes"),
                          (self.mask(start=6, end=5), "start <= end"),
                          (self.mask() + "[[maks]]\nfile = 1\n", "unknown table"),
                          ("[[mask]\n", "not valid TOML")):
            rc, out = self.compare(text)
            self.assertEqual(rc, 2, (text, out))
            self.assertIn(why, out)
            self.assertNotIn("Traceback", out)


class PpuwMaskTest(unittest.TestCase):
    def test_entries_are_selected_by_route_and_tag(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "masks.toml"
            p.write_text('[[ppuw]]\nreg = [0x2111]\nfirst = 1\nlast = 7\nroutes = ["r01"]\ntags = ["t"]\nreason = "a"\n'
                         '[[ppuw]]\nreg = [0x2112]\nfirst = 1\nlast = 7\nroutes = ["r02"]\ntags = ["t"]\nreason = "b"\n')
            self.assertEqual([e["reason"] for e in cp.load_ppuw_masks("r01_x", "t", str(p))], ["a"])
            self.assertEqual([e["reason"] for e in cp.load_ppuw_masks("r02", "t", str(p))], ["b"])
            self.assertEqual(cp.load_ppuw_masks("r01", "u", str(p)), [])


if __name__ == "__main__":
    unittest.main()
