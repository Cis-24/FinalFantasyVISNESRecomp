#!/usr/bin/env python3
"""Erzeugt die Map-Tour r10: nach dem Einstieg wie r03 per poke in Maps mit noch ungepruefen Parallax- und
Farbmathe-Modi laden (field/init.asm LoadMap, Ablauf wie in entrance.asm: $1F64, $1FC0, $84, $11FA).
Aufruf: python r10_gen.py <ziel.txt> [map map ...]"""
import sys

# Modus -> Map; je Map beide Modi, doppelte Abdeckung bleibt draussen.
MAPS = {
    0x082: "par 1", 0x08d: "par 3", 0x0e7: "par 5", 0x18a: "par 6", 0x006: "par 8", 0x187: "par 9",
    0x020: "par a", 0x185: "par b", 0x00d: "par c", 0x139: "par d", 0x167: "par e, col c", 0x150: "par f",
    0x088: "par 11", 0x105: "par 12", 0x0b1: "par 14", 0x116: "col 3", 0x00e: "col 4",
    0x13d: "col 6, BG2 wellig", 0x190: "col 7", 0x072: "col 8", 0x188: "col d", 0x18e: "col e",
    0x12a: "col f", 0x15f: "col 11, BG2 wellig",
}
HEAD = """# r10: Map-Tour fuer Field-HDMA, Farbmathe und Parallax (PLAN Phase 6). Einstieg wie r03, dann per poke
# in Maps mit den Modi, die r02/r03 nicht erreichen ($0536 Parallax, $0540 Farbmathe; Tabelle aus MapProp).
# Laden wie in entrance.asm: $1F64 Map, $1FC0/1 Position, $11FA = $80, $84 = 1. Keine Eingaben, die
# Map-Events laufen auf beiden Seiten gleich. Schluessel $47: Zaehler ab LoadMap (field/init.asm:325).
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
# $45/$46: Frame- und VBlank-Zaehler seit Reset (notes/field-ram.txt:26-27). Die Ladephasen vor dieser
# Stelle sind im Recomp wenige Frames kuerzer. Beide Seiten setzen sie hier einmal gleich; alles, was
# danach am Frame-Zaehler haengt (BG2-Welle, Tile- und Palettenanimation), ist dann vergleichbar.
poke 0045 0000
"""
import os
NEXT = os.environ.get("TOUR_NEXT") == "1"
maps = [int(x, 16) for x in sys.argv[2:]] or list(MAPS)
out = [HEAD]
for m in maps:
    # $10D1/2: BG3-Animationszaehler. Seine Phase haengt daran, ob der erste IRQ nach dem Laden noch im
    # selben Feld liegt (Zeitmodell, docs/STATUS.md). Beide Seiten setzen ihn nach dem Laden gleich.
    # $053B = 0 stoppt danach die Tile-Uploads im IRQ (field/anim.asm:468, :545): Der Recomp zeigt sie
    # einen Frame frueher als die Hardware (docs/STATUS.md), das ist hier nicht die Pruefgroesse. Der IRQ
    # selbst und das Umstellen von DMA-Kanal 0 laufen weiter. Die 9 Frames lassen den letzten Upload durch.
    out.append(f"# {MAPS.get(m, '')}\n"
               f"poke 1FC0 0A0A\npoke 11FA 80\npoke 1F64 {m & 0xff:02X}{m >> 8:02X}\npoke 0084 01\n"
               f"until16 0082 == {m:04X} 600\nuntil 0084 == 00 600\nwait 20\nuntil 0047 == 60 400\n"
               f"poke 10D1 0000\npoke 053B 00\nwait 9\ndump m{m:03x}\n"
               + (f"wait 1\ndump m{m:03x}n\n" if NEXT else ""))
out.append("quit\n")
open(sys.argv[1], "w", newline="\n").write("".join(out))
print(len(maps), "Maps")
