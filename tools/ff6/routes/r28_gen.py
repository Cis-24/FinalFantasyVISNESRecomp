# r28 generator: dances on their own battle backgrounds, rages, Magitek and items (animation script
# gap: ExecAnimType, magic_code00). Base: battle_setup.txt (prefix as in r16 to r26).
# Usage: python r28_gen.py <out.txt> [battles, e.g. 1,2]
# Env: R28_DBG=1 adds dumps every 5 seconds; R28_WAIT=<s> overrides the free running seconds of every battle.
import sys, os
from route_env import HERE
DBG = os.environ.get('R28_DBG') == '1'
WAIT = os.environ.get('R28_WAIT')
r = open(HERE + 'battle_setup.txt').read().split('\n')
PREFIX = r[:r.index('until 106A == 21 60') + 1]
HDR = open(HERE + 'r28_header.txt').read().splitlines()
L = HDR + list(PREFIX); A = L.append
# commands: Fight 00, Item 01, Rage 10, Dance 13, Magitek 1D, none FF
# dance list index (row * 2 + column): Wind Song 0, Forest Suite 1, Desert Aria 2, Love Sonata 3, Earth Blues 4,
# Water Rondo 5, Dusk Requiem 6, Snowman Jazz 7. Magitek list index: Fire Beam 0 .. Bio Blast 3, Heal Force 4,
# Confuser 5, X-Fer 6, TekMissile 7. Items: Revivify F1, Eyedrop F3, Remedy F5.
BATTLES = [
    dict(n=1, bg=0x03, dance=1, rage=59, terra=('magitek', 3), wait=60, note='FOREST_WOB, Forest Suite; Reach Frog; Magitek Bio Blast'),
    dict(n=2, bg=0x02, dance=2, rage=63, terra=('magitek', 5), wait=40, note='DESERT_WOB, Desert Aria; Rider; Magitek Confuser'),
    dict(n=3, bg=0x3F, dance=3, rage=None, terra=('magitek', 6), wait=240, note='NARSHE_EXT (map default), Love Sonata danced by Wedge and Vicks; Magitek X-Fer'),
    dict(n=4, bg=0x0B, dance=4, rage=149, terra=('item', 0xF1), wait=40, note='MOUNTAINS_EXT, Earth Blues; Sky Cap; Revivify'),
    dict(n=5, bg=0x0A, dance=6, rage=59, terra=('item', 0xF3), wait=40, note='CAVES, Dusk Requiem; Reach Frog; Eyedrop'),
    dict(n=6, bg=0x12, dance=7, rage=69, terra=('item', 0xF5), wait=40, note='SNOWFIELDS, Snowman Jazz; Lethal Wpn; Remedy'),
]
SEL = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [b['n'] for b in BATTLES]
cnt = [0]
def nb(): cnt[0] += 1; return cnt[0] % 16
def target_confirm():
    A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
def menu_done():
    A("until 7BCB == 00 3000")
def terra_magitek(idx):
    # Magitek is row 0; list cursor: column $893F, row $8943 (Terra = 0)
    A("until 62CA == 00 60"); A("press a 2"); A("until 7BC2 == 2A 300")
    row, col = divmod(idx, 2)
    for k in range(1, row + 1): A("press down 2"); A("until 8943 == %02X 60" % k)
    if col: A("press right 2"); A("until 893F == 01 60")
    A("press a 2"); target_confirm(); menu_done()
def terra_item():
    # Item is row 0; the item is the first entry of the inventory
    # (as in r25: A on the command, A in the list, then A once $7B02 is set opens the target select)
    A("until 62CA == 00 60"); A("press a 2"); A("until 7BC2 == 0A 300"); A("press a 2"); A("until 7B02 == 01 60")
    A("press a 2"); target_confirm(); menu_done()
def list_member(idx):
    # Wedge (Rage, row 0; the rage list holds the one known rage; Dance in battle 3) and Vicks (Dance, row 0) take
    # the same input, so the order of their two menus does not matter: A on the command, A on the list entry, A on
    # the target (the member himself). The dance list cursors of Wedge and Vicks (member m: column $8937 + m, row
    # $893B + m, read each frame by btlgfx/cursor.asm DANCE_SELECT) are set while the list is open; the menu resets
    # them when it opens, and the pokes do nothing to a rage list
    row, col = divmod(idx, 2)
    A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
    A("press a 2"); A("wait 30"); A("poke 8938 %02X%02X" % (col, col)); A("poke 893C %02X%02X" % (row, row)); A("wait 4")
    A("press a 2"); target_confirm(); menu_done()
def rage_mask(m):
    b = [0] * 32; b[m // 8] = 1 << (m % 8); return ''.join('%02X' % x for x in b)
A("# Party: HP/MP 999, all eight dances known ($1D4C)")
A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
A("poke 1D4C FF")
for b in BATTLES:
    if b['n'] not in SEL: continue
    n = b['n']; kind, arg = b['terra']
    A("# Battle %d: %s" % (n, b['note']))
    A("poke 1614 0000%s" % ('1DFFFFFF' if kind == 'magitek' else '01FFFFFF'))
    A("poke 181A 0000%sFFFFFF" % ('10' if b['rage'] is not None else '13')); A("poke 183F 000013FFFFFF")
    A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
    if b['rage'] is not None: A("poke 1D2C %s" % rage_mask(b['rage']))
    if kind == 'item': A("poke 1869 %02X" % arg); A("poke 1969 09")
    A("forcepoke 3218 FFFF")
    A("wait 30")
    # battle type normal (forced before the event, as in r27); the event with the battle background
    for l in ("forcepoke 201F 00", "poke 1FF7 4D01%02X96FE" % b['bg'], "poke 05F4 F71F7E", "poke 0594 0000CA",
              "poke 05C7 01", "poke 00E5 F71F7E0300", "poke 021B 00030A00"): A(l)
    for l in ("until 7BCB == 00 3000", "until 7BC2 == 05 3000", "poke 00BE EE"): A(l)
    A("# Terra's menu is open: hold her")
    A("forcepoke 3218 0000")
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "poke 3328 3F", "poke 332A 3F",
              "dump b%d_start" % n): A(l)
    A("# Terra: %s" % ('Magitek' if kind == 'magitek' else 'Item'))
    if kind == 'magitek': terra_magitek(arg)
    else: terra_item()
    A("# Wedge: %s and Vicks: Dance, in the order their gauges fill" % ('Rage' if b['rage'] is not None else 'Dance'))
    list_member(b['dance']); list_member(b['dance'])
    A("dump b%d_inputs" % n)
    nw = int(WAIT) if WAIT else b['wait']
    A("# Vicks dances and Wedge rages on their own for %d seconds; the guards' HP and the party's HP and status" % nw)
    A("# (1 and 2) are refreshed once a second")
    for k in range(nw):
        A("poke 3C00 FFFFFFFF"); A("poke 3BF4 E703E703E703"); A("poke 3EE4 000000000000"); A("wait 60")
        if (DBG and k % 5 == 4) or k % 20 == 19: A("dump b%d_w%03d" % (n, k))
    A("# the guards get the dead status by poke; the next action of Wedge or Vicks ends the battle")
    A("poke 3EF0 80008000")
    A("until 628D == 01 3000")
    A("dump b%d_victory" % n)
    for _ in range(12): A("press a 2"); A("wait 40")
    for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
              "wait 60", "until 106A == 21 900", "dump b%d_after" % n): A(l)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
