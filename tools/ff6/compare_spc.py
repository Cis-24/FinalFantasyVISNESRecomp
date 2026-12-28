#!/usr/bin/env python3
"""Check what the sound program loads into the SPC RAM (PLAN phase 10).

  python tools/ff6/compare_spc.py check <run dir> [--ref <reference dir>]
  python tools/ff6/compare_spc.py extract <trace.jsonl> <dump dir>

check: <run dir>/spc holds one image per transfer (src/spc_dump.h, FF6_SPC_DUMP_DIR). Every image must hold, byte for
byte, what ff6 src/sound/sound_main.asm sends from the ROM (SNESRECOMP_ROM, default ../rom):
  - the blocks of InitSound: SPC program, sound effect pointers, BRR data and tables ($2C00 not while a song of $1000 bytes
    or more lies on it, WRAM $13F3),
  - for the current song (WRAM $1305) its script at $1C00 and for each of its 16 instruments the start and loop pointer
    ($1B80), pitch ($1A40), ADSR ($1AC0) and the BRR data at the start pointer.
With --ref also, at every dump <tag> the reference has a <tag>.spc.bin for: the sound program's tables in WRAM ($1304 to
$14FF) and the instrument tables in the SPC RAM, that is where every sample lies, equal the reference.

extract: writes <tag>.spc.bin for every dump of a reference run from the frontend's SNESREF_APURAM_TRACE_FILE
(tools/ff6/reference/run_route.sh does it with SPC=1).

No ROM data is printed, only addresses and counts. Exit 0: all equal, 1: a difference, 2: nothing to check or bad input.
"""
import argparse
import glob
import json
import mmap
import os
import re
import struct
import sys

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAM = 0x10000
TABLES = 0x1300, 0x200                       # WRAM part of an image: start, size
SOUND = 0x050000                             # bank $C5
INIT_SRC, INIT_DEST, POINTERS = 0x10, 0x1C, 0x28
SFX_PTRS = 0x2C00
SCRIPT, FREQ, ADSR, STARTS = 0x1C00, 0x1A40, 0x1AC0, 0x1B80


class Rom:
    def __init__(self, data):
        self.data = data[len(data) % 0x8000:]
        self.table = [SOUND + self.word(SOUND + POINTERS + 2 * i) for i in range(6)]

    def word(self, a):
        return self.data[a] | self.data[a + 1] << 8

    def block(self, a):
        """The bytes after a size word."""
        return self.data[a + 2:a + 2 + self.word(a)]

    def far(self, a):
        return (self.word(a) | self.data[a + 2] << 16) & 0x3FFFFF

    def init_blocks(self):
        return [(self.word(SOUND + INIT_DEST + 2 * i), self.block(SOUND + self.word(SOUND + INIT_SRC + 2 * i)))
                for i in range(6)]

    def script(self, song):
        return self.block(self.far(self.table[0] + 3 * song))

    def instruments(self, song):
        return [self.word(self.table[5] + 32 * song + 2 * k) for k in range(16)]

    def sample(self, n):
        """(BRR data, loop offset, ADSR, pitch) of instrument n (from 1)."""
        n -= 1
        return (self.block(self.far(self.table[1] + 3 * n)), self.word(self.table[2] + 2 * n),
                self.data[self.table[3] + 2 * n:self.table[3] + 2 * n + 2],
                self.data[self.table[4] + 2 * n:self.table[4] + 2 * n + 2])


def differ(what, want, got, base):
    n = [i for i, (a, b) in enumerate(zip(want, got)) if a != b]
    if len(want) != len(got):
        return [f"{what}: {len(want)} bytes expected, {len(got)} there"]
    return [f"{what}: {len(n)} of {len(want)} bytes differ, first at ${base + n[0]:04X}"] if n else []


def check_image(rom, ram, tables):
    """(findings, song or None) for one image; tables: WRAM $1300 to $14FF."""
    out = []
    for dest, data in rom.init_blocks():
        if dest == SFX_PTRS and tables[0xF3]:
            continue
        out += differ(f"block ${dest:04X}", data, ram[dest:dest + len(data)], dest)
    song = tables[5]
    if song & 0x80:
        return out, None
    script = rom.script(song)
    out += differ(f"song ${song:02X} script", script, ram[SCRIPT:SCRIPT + len(script)], SCRIPT)
    for k, n in enumerate(rom.instruments(song)):
        start, loop = struct.unpack_from("<HH", ram, STARTS + 4 * k)
        what = f"song ${song:02X} slot {k} "
        if not n:
            if start or loop:
                out.append(what + "is unused and has a pointer")
            continue
        brr, offset, adsr, freq = rom.sample(n)
        if loop != (start + offset) & 0xFFFF:
            out.append(what + f"loop pointer ${loop:04X}, start ${start:04X}")
        out += differ(what + "BRR data", brr, ram[start:start + len(brr)], start)
        out += differ(what + "ADSR", adsr, ram[ADSR + 2 * k:ADSR + 2 * k + 2], ADSR + 2 * k)
        out += differ(what + "pitch", freq, ram[FREQ + 2 * k:FREQ + 2 * k + 2], FREQ + 2 * k)
    return out, song


def images(run):
    """[(frame, path)] in frame order."""
    found = [(int(m[1]), p) for p in glob.glob(os.path.join(glob.escape(run), "spc", "spc_*.bin"))
             if (m := re.search(r"spc_(\d+)\.bin$", p))]
    return sorted(found)


