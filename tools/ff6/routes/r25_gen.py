# r25 generator: random actions of a muddled member with special commands (RandCharAction,
# RandCmdTbl), the commands Shock, Health and Possess, running away, and the target cursor in back, pincer and side
# battles (key_target_left/right). Base: battle_setup.txt (prefix and battle head as in r16 to r23).
# Usage: python r25_gen.py <out.txt> [battles, e.g. 1,2,3]
# Env: R25_DBG=1 adds dumps after single steps.
import sys, os
from route_env import HERE
DBG = os.environ.get('R25_DBG') == '1'
r = open(HERE + 'battle_setup.txt').read().split('\n')
i = r.index('poke 00BE EE')
k0 = r.index('poke 1FF7 4D013F96FE')
j = r.index('until 106A == 21 60')
PREFIX = r[:j + 1]
BATTLE_HEAD = r[k0:i + 1]
SEL = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [1, 2, 3]
HDR = open(HERE + 'r25_header.txt').read().splitlines()
L = HDR + list(PREFIX); A = L.append
# commands: Magic 02, Morph 03, Bushido 07, Tools 09, Blitz 0A, Lore 0C, X-Magic 17, Health 1A, Shock 1B,
# Possess 1C, Magitek 1D, Fight 00, Item 01
A("# Party: HP/MP 999. Lores Aqua Rake, Aero, Big Guard, Pearl Wind; all Blitzes but Spiraler; all Bushido levels;")
A("# morph gauge full. Inventory: Elixir, NoiseBlaster, Bio Blaster, Flash, Drill, AutoCrossbow.")
A("poke 1609 E703E703E703E703")
A("poke 161E FF")
A("poke 180F E703E703E703E703")
A("poke 1834 E703E703E703E703")
A("poke 1D28 BF")
A("poke 1D29 580100")
A("poke 1CF7 FF")
A("poke 1CF6 FF")
A("poke 1869 EEA3A4A5A8AA")
A("poke 1969 090101010101")
A("# Morph: $1DD1.2 enables the command (copied to w7e3eb0 + 12, battle/init.asm:43; else InitCmdList removes it)")
A("poke 1DD1 04")
cnt = [0]
def nb(): cnt[0] += 1; return cnt[0] % 16
def menu_back():
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
def cmd_row(n, ch=0):
    for k in range(1, n + 1):
        A("press down 2"); A("until %04X == %02X 60" % (0x890F + ch, k))
def confirm(keys=(), tag=None):
    A("press a 2"); A("until 7BC2 == 38 300")
    for k in keys:
        A("press %s 2" % k); A("wait 8")
        if DBG and tag: A("dump %s_k%s" % (tag, k))
    A("poke 00BE %X9" % nb()); A("press a 2")
def cmd(row, ch=0, keys=(), tag=None):
    cmd_row(row, ch); confirm(keys, tag)
def item_elixir(row, ch=0, keys=(), tag=None):
    cmd_row(row, ch); A("press a 2"); A("until 7BC2 == 0A 300"); A("press a 2"); A("until 7B02 == 01 60")
    confirm(keys, tag)
CURSOR = ('right', 'left', 'left', 'right', 'right', 'left', 'left', 'right')
def battle_start(tag, btype, cmds, weapons, first):
    A("# Battle %s" % tag)
    A("poke 1614 0000%s" % cmds[0]); A("poke 181A 0000%s" % cmds[1]); A("poke 183F 0000%s" % cmds[2])
    A("poke 161F %s" % weapons[0]); A("poke 1825 %s" % weapons[1]); A("poke 184A %s" % weapons[2])
    A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
    if not first:
        A("forcepoke 321A FFFFFFFF")
    A("wait 30")
    for l in BATTLE_HEAD:
        A(l.replace('forcepoke 201F 00', 'forcepoke 201F %02X' % btype))
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "forcepoke 321A 00000000",
              "forcepoke 3C08 E703", "forcepoke 3BF4 E703", "dump %s_start" % tag): A(l)
def victory_and_return(tag):
    A("dump %s_victory" % tag)
    for _ in range(12): A("press a 2"); A("wait 40")
    for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
              "wait 60", "until 106A == 21 900", "dump %s_after" % tag): A(l)
first = True
if 1 in SEL:
    # Battle 1, back attack: Terra Shock, Health, Item (cursor)
    battle_start('b1', 1, ('1B1A0100', '00010101', '00010101'), ('FFFF', 'FFFF', 'FFFF'), first); first = False
    A("# Terra: Shock; then Wedge and Vicks: Fight")
    cmd(0); menu_back(); A("poke 3C00 FFFFFFFF")
    for _ in range(2): confirm(); menu_back()
    A("wait 400"); A("dump b1_shock")
    A("# Terra: Health"); A("until 7BC2 == 05 3000"); cmd(1); menu_back(); A("wait 400"); A("dump b1_health")
    A("# Terra: Item, Elixir; target cursor moved right and left in the back attack")
    A("until 7BC2 == 05 3000"); item_elixir(2, 0, CURSOR, 'b1'); menu_back(); A("poke 3C00 FFFFFFFF")
    A("wait 400"); A("dump b1_elixir")
    A("# the guards are set to 1 HP and Terra's Shock kills both (Wedge and Vicks are held at ATB 0); an end through")
    A("# the dead status poke and an Elixir split the co-sim at the victory song transfer (docs/STATUS.md)")
    A("until 7BC2 == 05 3000"); A("until 62CA == 00 60"); A("poke 3C00 01000100"); cmd(0)
    A("until 628D == 01 3000")
    victory_and_return('b1')
