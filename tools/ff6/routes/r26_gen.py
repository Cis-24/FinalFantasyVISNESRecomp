# r26 generator: Umaro's attack table (FightAttack site C21673: Tackle, Throw, Storm), Bushido
# levels 4 to 6 (Quadra Slam, Empowerer, Stunner) and Rage Nightshade (Charm). Base: battle_setup.txt (prefix and battle
# head as in r16 to r25).
# Usage: python r26_gen.py <out.txt>
# Env: R26_DBG=1 adds dumps after single steps; R26_NWAIT sets the free running seconds (default 60);
#      R26_ORDER sets the menu order of Terra (T) and Vicks (V), default TV.
import sys, os
from route_env import HERE
DBG = os.environ.get('R26_DBG') == '1'
NWAIT = int(os.environ.get('R26_NWAIT', '60'))
ORDER = os.environ.get('R26_ORDER', 'TV')
r = open(HERE + 'battle_setup.txt').read().split('\n')
i = r.index('poke 00BE EE')
k0 = r.index('poke 1FF7 4D013F96FE')
j = r.index('until 106A == 21 60')
PREFIX = r[:j + 1]
BATTLE_HEAD = r[k0:i + 1]
HDR = open(HERE + 'r26_header.txt').read().splitlines()
L = HDR + list(PREFIX); A = L.append
# commands: Bushido 07, Rage 10, Fight 00, Item 01, none FF
A("# Party: HP/MP 999, all Bushido levels known; Nightshade (rage 51: $1D2C + 6, bit 3) the only known rage.")
A("poke 1609 E703E703E703E703")
A("poke 180F E703E703E703E703")
A("poke 1834 E703E703E703E703")
A("poke 1CF7 FF")
A("poke 1D2C 0000000000000800000000000000000000000000000000000000000000000000")
A("# Wedge's slot: actor 13 (Umaro) and graphics 13; relics Blizzard Orb ($C5) and Rage Ring ($C6)")
A("poke 1806 0D0D")
A("poke 1829 C5C6")
cnt = [0]
def nb(): cnt[0] += 1; return cnt[0] % 16
def menu_back():
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
def bushido(level, tag, pre=0):
    # Bushido is row 0; gauge level = $7B82 / 32 (index 3 = Quadra Slam, 4 = Empowerer, 5 = Stunner)
    A("until 62CA == 00 60")
    if pre: A("wait %d" % pre)   # co-sim under the HDMA pin (docs/STATUS.md, "Pin session 12-16")
    A("press a 2"); A("until 7BC2 == 37 300")
    A("until 7B82 == %02X 900" % (level * 32 + 16))
    A("poke 00BE %X9" % nb()); A("press a 2")
    A("until 7BCB == 00 3000")
    if DBG: A("dump %s" % tag)
def rage_nightshade():
    # Rage is row 0; the rage list holds Nightshade only; the target is Vicks himself (btlgfx/cursor.asm RAGE_SELECT)
    A("until 62CA == 02 60")
    A("press a 2"); A("until 7BC2 == 1E 300")
    A("press a 2"); A("until 7BC2 == 38 300")
    A("poke 00BE %X9" % nb()); A("press a 2")
    A("until 7BCB == 00 3000")
    if DBG: A("dump rage")
A("# Battle 1")
A("poke 1614 000007000101"); A("poke 181A 000000FFFFFF"); A("poke 183F 000010000101")
A("# Terra: Ashura ($2B, Bushido allowed: data/item_prop.asm)")
A("poke 161F 2BFF"); A("poke 1825 FFFF"); A("poke 184A FFFF")
A("wait 30")
for l in BATTLE_HEAD: A(l)
for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000",
          "forcepoke 3C08 E703", "forcepoke 3BF4 E703", "dump b1_start"): A(l)
first = True
for who in ORDER:
    if not first: A("until 7BC2 == 05 3000")
    first = False
    if who == 'T':
        A("# Terra: Bushido level 4 (Quadra Slam)"); bushido(3, 'b1_quadra')
    else:
        A("# Vicks: Rage, Nightshade"); rage_nightshade()
A("poke 3C00 FFFFFFFF")
A("# Terra: Bushido level 5 (Empowerer), then level 6 (Stunner)")
A("until 7BC2 == 05 3000"); bushido(4, 'b1_empower', 10); A("poke 3C00 FFFFFFFF")
A("until 7BC2 == 05 3000"); bushido(5, 'b1_stunner'); A("poke 3C00 FFFFFFFF")
A("# Terra is held at ATB 0; Umaro and Vicks (Rage) act on their own while the guards' HP is refreshed")
A("forcepoke 3218 0000")
for n in range(NWAIT):
    A("poke 3C00 FFFFFFFF"); A("poke 3BF4 E703E703E703"); A("wait 60")
    if n % 20 == 19: A("dump b1_w%02d" % n)
A("# the guards get the dead status by poke; the next action of Umaro or Vicks ends the battle")
A("poke 3EF0 80008000")
A("until 628D == 01 3000")
A("dump b1_victory")
for _ in range(12): A("press a 2"); A("wait 40")
for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
          "wait 60", "until 106A == 21 900", "dump b1_after"): A(l)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