def read(path, size=None):
    with open(path, "rb") as f:
        data = f.read()
    if size is not None and len(data) != size:
        raise ValueError(f"{os.path.basename(path)}: {len(data)} bytes, expected {size}")
    return data


def compare_ref(run, ref, found):
    """(findings, compared dumps)"""
    out, n = [], 0
    for path in sorted(glob.glob(os.path.join(glob.escape(ref), "*.spc.bin"))):
        tag = os.path.basename(path)[:-len(".spc.bin")]
        info = os.path.join(run, tag + ".info.json")
        if not os.path.isfile(info):
            out.append(f"{tag}: no such dump in the run")
            continue
        with open(info, encoding="utf-8") as f:
            frame = json.load(f)["frame"]
        before = [p for at, p in found if at <= frame]
        if not before:
            out.append(f"{tag}: no transfer before frame {frame}")
            continue
        n += 1
        theirs, ours = read(path, RAM), read(before[-1], RAM + TABLES[1])
        for what, a, size in (("pitch table", FREQ, 32), ("ADSR table", ADSR, 32), ("sample pointers", STARTS, 64)):
            out += [f"{tag}: {x}" for x in differ(what, theirs[a:a + size], ours[a:a + size], a)]
        a, end = 0x1304, 0x1500
        w = [read(os.path.join(d, tag + ".wram.bin"))[a:end] for d in (ref, run)]
        out += [f"{tag}: {x}" for x in differ("WRAM tables", w[0], w[1], a)]
    if not n:
        out.append("no reference dump compared")
    return out, n


def check(run, ref, rom_path):
    rom, found = Rom(read(rom_path)), images(run)
    if not found:
        print(f"no transfer image in {os.path.join(run, 'spc')}")
        return 2
    out, songs = [], set()
    for frame, path in found:
        data = read(path, RAM + TABLES[1])
        bad, song = check_image(rom, data[:RAM], data[RAM:])
        out += [f"frame {frame}: {x}" for x in bad]
        if song is not None:
            songs.add(song)
    n = 0
    if ref:
        bad, n = compare_ref(run, ref, found)
        out += bad
    for line in out:
        print(line)
    print(f"spc: {len(found)} transfers, {len(songs)} songs, {len(out)} findings"
          + (f", {n} dumps against the reference" if ref else ""))
    return 1 if out else 0


# One line per changed byte: {"f":<frame>,"adr":"0x<5>","old":"0x<2>","val":"0x<2>"}. A trace has tens of millions of
# lines, all of one length as long as the frame number has the same number of digits, so they are cut in columns.
_FIXED = len(b'{"f":,"adr":"0x00000","old":"0x00","val":"0x00"}')
_ADR = len(b',"adr":"0x0')
_VAL = 4 + len(b'","old":"0x00","val":"0x')


def _first(lo, hi, before):
    while lo < hi:
        mid = (lo + hi) // 2
        if before(mid):
            lo = mid + 1
        else:
            hi = mid
    return lo


def replay(m, frames):
    """Yields the RAM as it was at the end of each of the ascending frames."""
    ram, todo, pos, size = bytearray(RAM), list(frames), 0, len(m)
    ending = m.find(b"\n") + 1 - len(m[:m.find(b"}") + 1])
    digits = 0
    while pos < size and todo:
        digits += 1
        if digits > 9:
            raise ValueError(f"trace not understood at byte {pos}")
        row = _FIXED + digits + ending

        def same(k):
            head = m[pos + k * row:pos + k * row + 6 + digits]
            return head[:5] == b'{"f":' and head[5:-1].isdigit() and head[-1:] == b","
        count, k = _first(0, (size - pos) // row, same), 0
        while k < count and todo:
            end = _first(k, count, lambda i: int(m[pos + i * row + 5:pos + i * row + 5 + digits]) <= todo[0])
            a = 5 + digits + _ADR
            columns = (a, a + 1, a + 2, a + 3, a + _VAL, a + _VAL + 1)
            while k < end:
                e = min(end, k + 200000)
                part, hexa = m[pos + k * row:pos + e * row], bytearray(6 * (e - k))
                for i, c in enumerate(columns):
                    hexa[i::6] = part[c::row]
                for at, value in struct.iter_unpack(">HB", bytes.fromhex(hexa.decode("ascii"))):
                    ram[at] = value
                k = e
            if end < count:
                yield bytes(ram)
                todo.pop(0)
        pos += count * row
    for _ in todo:
        yield bytes(ram)


def extract(trace, dumps):
    tags = []
    for path in glob.glob(os.path.join(glob.escape(dumps), "*.info.json")):
        with open(path, encoding="utf-8") as f:
            tags.append((json.load(f)["frame"], os.path.basename(path)[:-len(".info.json")]))
    if not tags:
        print(f"no dumps in {dumps}")
        return 2
    tags.sort()
    with open(trace, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        for (_, tag), ram in zip(tags, replay(m, [t[0] for t in tags])):
            with open(os.path.join(dumps, tag + ".spc.bin"), "wb") as out:
                out.write(ram)
    print(f"{len(tags)} SPC images in {dumps}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("check")
    p.add_argument("run")
    p.add_argument("--ref")
    p = sub.add_parser("extract")
    p.add_argument("trace")
    p.add_argument("dumps")
    a = ap.parse_args(argv)
    try:
        if a.mode == "extract":
            return extract(a.trace, a.dumps)
        rom = os.environ.get("SNESRECOMP_ROM") or os.path.join(os.path.dirname(GR), "rom", "Final Fantasy III (USA).sfc")
        return check(a.run, a.ref, rom)
    except (OSError, ValueError) as e:
        print(f"compare_spc: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
