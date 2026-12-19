#!/usr/bin/env python3
"""Writes the map tour r10: after the entry as in r03, load by poke into maps with parallax and color math
modes not checked so far (field/init.asm LoadMap, sequence as in entrance.asm: $1F64, $1FC0, $84, $11FA).
Usage: python r10_gen.py <out.txt> [map map ...]"""
import sys

# mode -> map; both modes of each map, duplicate coverage stays out.
MAPS = {
    0x082: "par 1", 0x08d: "par 3", 0x0e7: "par 5", 0x18a: "par 6", 0x006: "par 8", 0x187: "par 9",
    0x020: "par a", 0x185: "par b", 0x00d: "par c", 0x139: "par d", 0x167: "par e, col c", 0x150: "par f",
    0x088: "par 11", 0x105: "par 12", 0x0b1: "par 14", 0x116: "col 3", 0x00e: "col 4",
    0x13d: "col 6, wavy BG2", 0x190: "col 7", 0x072: "col 8", 0x188: "col d", 0x18e: "col e",
    0x12a: "col f", 0x15f: "col 11, wavy BG2",
}
HEAD = """# r10: map tour for field HDMA, color math and parallax (PLAN phase 6). Entry as in r03, then by poke
# into maps with the modes r02/r03 do not reach ($0536 parallax, $0540 color math; table from MapProp).
# Loading as in entrance.asm: $1F64 map, $1FC0/1 position, $11FA = $80, $84 = 1. No inputs, the
# map events run the same on both sides. Key $47: counter from LoadMap on (field/init.asm:325).
until 0019 == 09 6000
wait 60
press a 2
until 0082 == 12 8000
until 00D3 == 01 4000
press a 2
until 00D3 == 01 1000
press a 2
until 00D3 == 01 1000
press a 2
until 00D3 == 01 1000
press a 2
until 00D3 == 01 1000
press a 2
until 00D3 == 01 1000
press a 2
until 0019 == 02 3000
wait 120
press a 2
until 0082 == 13 20000
until 00D3 == 01 1500
press a 2
until16 00E5 == 0000 3000
until 00E7 == CA 100
wait 60
# $45/$46: frame and VBlank counters since reset (notes/field-ram.txt:26-27). The loading phases before this
# point are a few frames shorter in the recomp. Both sides set them equal here once; everything after that
# which depends on the frame counter (BG2 wave, tile and palette animation) can then be compared.
poke 0045 0000
"""
import os
NEXT = os.environ.get("TOUR_NEXT") == "1"
maps = [int(x, 16) for x in sys.argv[2:]] or list(MAPS)
out = [HEAD]
for m in maps:
    # $10D1/2: BG3 animation counter. Its phase depends on whether the first IRQ after loading still falls into
    # the same field (timing model, docs/STATUS.md). Both sides set it equal after loading.
    # $053B = 0 then stops the tile uploads in the IRQ (field/anim.asm:468, :545): the recomp shows them
    # one frame earlier than the hardware (docs/STATUS.md), which is not what is checked here. The IRQ
    # itself and the switching of DMA channel 0 go on. The 9 frames let the last upload through.
    out.append(f"# {MAPS.get(m, '')}\n"
               f"poke 1FC0 0A0A\npoke 11FA 80\npoke 1F64 {m & 0xff:02X}{m >> 8:02X}\npoke 0084 01\n"
               f"until16 0082 == {m:04X} 600\nuntil 0084 == 00 600\nwait 20\nuntil 0047 == 60 400\n"
               f"poke 10D1 0000\npoke 053B 00\nwait 9\ndump m{m:03x}\n"
               + (f"wait 1\ndump m{m:03x}n\n" if NEXT else ""))
out.append("quit\n")
open(sys.argv[1], "w", newline="\n").write("".join(out))
print(len(maps), "maps")
