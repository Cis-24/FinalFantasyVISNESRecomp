# r39 generator: Runic absorbing Cure and Wind Song stumbling on NARSHE_EXT (the attack command
# animations $25 and $20 of the table at C1B76F). Base: battle_setup.txt (prefix as in r16 to r38).
# Usage: python r39_gen.py <out.txt>
# Env: R39_DBG=1 adds dumps after each step; R39_RNG the RNG index held while the dance runs (27);
# R39_HOLD the frames of that hold (240); R39_GAP the frames between Wedge's Runic and Terra's release (120);
# R39_AWAIT the frames between Terra's Cure and Vicks's release (600).
import sys, os
from route_env import HERE
DBG = os.environ.get('R39_DBG') == '1'
RNG = os.environ.get('R39_RNG', '27')
HOLD = int(os.environ.get('R39_HOLD', '240'))
AWAIT = int(os.environ.get('R39_AWAIT', '600'))
GAP = int(os.environ.get('R39_GAP', '120'))
r = open(HERE + 'battle_setup.txt').read().split('\n')
PREFIX = r[:r.index('until 106A == 21 60') + 1]
HDR = open(HERE + 'r39_header.txt').read().splitlines()
L = HDR + list(PREFIX); A = L.append
def dbg(tag):
    if DBG: A("dump " + tag)
def release(slot):
    # the member's ATB timer is forced full until its menu opens, then held at 0 ($62CA: the active character)
    A("forcepoke %04X FFFF" % (0x3218 + 2 * slot)); A("until 7BC2 == 05 3000")
    A("forcepoke %04X 0000" % (0x3218 + 2 * slot))
def target_confirm(be):
    A("until 7BC2 == 38 300"); A("poke 00BE %s" % be); A("press a 2")
def terra_cure(be):
    # Magic is row 0; the magic list (menu state $0E) starts with Cure; its target is Terra herself
    A("until 62CA == 00 60"); A("wait 20"); A("press a 2"); A("until 7BC2 == 0E 300"); A("press a 2"); target_confirm(be)
    A("until 7BCB == 00 3000")
A("# Party: HP/MP 999; Terra: Magic, all spells known; Wedge: Runic; Vicks: Dance, all dances known")
A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
A("poke 1614 000002FFFFFF"); A("poke 181A 00000BFFFFFF"); A("poke 183F 000013FFFFFF")
for a, n in ((0x1A6E, 16), (0x1A7E, 16), (0x1A8E, 16), (0x1A9E, 6)): A("poke %04X %s" % (a, 'FF' * n))
A("poke 1D4C FF")
A("# Battle 1: Wedge's menu opens first, Terra and Vicks are held")
A("forcepoke 3218 0000FFFF0000")
A("wait 30")
for l in ("forcepoke 201F 00", "poke 1FF7 4D013F96FE", "poke 05F4 F71F7E", "poke 0594 0000CA",
          "poke 05C7 01", "poke 00E5 F71F7E0300", "poke 021B 00030A00"): A(l)
for l in ("until 7BCB == 00 3000", "until 7BC2 == 05 3000", "poke 00BE EE"): A(l)
A("# Wedge's menu is open: hold him (his Runic stance lasts until his next turn)")
A("forcepoke 321A 0000")
for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "poke 3328 3F", "poke 332A 3F",
          "dump b1_start"): A(l)
A("# Wedge: Runic (target: himself). A press in the first frames of a menu that is not the first of the battle is")
A("# ignored, so every menu waits 20 frames before its first press")
A("until 62CA == 01 60"); A("wait 20"); A("press a 2"); target_confirm('19'); A("until 7BCB == 00 3000")
A("wait %d" % GAP); dbg("b1_runic")
A("# Terra: Magic, Cure on herself; Wedge's Runic absorbs it")
release(0); terra_cure('29')
A("# the Cure and absorb animations run for about 470 frames; Vicks's action waits until they end")
A("wait %d" % AWAIT); A("dump b1_absorbed")
A("# Vicks: Dance, Wind Song (list cursor column $8939, row $893B + 2, read each frame while the list is open)")
release(2)
A("until 62CA == 02 60"); A("wait 20"); A("press a 2"); A("wait 30"); A("poke 8939 00"); A("poke 893D 00"); A("wait 4")
A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE 39"); A("press a 2")
A("# the RNG index is held while the dance runs: the roll in RandCarry returns carry clear and Vicks stumbles")
A("pokefor 00BE %s %d" % (RNG, HOLD))
A("until 7BCB == 00 3000"); A("wait %d" % HOLD); A("dump b1_stumbled")
A("# the guards get the dead status by poke; Terra's next Cure ends the battle")
A("poke 3EF0 80008000")
release(0); terra_cure('49')
A("until 628D == 01 3000")
A("dump b1_victory")
for _ in range(12): A("press a 2"); A("wait 40")
for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
          "wait 60", "until 106A == 21 900", "dump b1_after"): A(l)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