def blitz_pummel(ch):
    cmd_row(1, ch); A("press a 2"); A("until 7BC2 == 3D 300"); A("wait 4")
    for b in ('left', 'right', 'left'): A("press %s 2" % b); A("wait 4")
    A("poke 00BE %X9" % nb()); A("press a 2")
def lore_aqua_rake(ch):
    # the lore list keeps all 24 slots in lore order (unknown ones disabled, btlgfx/cursor.asm @835d); Aqua Rake is 3
    cmd_row(3, ch); A("press a 2"); A("until 7BC2 == 1B 300")
    for k in range(1, 4): A("press down 2"); A("until %04X == %02X 60" % (0x8927 + ch, k))
    confirm()
NRAND = int(os.environ.get('R25_NRAND', '60'))
if 2 in SEL:
    # Battle 2, pincer attack: Terra (Magic, X-Magic, Morph, Lore), Vicks and Wedge (Bushido, Blitz, Magitek, Tools)
    # act once from their menus; then Terra alone is muddled and acts at her own ATB pace
    battle_start('b2', 2, ('0217030C', '070A1D09', '00010101'), ('FFFF', '2BFF', 'FFFF'), first); first = False
    A("# Wedge and Vicks start with full ATB (forced before the battle) and their menus come first, Vicks before Wedge;")
    A("# Vicks: Item, Elixir with the cursor in the pincer attack; Wedge: Blitz Pummel; then Terra: Lore Aqua Rake")
    A("until 62CA == 02 60"); item_elixir(1, 2, CURSOR, 'b2'); A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000")
    A("until 62CA == 01 60"); A("poke 00BE %X1" % (cnt[0] % 16)); A("poke 3C00 FFFFFFFF")
    blitz_pummel(1); A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000")
    A("until 62CA == 00 3000"); A("poke 00BE %X1" % (cnt[0] % 16)); A("poke 3C00 FFFFFFFF")
    lore_aqua_rake(0); A("until 7BCB == 00 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
    A("# Terra muddled (status 2 $20; RandCharAction runs the RandCmdTbl entry of each of her four commands); status")
    A("# and HP restored once a second. After a third of the time her battle command list ($202E, 3 bytes per command)")
    A("# gets Wedge's commands (Bushido, Blitz, Magitek, Tools), after two thirds Rage, Dance, Fight, Fight")
    third = NRAND // 3
    for n in range(NRAND):
        if n == third: A("poke 202E 0703FF0A05FF1D0EFF0904FF")
        if n == 2 * third: A("poke 202E 1008FF1309FF000041000041")
        A("poke 3EE4 002000000000"); A("poke 3BF4 0F270F270F27"); A("poke 3C00 FFFFFFFF"); A("wait 60")
        if n % 10 == 9: A("dump b2_r%02d" % n)
    A("# the guards get the dead status by poke; Terra's next random action ends the battle")
    A("poke 3EE4 002000000000"); A("poke 3BF4 0F270F270F27"); A("poke 3EF0 80008000")
    A("until 628D == 01 3000")
    victory_and_return('b2')
if 3 in SEL:
    # Battle 3, side attack: Terra uses an Elixir with the cursor and Possess on a guard; then Wedge and Vicks hold L
    # and R and run away. Possess removes Terra from the party after the battle (battle_end.asm RemoveChar, as for the
    # ghosts), so it comes last in the route
    battle_start('b3', 3, ('00011C00', '00010101', '00010101'), ('FFFF', 'FFFF', 'FFFF'), first); first = False
    A("# Vicks and Wedge (full ATB at the start, menus first): Fight; then Terra: Item, Elixir with the cursor in the")
    A("# side attack")
    A("until 62CA == 02 60"); confirm(); A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000")
    A("until 62CA == 01 60"); A("poke 00BE %X1" % (cnt[0] % 16)); confirm(); A("until 7BCB == 00 3000")
    A("until 7BC2 == 05 3000"); A("until 62CA == 00 3000"); A("poke 00BE %X1" % (cnt[0] % 16)); A("poke 3C00 FFFFFFFF")
    item_elixir(1, 0, CURSOR, 'b3'); A("until 7BCB == 00 3000"); A("poke 3C00 FFFFFFFF")
    A("wait 200"); A("dump b3_elixir")
    A("# Terra: Possess on a guard")
    A("until 7BC2 == 05 3000"); A("until 62CA == 00 60"); cmd(2); A("until 7BCB == 00 3000"); A("wait 400")
    A("dump b3_possess")
    A("# the party runs: L and R held (CheckRunAway; the run difficulty $3A3B is 0 in a side attack)")
    A("press l+r 900")
    A("until 0082 == 13 3000"); A("until 106A == 21 3000"); A("dump b3_after")
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
