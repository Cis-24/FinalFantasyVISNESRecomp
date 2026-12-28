"""compare_spc.py on a made-up sound bank and made-up traces (no ROM data)."""
import contextlib
import io
import json
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import compare_spc as cs

DEST = [0x0200, 0x2C00, 0x4800, 0x1B00, 0x1A80, 0x1A00]


def make_rom():
    """Six init blocks, two instruments, song 0 (instrument 2 in slot 0) and song 1 (both)."""
    d = bytearray(0x60000)
    put = lambda a, b: d.__setitem__(slice(a, a + len(b)), b)
    word = lambda a, v: put(a, struct.pack("<H", v))
    at = 0x1000
    for i, dest in enumerate(DEST):
        word(cs.SOUND + cs.INIT_SRC + 2 * i, at)
        word(cs.SOUND + cs.INIT_DEST + 2 * i, dest)
        put(cs.SOUND + at, struct.pack("<H", 8) + bytes(range(16 * i + 1, 16 * i + 9)))
        at += 0x10
    script, brr, loop, adsr, freq, inst = tables = [0x2000 + 0x100 * i for i in range(6)]
    for i, t in enumerate(tables):
        word(cs.SOUND + cs.POINTERS + 2 * i, t)
    far = lambda a, off: put(cs.SOUND + a, struct.pack("<I", 0xC50000 + off)[:3])
    for n in range(2):
        far(script + 3 * n, 0x3000 + 0x40 * n)
        put(cs.SOUND + 0x3000 + 0x40 * n, struct.pack("<H", 6) + bytes([0xA0 + n] * 6))
        far(brr + 3 * n, 0x4000 + 0x40 * n)
        put(cs.SOUND + 0x4000 + 0x40 * n, struct.pack("<H", 9) + bytes([0xB0 + n] * 9))
        word(cs.SOUND + loop + 2 * n, 3 + n)
        word(cs.SOUND + adsr + 2 * n, 0x1110 + n)
        word(cs.SOUND + freq + 2 * n, 0x2220 + n)
    word(cs.SOUND + inst, 2)
    word(cs.SOUND + inst + 32, 1)
    word(cs.SOUND + inst + 34, 2)
    return bytes(d)


def make_image(rom, song, start=0x4950):
    ram, tables = bytearray(cs.RAM), bytearray(cs.TABLES[1])
    r = cs.Rom(rom)
    for dest, data in r.init_blocks():
        ram[dest:dest + len(data)] = data
    tables[5] = song
    if song < 0x80:
        ram[cs.SCRIPT:cs.SCRIPT + 6] = r.script(song)
        for k, n in enumerate(r.instruments(song)):
            if n:
                brr, loop, adsr, freq = r.sample(n)
                ram[start:start + len(brr)] = brr
                struct.pack_into("<HH", ram, cs.STARTS + 4 * k, start, start + loop)
                ram[cs.ADSR + 2 * k:cs.ADSR + 2 * k + 2] = adsr
                ram[cs.FREQ + 2 * k:cs.FREQ + 2 * k + 2] = freq
                start += len(brr)
    return ram, tables


class Image(unittest.TestCase):
    def setUp(self):
        self.data = make_rom()
        self.rom = cs.Rom(self.data)

    def bad(self, song, change=None):
        ram, tables = make_image(self.data, song)
        if change:
            change(ram, tables)
        return cs.check_image(self.rom, bytes(ram), bytes(tables))[0]

    def test_right_images(self):
        for song in (0, 1, 0xFF):
            self.assertEqual(self.bad(song), [])

    def test_copier_header(self):
        ram, tables = make_image(self.data, 1)
        self.assertEqual(cs.check_image(cs.Rom(bytes(512) + self.data), bytes(ram), bytes(tables)), ([], 1))

    def test_each_part_is_checked(self):
        for a, word in ((0x0203, "block $0200"), (0x4802, "block $4800"), (cs.SCRIPT + 5, "script"), (0x4950, "slot 0 BRR"),
                        (0x495A, "slot 1 BRR"), (cs.ADSR + 2, "slot 1 ADSR"), (cs.FREQ, "slot 0 pitch"),
                        (cs.STARTS + 6, "slot 1 loop"), (cs.STARTS + 8, "slot 2 is unused")):
            with self.subTest(hex(a)):
                out = self.bad(1, lambda ram, _: ram.__setitem__(a, ram[a] ^ 0x40))
                self.assertEqual(len(out), 1, out)
                self.assertIn(word, out[0])

    def test_sfx_pointers_under_a_long_song(self):
        def change(ram, tables):
            ram[0x2C01] ^= 1
        self.assertEqual(len(self.bad(0, change)), 1)

        def long_song(ram, tables):
            change(ram, tables)
            tables[0xF3] = 1
        self.assertEqual(self.bad(0, long_song), [])


