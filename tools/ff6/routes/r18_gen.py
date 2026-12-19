# generator for r18; usage: r18_gen.py out.txt
import sys
from route_env import ROUTES
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]   # until 0019 == 09 ... until 106A == 21 60  (lines 10..36)
assert prefix[0].startswith('until 0019 == 09') and prefix[-1].startswith('until 106A')
battles = [("a", (3, 4, 13), 5), ("b", (15, 0, 1), 4), ("c", (11, 6, 20), 4)]
hdr = """# r18: level ups with an esper equipped (PLAN phase 8). Three battles against the two Narshe guards, entered like r14
# (prefix until $106A == 21, event at $7E:1FF7), each ending with Fights (guards at 1 HP). Before the last blow the party
# is set to level 1 with a little experience, so the victory runs CheckLevelUp and DoLevelUp for each member several
# times. Each member carries an esper ($161E + 37 * slot): battle a: Siren, Terrato, Bahamut (HP 10, 30, 50 percent),
# battle b: Crusader, Ramuh, Ifrit (MP 50 percent, stamina, strength), battle c: Odin, Maduin, Phantom (speed, magic
# power, MP 10 percent), which takes the targets of the esper bonus table and learns spells from the esper at the win.
# A wait of 30 frames precedes each battle start (see docs/STATUS.md, "r17 battle start phase").
# Generated with tools/ff6/routes/r18_gen.py (see make_routes.py there).
"""
party = ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.', 'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703', 'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101']
out = [hdr.rstrip(chr(10))] + prefix + party
')] + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.','poke 1609 E703E703E703E703','poke 1614 000000020101','poke 161E 00','poke 180F E703E703E703E703','poke 181A 000000010101','poke 1834 E703E703E703E703','poke 183F 000000010101']
for (tag, esp, nmsg), bt in zip(battles, (2, 3, 2)):
    out += [f"# Battle {tag}", "wait 30",
        "poke 1FF7 4D013F96FE","poke 05F4 F71F7E","poke 0594 0000CA","poke 05C7 01","poke 00E5 F71F7E0300",
        "until 8233 == 3F 300",f"forcepoke 201F {bt:02X}","poke 021B 00030A00","until 7BCB == 00 3000","until 7BC2 == 05 3000",
        "poke 00BE EE","poke 3C00 01000100","poke 3C28 01000100","forcepoke 3224 00000000",
        f"poke 161E {esp[0]:02X}", "poke 1608 01", "poke 1611 000900",
        f"poke 1824 {esp[1]:02X}", "poke 180E 01", "poke 1817 000900",
        f"poke 1849 {esp[2]:02X}", "poke 1833 01", "poke 183C 000900",
        f"dump {tag}_start",
        "press a 2","until 7BC2 == 38 300","poke 00BE 49","press a 2","until 7BCB == 00 3000","until 7BC2 == 05 3000",
        "poke 00BE 41","press a 2","until 7BC2 == 38 300","poke 00BE 59","press a 2","until 628D == 01 3000",
        f"dump {tag}_victory"]
    for i in range(1, nmsg + 1):
        out += ["until E9F5 != 00 600","wait 8",f"dump {tag}_msg{i}","press a 2","until E9F5 == 00 600"]
    out += ["until16 1501 == 0182 1200","until 0082 == 13 3000","until16 00E5 == 0000 600","until 00E7 == CA 100",
            "wait 60","until 106A == 21 60",f"dump {tag}_after"]
out.append("quit")
open(sys.argv[1], 'w').write('\n'.join(out) + '\n')
