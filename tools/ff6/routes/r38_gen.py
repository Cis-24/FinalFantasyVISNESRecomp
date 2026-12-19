# r38 generator: ShadowFang in a forced back attack (MoveCharUpRight at the flipped site of
# magic_code06_b). Base: battle_setup.txt (prefix as in r16 to r29), battle pattern of r29's desperation battle.
# Usage: python r38_gen.py <out.txt>
# Env: R38_DBG=1 adds a dump every 4 steps of the fight phase; R38_FIGHT=<n> the number of half second steps of the
# fight phase; R38_MASH=<n> the half second A steps after the kill poke; R38_TYPE=<n> the forced battle type.
import sys, os
from route_env import HERE
DBG = os.environ.get('R38_DBG') == '1'
FIGHT = int(os.environ.get('R38_FIGHT', '16'))
MASH = int(os.environ.get('R38_MASH', '8'))
TYPE = int(os.environ.get('R38_TYPE', '1'))
RNG = os.environ.get('R38_RNG', '8B')
r = open(HERE + 'battle_setup.txt').read().split('\n')
PREFIX = r[:r.index('until 106A == 21 60') + 1]
HDR = open(HERE + 'r38_header.txt').read().splitlines()
L = HDR + list(PREFIX); A = L.append
A("# Party: HP/MP 999, Fight as the only command")
A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
A("# Battle 1: back attack; Wedge as Shadow (ShadowFang)")
A("poke 1614 000000FFFFFF"); A("poke 181A 000000FFFFFF"); A("poke 183F 000000FFFFFF")
A("forcepoke 3218 FFFF")
A("wait 30")
for l in ("forcepoke 201F %02X" % TYPE, "poke 1FF7 4D013F96FE", "poke 05F4 F71F7E", "poke 0594 0000CA",
          "poke 05C7 01", "poke 00E5 F71F7E0300", "poke 021B 00030A00"): A(l)
for l in ("until 7BCB == 00 3000", "until 7BC2 == 05 3000", "poke 00BE EE"): A(l)
A("# Terra's menu is open: hold her")
A("forcepoke 3218 0000")
for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "poke 3328 3F", "poke 332A 3F",
          "dump b1_start"): A(l)
A("# Terra: Fight")
A("until 62CA == 00 60"); A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE 19"); A("press a 2")
A("until 7BCB == 00 3000")
A("# Wedge (slot 1) as Shadow, near fatal, turn counter at 3; he fights on")
A("poke 3EDA 03"); A("poke 3A3F 03")
for k in range(FIGHT):
    # the RNG index ($BE) is held at $8B between the A presses (see r29): the first two Rand calls of a frame read
    # RNGTbl[$8C] and [$8D] (C0/FD00), both with the low nibble 0, and the desperation roll passes on one of them
    if k % 4 == 0:
        A("poke 3C00 FFFFFFFF"); A("poke 3BF6 3200"); A("poke 3EE7 02")
    A("press a 2"); A("pokefor 00BE %s 26" % RNG)
    if (DBG and k % 4 == 3) or k == FIGHT - 1: A("dump b1_f%03d" % k)
A("# restore Wedge's actor number and the party's HP")
A("poke 3EDA 20"); A("poke 3BF4 E703E703E703"); A("poke 3EE7 00")
A("dump b1_fought")
A("# the guards get the dead status by poke; the next action ends the battle")
A("poke 3EF0 80008000")
for _ in range(MASH): A("press a 2"); A("wait 28")
A("until 628D == 01 3000")
A("dump b1_victory")
for _ in range(12): A("press a 2"); A("wait 40")
for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
          "wait 60", "until 106A == 21 900", "dump b1_after"): A(l)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
