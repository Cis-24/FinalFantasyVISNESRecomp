# r22 generator: weapon, tool, item and lore special effects (DoAttackerEffect, DoTargetEffect,
# CalcItemEffect tools table). Base: battle_setup.txt (prefix up to the free field and the battle head as in r16 to r21).
# Usage: python r22_gen.py <cfg.json> <out.txt>
# cfg: {"battles": [{"tag", "pre", "weapons": [[R, L] x3 (Terra, Wedge, Vicks)], "acts": [...], "end": ...}, ...]}
# acts: ["fight"] | ["lore", n] | ["item", slot] | ["tool", idx]
# end: "dead" (both guards get the dead status by poke), "exploder" (guard 7 dead by poke, guard 6 at 1 HP, Lore
#      Exploder), "pepup" (Lore Pep Up, then both guards dead by poke), "smoke" (item Smoke Bomb, escape)
import sys, json
from route_env import HERE
r = open(HERE + 'battle_setup.txt').read().split('\n')
i = r.index('poke 00BE EE')
k0 = r.index('poke 1FF7 4D013F96FE')
j = r.index('until 106A == 21 60')
PREFIX = r[:j + 1]
BATTLE_HEAD = r[k0:i + 1]
cfg = json.load(open(sys.argv[1]))
L = open(HERE + 'r22_header.txt').read().splitlines() + list(PREFIX); A = L.append
INV_ID = cfg['inv']
A("# Party: HP/MP 999, status clear. Terra: Fight, Lore, Item, Tools; Wedge and Vicks: Fight, Item.")
A("poke 1609 E703E703E703E703")
A("poke 1614 0000000C0109")
A("poke 161E FF")
A("poke 180F E703E703E703E703")
A("poke 181A 000000010101")
A("poke 1834 E703E703E703E703")
A("poke 183F 000000010101")
A("# All 24 lores known ($1D29-$1D2B), inventory for Item and Tools")
A("poke 1D29 FFFFFF")
A("poke 1869 " + ''.join('%02X' % x for x in INV_ID))
A("poke 1969 " + '05' * len(INV_ID))
cnt = [0]
def nb(): cnt[0] += 1; return cnt[0] % 16
def menu_back():
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
def cmd_row(n, ch=0):
    for k in range(1, n + 1):
        A("press down 2"); A("until %04X == %02X 60" % (0x890F + ch, k))
def confirm():
    A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
def list1(t, row, scroll, state):   # one column list, 4 rows visible, cursor reset to the top
    for k in range(1, t + 1):
        A("press down 2")
        if k <= 3: A("until %04X == %02X 60" % (row, k))
        else: A("until %04X == %02X 60" % (scroll, k - 3)); A("until 7BC2 == %02X 60" % state)
