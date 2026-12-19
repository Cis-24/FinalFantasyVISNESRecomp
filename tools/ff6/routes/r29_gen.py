# r29 generator: battle backgrounds with an update function (UpdateBattleBGTbl) and the desperation
# attacks Mirager and TigerBreak. Base: battle_setup.txt (prefix as in r16 to r28).
# Usage: python r29_gen.py <out.txt> [battles, e.g. 1,2]
# Env: R29_DBG=1 adds dumps every 5 seconds of the fight phase; R29_FIGHT=<n> overrides the number of half second
# steps of the fight phase in battle 1; R29_MASH=<n> sets the half second A steps after the kill poke (default 0 in
# battles 2 to 7, 8 in battle 1).
import sys, os
from route_env import HERE
DBG = os.environ.get('R29_DBG') == '1'
FIGHT = int(os.environ.get('R29_FIGHT', '40'))
MASH = os.environ.get('R29_MASH')
RNG = os.environ.get('R29_RNG', '8B')
r = open(HERE + 'battle_setup.txt').read().split('\n')
PREFIX = r[:r.index('until 106A == 21 60') + 1]
HDR = open(HERE + 'r29_header.txt').read().splitlines()
L = HDR + list(PREFIX); A = L.append
BATTLES = [
    dict(n=1, bg=0x07, desp=True, note='$07 falling through the clouds; Wedge as Locke (Mirager), Vicks as Sabin (TigerBreak)'),
    dict(n=2, bg=0x0D, desp=False, note='$0D raft on a river'),
    dict(n=3, bg=0x0F, desp=False, note='$0F top of the train car'),
    dict(n=4, bg=0x1F, desp=False, note='$1F waterfall'),
    dict(n=5, bg=0x2C, desp=False, note='$2C Magitek train car'),
    dict(n=6, bg=0x2E, desp=False, note="$2E Cyan's dream world"),
    dict(n=7, bg=0x36, desp=False, note='$36 final Kefka'),
]
SEL = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [b['n'] for b in BATTLES]
cnt = [0]
def nb(): cnt[0] += 1; return cnt[0] % 16
def target_confirm():
    A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
def menu_done():
    A("until 7BCB == 00 3000")
A("# Party: HP/MP 999, Fight as the only command")
A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
for b in BATTLES:
    if b['n'] not in SEL: continue
    n = b['n']
    A("# Battle %d: %s" % (n, b['note']))
    A("poke 1614 000000FFFFFF"); A("poke 181A 000000FFFFFF"); A("poke 183F 000000FFFFFF")
    A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
    A("forcepoke 3218 FFFF")
    A("wait 30")
    # battle type normal (forced before the event, as in r27 and r28); the event with the battle background
    for l in ("forcepoke 201F 00", "poke 1FF7 4D01%02X96FE" % b['bg'], "poke 05F4 F71F7E", "poke 0594 0000CA",
              "poke 05C7 01", "poke 00E5 F71F7E0300", "poke 021B 00030A00"): A(l)
    for l in ("until 7BCB == 00 3000", "until 7BC2 == 05 3000", "poke 00BE EE"): A(l)
    A("# Terra's menu is open: hold her")
    A("forcepoke 3218 0000")
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "poke 3328 3F", "poke 332A 3F",
              "dump b%d_start" % n): A(l)
    A("# Terra: Fight")
    A("until 62CA == 00 60"); A("press a 2"); target_confirm(); menu_done()
    if b['desp']:
        A("# Wedge (slot 1) as Locke and Vicks (slot 2) as Sabin, near fatal, turn counter at 3; they fight on")
        A("poke 3EDA 01"); A("poke 3EDC 05"); A("poke 3A3F 03")
        for k in range(FIGHT):
            # the RNG index ($BE, battle/rand.asm) is held at $8B between the A presses: BattleLoop counts it up
            # before its frame wait, so the first two Rand calls of a frame read RNGTbl[$8C] and [$8D] (C0/FD00),
            # both with the low nibble 0, and the desperation roll passes if it is one of them
            if k % 4 == 0:
                A("poke 3C00 FFFFFFFF"); A("poke 3BF6 32003200"); A("poke 3EE7 02"); A("poke 3EE9 02")
            A("press a 2"); A("pokefor 00BE %s 26" % RNG)
            if (DBG and k % 10 == 9) or k % 40 == 39: A("dump b%d_f%03d" % (n, k))
        A("# restore the actor numbers of Wedge and Vicks and the party's HP")
        A("poke 3EDA 20"); A("poke 3EDC 21"); A("poke 3BF4 E703E703E703"); A("poke 3EE7 00"); A("poke 3EE9 00")
        A("dump b%d_fought" % n)
    A("# the guards get the dead status by poke; the next action ends the battle")
    A("poke 3EF0 80008000")
    nm = int(MASH) if MASH else (8 if b['desp'] else 0)
    for _ in range(nm): A("press a 2"); A("wait 28")
    A("until 628D == 01 3000")
    A("dump b%d_victory" % n)
    for _ in range(12): A("press a 2"); A("wait 40")
    for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
              "wait 60", "until 106A == 21 900", "dump b%d_after" % n): A(l)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
