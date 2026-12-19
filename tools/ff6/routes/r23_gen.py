# r23 generator: Sabin's Blitzes, Man Eater, the target cursor moved left and right.
# Base: battle_setup.txt (prefix up to the free field and the battle head as in r16 to r22).
# Usage: python r23_gen.py <out.txt>
import sys, os
from route_env import HERE
DBG = os.environ.get('R23_DBG') == '1'
r = open(HERE + 'battle_setup.txt').read().split('\n')
i = r.index('poke 00BE EE')
k0 = r.index('poke 1FF7 4D013F96FE')
j = r.index('until 106A == 21 60')
PREFIX = r[:j + 1]
BATTLE_HEAD = r[k0:i + 1]
L = open(HERE + 'r23_header.txt').read().splitlines() + list(PREFIX); A = L.append
# blitz codes (data/blitz_code.asm), each button pressed alone, then A
BLITZ = {0: 'left right left', 1: 'down down+left left', 2: 'x y down up', 3: 'left down+left down down+right right',
         4: 'r l r l x y', 5: 'up up+right right down+right down down+left left', 6: 'r l x y right left',
         7: 'left up+left up up+right right down+right down down+left left'}
NAMES = ['Pummel', 'Aura Bolt', 'Suplex', 'Fire Dance', 'Mantra', 'Air Blade', 'Spiraler', 'Bum Rush']
A("# Party: HP/MP 999, status clear. Terra: Fight (Man Eater in the right hand), Blitz, Item, Lore; Wedge and Vicks:")
A("# Fight, Item. All eight Blitzes known ($1D28), all lores ($1D29), Elixir in the first item slot.")
A("poke 1609 E703E703E703E703")
A("poke 1614 0000000A010C")
A("poke 161E FF")
A("poke 161F 06FF")
A("poke 180F E703E703E703E703")
A("poke 181A 000000010101")
A("poke 1834 E703E703E703E703")
A("poke 183F 000000010101")
A("poke 1D28 FF")
A("poke 1D29 FFFFFF")
A("poke 1869 EE")
A("poke 1969 05")
cnt = [0]
def nb(): cnt[0] += 1; return cnt[0] % 16
def menu_back():
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
def cmd_row(n, ch=0):
    for k in range(1, n + 1):
        A("press down 2"); A("until %04X == %02X 60" % (0x890F + ch, k))
def confirm(keys=()):
    A("press a 2"); A("until 7BC2 == 38 300")
    for k in keys: A("press %s 2" % k); A("wait 6")
    A("poke 00BE %X9" % nb()); A("press a 2")
def blitz(n, ch=0, row=1):
    cmd_row(row, ch); A("press a 2"); A("until 7BC2 == 3D 300"); A("wait 4")
    for b in BLITZ[n].split(): A("press %s 2" % b); A("wait 4")
    A("poke 00BE %X9" % nb()); A("press a 2")
    if DBG: A("dump bz_%d_%d" % (ch, n))
def lore(n):
    cmd_row(3); A("press a 2"); A("until 7BC2 == 1B 300")
    for k in range(1, n + 1):
        A("press down 2")
        if k <= 3: A("until 8927 == %02X 60" % k)
        else: A("until 891F == %02X 60" % (k - 3)); A("until 7BC2 == 1B 60")
    confirm()
A("# Battle")
A("wait 30")
for l in BATTLE_HEAD: A(l)
for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "forcepoke 321A 00000000",
          "forcepoke 3C08 E703", "forcepoke 3BF4 E703", "dump b1_start"): A(l)
acts = [('fight',)] + [('blitz', n) for n in (0, 1, 2, 3, 4, 5, 7)]
for idx, a in enumerate(acts):
    A("# %s" % ('Terra: Fight (Man Eater)' if a[0] == 'fight' else 'Terra: Blitz %s' % NAMES[a[1]]))
    if idx > 0: A("until 7BC2 == 05 3000")
    if a[0] == 'fight': confirm()
    else: blitz(a[1])
    menu_back(); A("poke 3C00 FFFFFFFF")
    if idx == 0:
        for _ in range(2): confirm(); menu_back()
    A("wait 400")
    if idx % 2 == 1: A("dump b1_a%02d" % idx)
A("# Terra: Item, Elixir; in the target select right (party side, normal battle: no move), left (to the guards), left, right")
A("until 7BC2 == 05 3000")
cmd_row(2); A("press a 2"); A("until 7BC2 == 0A 300"); A("press a 2"); A("until 7B02 == 01 60")
confirm(('right', 'left', 'left', 'right'))
menu_back(); A("poke 3C00 FFFFFFFF")
A("wait 400")
A("dump b1_elixir")
A("# Terra: Blitz Spiraler, which removes her; the guards get the dead status by poke just before, and the Spiraler")
A("# action is the action after which CheckBattleEnd sees it (without an action the poke does not end the battle)")
A("until 7BC2 == 05 3000")
A("poke 3EF0 80008000")
blitz(6)
A("until 628D == 01 3000")
A("dump b1_victory")
for _ in range(12): A("press a 2"); A("wait 40")
for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
          "wait 60", "until 106A == 21 900", "dump b1_after"): A(l)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