def act(a, ch=0, rows={'lore': 1, 'item': 2, 'tool': 3}):
    if a[0] == 'fight':
        confirm()
    elif a[0] == 'lore':
        cmd_row(rows['lore'], ch); A("press a 2"); A("until 7BC2 == 1B 300")
        list1(a[1], 0x8927 + ch, 0x891F + ch, 0x1B); confirm()
    elif a[0] == 'item':
        cmd_row(rows['item'], ch); A("press a 2"); A("until 7BC2 == 0A 300")
        list1(a[1], 0x894F + ch, 0x8947 + ch, 0x0A)
        A("press a 2"); A("until 7B02 == 01 60"); confirm()
    elif a[0] == 'tool':
        cmd_row(rows['tool'], ch); A("press a 2"); A("until 7BC2 == 30 300")
        t = a[1]
        if t % 2: A("press right 2"); A("until %04X == 01 60" % (0x8963 + ch))
        for k in range(1, t // 2 + 1): A("press down 2"); A("until %04X == %02X 60" % (0x8967 + ch, k))
        confirm()
VICKS = {'item': 1}
for bi, b in enumerate(cfg['battles']):
    tag = b['tag']; w = b['weapons']
    A("# Battle %s" % tag)
    A("poke 161F %02X%02X" % tuple(w[0])); A("poke 1825 %02X%02X" % tuple(w[1])); A("poke 184A %02X%02X" % tuple(w[2]))
    A("poke 1614 0000"); A("poke 181A 0000"); A("poke 183F 0000")   # a member killed in the previous battle
    A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
    if bi > 0:   # the hold of the previous battle is still forced: release it for the battle start (as in r20)
        A("forcepoke 321A FFFFFFFF")
    A("wait %d" % b.get('pre', 30))
    for l in BATTLE_HEAD: A(l)
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "forcepoke 321A 00000000",
              "forcepoke 3C08 E703", "forcepoke 3BF4 E703", "dump %s_start" % tag): A(l)
    acts = b['acts']
    for idx, a in enumerate(acts):
        A("# %s %s" % (tag, ' '.join(map(str, a))))
        if idx > 0: A("until 7BC2 == 05 3000")
        act(a)
        menu_back(); A("poke 3C00 FFFFFFFF")
        if idx == 0:
            for _ in range(2):
                confirm(); menu_back()
        # co-sim under the HDMA pin (docs/STATUS.md, "Pin session 12-16"): a battle may set its own wait after an action
        A("wait %d" % b.get('waits', {}).get(str(idx), 400))
        if idx % b.get('every', 4) == b.get('every', 4) - 1: A("dump %s_a%02d" % (tag, idx))
    e = b['end']
    A("# %s end: %s" % (tag, e))
    if e != 'none': A("until 7BC2 == 05 3000")
    if b.get('endwait'): A("wait %d" % b['endwait'])   # co-sim phase of the battle end (docs/STATUS.md)
    def vicks_release():   # Terra is out: Vicks' ATB is released (as in r20)
        A("forcepoke 321C FFFF"); A("until 62CA == 02 3000"); A("until 7BC2 == 05 3000")
    if e == 'none':
        A("until 628D == 01 3000")
    elif e == 'aqua':
        A("poke 3C00 01000100"); act(['lore', 3]); A("until 628D == 01 3000")
    elif e == 'reraise_aqua':   # Life 3 on Terra (status 4 bit 2, $3EF9), Exploder on a guard at full HP: Terra
        # falls and is raised by Life 3 (action_1.asm, ReraiseEffect); then Aqua Rake on the guards at 1 HP
        A("poke 3EF9 04"); act(['lore', 23]); A("wait 300"); A("dump %s_exploder" % tag)
        A("until 62CA == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 3C00 01000100"); act(['lore', 3])
        A("until 628D == 01 3000")
    elif e == 'exploder':   # Exploder kills Terra and the first guard; Vicks' Fight finishes the other at 1 HP
        A("poke 3C00 01000100"); act(['lore', 23]); A("wait 300"); A("dump %s_exploder" % tag)
        if b['alive'] > 1: vicks_release(); confirm()
        A("until 628D == 01 3000")
    elif e == 'smoke':   # Smoke Bomb: the party escapes, back to the field
        act(['item', b['smoke']]); A("until 0082 == 13 3000"); A("until 106A == 21 3000"); A("dump %s_after" % tag)
        continue
    elif e == 'pepup':   # Pep Up removes Terra; Vicks' Fight finishes the last guard at 1 HP
        act(['lore', 18]); A("wait 300"); A("dump %s_pepup" % tag); vicks_release()
        A("poke 3C00 01000100"); confirm(); A("until 628D == 01 3000")
    A("dump %s_victory" % tag)
    for _ in range(b.get('presses', 12)): A("press a 2"); A("wait 40")
    for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
              "wait 60", "until 106A == 21 900", "dump %s_after" % tag): A(l)
A("quit")
open(sys.argv[2], 'w').write('\n'.join(L) + '\n')
