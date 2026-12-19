# r32 generator: H-Bomb through Setzer's Slot, list scrolling and the equip window of the battle
# item menu. Base: battle_setup.txt (prefix as in r16 to r29), battle pattern of r29 (Terra's menu first, guards held).
# Usage: python r32_gen.py <out.txt>
# Env: R32_DBG=1 adds dumps after single menu steps; R32_DOWN=<n> sets the down presses in the item list (default 8).
import sys, os
from route_env import HERE
DBG = os.environ.get('R32_DBG') == '1'
DOWN = int(os.environ.get('R32_DOWN', '8'))
r = open(HERE + 'battle_setup.txt').read().split('\n')
PREFIX = r[:r.index('until 106A == 21 60') + 1]
HDR = open(HERE + 'r32_header.txt').read().splitlines()
L = HDR + list(PREFIX); A = L.append
def dbg(tag):
    if DBG: A("dump b1_%s" % tag)
A("# Party: HP/MP 999. Terra: Fight, Slot, Item; Wedge and Vicks: Fight")
A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
A("poke 1614 0000000F01FF"); A("poke 181A 000000FFFFFF"); A("poke 183F 000000FFFFFF")
A("# Battle 1: the guards")
A("forcepoke 3218 FFFF")
A("wait 30")
for l in ("forcepoke 201F 00", "poke 1FF7 4D013F96FE", "poke 05F4 F71F7E", "poke 0594 0000CA",
          "poke 05C7 01", "poke 00E5 F71F7E0300", "poke 021B 00030A00"): A(l)
for l in ("until 7BCB == 00 3000", "until 7BC2 == 05 3000", "poke 00BE EE"): A(l)
A("# Terra's menu is open: hold her; the guards are held at ATB 0 with HP 65535")
A("forcepoke 3218 0000")
for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "poke 3328 3F", "poke 332A 3F",
          "dump b1_start"): A(l)
A("until 62CA == 00 60")
A("# Item (row 2): scroll the list down and back up, then up from the top opens the equip window")
A("press down 2"); A("until 890F == 01 60"); A("press down 2"); A("until 890F == 02 60")
A("press a 2"); A("until 7BC2 == 0A 300"); A("wait 8")
for k in range(DOWN):
    A("press down 2"); A("wait 14")
dbg('down')
for k in range(DOWN):
    A("press up 2"); A("wait 14")
dbg('up')
A("press up 2"); A("until 7BC2 == 0C 300"); A("wait 8")
A("dump b1_equip")
A("# B in the equip window redraws the item rows (ITEM_REOPEN), down closes it, B leaves the item list")
A("press b 2"); A("until 7BC2 == 0C 300"); A("wait 8")
dbg('equip_b')
A("press down 2"); A("until 7BC2 == 0A 300"); A("wait 8")
dbg('equip_closed')
A("press b 2"); A("until 7BC2 == 05 300"); A("wait 8")
A("# Slot (row 1): the reels are held 4 above the airship (reel icon = table[position >> 4], btlgfx/cursor_2.asm:")
A("# reel 1 $3x, reel 2 $4x, reel 3 $2x; a reel moves 4 down per frame and stops on the next position with the low")
A("# nibble 0 once its press is in, btlgfx/cursor.asm); $6179 (Rand of the first press) is set to 0, so the rate")
A("# checks of the second and third press pass and reel 3 does not slip past the match; three airships give H-Bomb")
A("press up 2"); A("until 890F == 01 60")
A("press a 2"); A("until 7BC2 == 08 300"); A("wait 20")
dbg('slot')
for k in range(4):
    A("press a 2")
    if k == 0: A("poke 6179 00")
    A("pokefor 7B8C 344424 30")
    dbg('reel%d' % k)
A("dump b1_reels")
A("until 7BCB == 00 3000")
A("# H-Bomb runs; then the guards get the dead status and Wedge's Fight ends the battle")
A("wait 400")
A("dump b1_hbomb")
A("poke 3EF0 80008000")
for _ in range(10): A("press a 2"); A("wait 28")
A("until 628D == 01 3000")
A("dump b1_victory")
for _ in range(12): A("press a 2"); A("wait 40")
for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
          "wait 60", "until 106A == 21 900", "dump b1_after"): A(l)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