class Command(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.run_dir, self.ref = os.path.join(t.name, "run"), os.path.join(t.name, "ref")
        os.makedirs(os.path.join(self.run_dir, "spc"))
        os.makedirs(self.ref)
        self.rom = os.path.join(t.name, "rom")
        self.write(self.rom, make_rom())

    def write(self, path, data):
        with open(path, "wb") as f:
            f.write(data)

    def image(self, frame, song, start=0x4950):
        ram, tables = make_image(make_rom(), song, start)
        self.write(os.path.join(self.run_dir, "spc", f"spc_{frame:06}.bin"), ram + tables)
        return ram, tables

    def dump(self, tag, frame, ram, tables):
        wram = bytearray(0x20000)
        wram[0x1300:0x1500] = tables
        self.write(os.path.join(self.ref, tag + ".spc.bin"), ram)
        for d in (self.ref, self.run_dir):
            self.write(os.path.join(d, tag + ".wram.bin"), wram)
        with open(os.path.join(self.run_dir, tag + ".info.json"), "w") as f:
            json.dump({"frame": frame}, f)

    def check(self, ref=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cs.check(self.run_dir, ref, self.rom)
        return rc, out.getvalue()

    def test_nothing_to_check(self):
        self.assertEqual(self.check()[0], 2)

    def test_run(self):
        self.image(20, 0xFF)
        self.image(100, 0)
        rc, out = self.check()
        self.assertEqual((rc, out), (0, "spc: 2 transfers, 1 songs, 0 findings\n"))

    def test_reference_takes_the_last_transfer_before_the_dump(self):
        first, second = self.image(100, 0), self.image(200, 1)
        self.dump("a", 150, *first)
        self.dump("b", 210, *second)
        self.assertEqual(self.check(self.ref)[0], 0)
        self.dump("a", 210, *first)
        rc, out = self.check(self.ref)
        self.assertEqual(rc, 1)
        self.assertIn("a: sample pointers", out)

    def test_other_place_of_a_sample_is_a_finding(self):
        self.image(100, 0)
        self.dump("a", 150, *make_image(make_rom(), 0, 0x5000))
        self.assertIn("a: sample pointers", self.check(self.ref)[1])

    def test_empty_reference_is_not_green(self):
        self.image(100, 0)
        self.assertEqual(self.check(self.ref)[0], 1)

    def test_short_image(self):
        self.write(os.path.join(self.run_dir, "spc", "spc_000001.bin"), b"x")
        with self.assertRaises(ValueError):
            self.check()


class Replay(unittest.TestCase):
    def test_frames_over_digit_counts_and_line_endings(self):
        rows = [(1, 0, 5), (1, 0xFFFF, 6), (9, 1, 7), (10, 0, 8), (10, 2, 9), (99, 1, 0x1A), (1000, 0x1234, 0xFF)]
        for nl in ("\n", "\r\n"):
            text = "".join('{"f":%u,"adr":"0x%05x","old":"0x00","val":"0x%02x"}' % r + nl for r in rows).encode()
            want = [1, 5, 9, 10, 500, 1000, 2000]
            got = list(cs.replay(text, want))
            self.assertEqual(len(got), len(want))
            for frame, ram in zip(want, got):
                full = bytearray(cs.RAM)
                for f, a, v in rows:
                    if f <= frame:
                        full[a] = v
                self.assertEqual(ram, bytes(full), (nl, frame))

    def test_foreign_text(self):
        with self.assertRaises(ValueError):
            list(cs.replay(b"no trace } at all\n" * 9, [1]))


if __name__ == "__main__":
    unittest.main()
