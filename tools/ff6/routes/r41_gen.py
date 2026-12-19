# r41 battle effects generator. Base: battle_setup.txt and the summon sequence of r21_gen.py.
# Usage: python r41_gen.py <out.txt> [keys.json]
# One battle against the Narshe guards; Terra summons the espers in ESPERS the r21 way (Magic, up opens the esper
# window, A, target select, A; the first esper equipped via $161E, each further one written into the battle state).
# R41_DBG=<step>: after each summon confirm dump every <step> frames, R41_SPAN frames long (drafts, to find the keys).
# keys.json: {esper: [[tag, width, addr, value], ...]}: after the confirm wait for each key in order and dump there.
# The guards' HP is restored after each summon; the battle ends with two Fights at 1 HP (r21 mode 'fight2').
import sys, json, os
from route_env import HERE, ROM
rom = open(ROM, 'rb').read()
ESPERS = [int(x) for x in os.environ.get('R41_ESPERS', '15,7,4').split(',')]
DBG = int(os.environ.get('R41_DBG', '0'))
SPAN = int(os.environ.get('R41_SPAN', '640'))
keys = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
def prop(e):
    o = 0x046AC0 + (e + 0x36) * 14          # MagicProp (C4/6AC0), attack = esper + FIRST_GENJU
    return rom[o], rom[o + 5]               # targeting, MP cost
here = os.path.dirname(os.path.abspath(__file__))
r = open(HERE + 'battle_setup.txt').read().split('\n')
i = r.index('poke 00BE EE')
k0 = r.index('poke 1FF7 4D013F96FE')
SETUP = [l for l in r[:k0] if not l.startswith('poke 161E')]
BATTLE_HEAD = r[k0:i + 1]
L = list(SETUP); A = L.append
cnt = [0]
def nb(): cnt[0] += 1; return cnt[0] % 16
def menu_back():
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
A("poke 161E %02X" % ESPERS[0]); A("wait 30")
for l in BATTLE_HEAD: A(l)
for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "forcepoke 321A 00000000",
          "forcepoke 3C08 E703", "forcepoke 3BF4 E703", "dump fx_start"): A(l)
for idx, e in enumerate(ESPERS):
    if idx > 0:
        t, mp = prop(e)
        A("poke 3344 %02X%02X" % (e, t)); A("poke 208E %02X7F%02X%02X" % (e, t, mp)); A("poke 3F2E 00")
    A("press down 2"); A("until 890F == 01 60"); A("press a 2"); A("until 7BC2 == 0E 300")
    A("press up 2"); A("until 7BC2 == 16 300"); A("press a 2"); A("until 7BC2 == 38 300")
    A("poke 00BE %X9" % nb()); A("press a 2")
    if DBG:
        for f in range(DBG, SPAN + 1, DBG): A("wait %d" % DBG); A("dump d%02d_%03d" % (e, f))
    for tag, w, addr, val in keys.get(str(e), []):
        A("until%s %s == %s 900" % ('16' if w == 2 else '', addr, val)); A("dump %s" % tag)
    menu_back(); A("poke 3C00 FFFFFFFF")
    if idx == 0:   # Wedge and Vicks pass once (as in r21), so Terra's next menu opens after theirs
        for _ in range(2):
            A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2"); menu_back()
    A("wait 400")
A("poke 3C00 01000100")
END = int(os.environ.get('R41_END', '1'))   # party slot whose Fight ends the battle (0 = Terra, the old ending)
if END == 0:
    for q in range(2):
        A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
        if q == 0: A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("wait 400")
else:
    # ended by Terra's Fight the co-sim splits at the victory song transfer (docs/STATUS.md), so another member's ends it
    A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
    A("until 7BCB == 00 3000")   # Terra's ATB needs about 576 frames to refill, so the forced one is first
    A("forcepoke %04X FFFF" % (0x3218 + 2 * END)); A("until 7BC2 == 05 3000"); A("forcepoke %04X 0000" % (0x3218 + 2 * END))
    A("until 62CA == %02X 60" % END); A("wait 20")
    A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
A("until 628D == 01 3000")
A("dump fx_victory")
NM = 3 if END == 0 else 4   # ended by Wedge, the guards drop two Tonics (a fourth message)
for m in range(1, NM + 1):
    A("until E9F5 != 00 600"); A("wait 8"); A("dump fx_msg%d" % m); A("press a 2")
    if m < NM: A("until E9F5 == 00 600")
for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
          "wait 60", "until 106A == 21 60", "dump fx_after"): A(l)
A("quit")
open(sys.argv[1], 'w').write('\n'.join(L) + '\n')
