# r21 summons generator. Base: battle_setup.txt (setup and battle head as in r17).
# Usage: python r21_gen.py <cfg.json> <out.txt> [rom]
# cfg: [[espers, nmessages, tag, mode, dumpevery(, prewait)], ...]; mode 'fight2' (guards to 1 HP, two Fights), 'fight1' or 'end'
# (the last summon ends the battle). Terra summons the usual way: Magic, up at the top of the list opens the esper
# window ($7BC2 == $16, CheckHasGenju), A, target select ($38), A. The first esper of a battle is equipped via $161E
# before the battle starts (ValidateSpellList reads it once at battle init). Each further esper is written into the
# battle state as ValidateSpellList fills it at init: $3344/$3345 (equipped esper, its targeting byte) and the genju
# entry of slot 0 at $208E (id, disabled byte $7F as at init, targeting and MP cost from MagicProp); the "esper used"
# mask $3F2E is cleared (UpdateEnabledMagic disables the entry after one summon per battle otherwise).
import sys, json, os
from route_env import HERE, ROM
MID = int(os.environ.get('R21_MID', '0'))   # debug: dump this many frames after each summon input
rom = open(ROM, 'rb').read()
def prop(e):
    o = 0x046AC0 + (e + 0x36) * 14          # MagicProp (C4/6AC0), attack = esper + FIRST_GENJU
    return rom[o], rom[o + 5]               # targeting, MP cost
r = open(HERE + 'battle_setup.txt').read().split('\n')
i = r.index('poke 00BE EE')
k0 = r.index('poke 1FF7 4D013F96FE')
SETUP = [l for l in r[:k0] if l != 'wait 30' or False]
SETUP = [l for l in SETUP if not l.startswith('poke 161E')]
BATTLE_HEAD = r[k0:i + 1]
cfg = json.load(open(sys.argv[1]))
L = list(SETUP); A = L.append
cnt = [0]
LAST_WAIT = {'b2': 410}
def nb(): cnt[0] += 1; return cnt[0] % 16
def menu_back():
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
for item in cfg:
    espers, nm, tag, mode, every = item[:5]
    pre = item[5] if len(item) > 5 else 30     # wait before the battle event (co-sim start phase, STATUS "r17 battle start phase")
    A("poke 161E %02X" % espers[0]); A("wait %d" % pre)
    for l in BATTLE_HEAD: A(l)
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "forcepoke 321A 00000000",
              "forcepoke 3C08 E703", "forcepoke 3BF4 E703", "dump %s_start" % tag): A(l)
    for idx, e in enumerate(espers):
        if idx > 0:
            t, mp = prop(e)
            A("poke 3344 %02X%02X" % (e, t)); A("poke 208E %02X7F%02X%02X" % (e, t, mp)); A("poke 3F2E 00")
        A("press down 2"); A("until 890F == 01 60"); A("press a 2"); A("until 7BC2 == 0E 300")
        A("press up 2"); A("until 7BC2 == 16 300"); A("press a 2"); A("until 7BC2 == 38 300")
        A("poke 00BE %X9" % nb()); A("press a 2")
        if MID: A("wait %d" % MID); A("dump %s_m%02d" % (tag, e))
        last = idx == len(espers) - 1
        if last and mode == 'end':
            A("until 628D == 01 3000"); break
        # Ragnarok (16) removes one guard (slot 7); only the remaining guard's HP is restored after it
        menu_back(); A("poke 3C00 FFFF" if e == 16 or 16 in espers[:idx] else "poke 3C00 FFFFFFFF")
        if idx == 0:
            for _ in range(2):
                A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2"); menu_back()
        # co-sim (STATUS "Victory song split"): 410 frames before Odin, the last summon of battle 2
        A("wait %d" % (LAST_WAIT.get(tag, 400) if idx == len(espers) - 2 else 400))
        if idx % every == every - 1 or last: A("dump %s_e%02d" % (tag, e))
    if mode == 'fight1':   # one guard left (Ragnarok removed the other): it goes to 1 HP, one Fight ends the battle
        A("poke 3C00 0100"); A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
        A("until 628D == 01 3000")
    if mode == 'fight2':
        A("poke 3C00 01000100")
        for q in range(2):
            A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
            if q == 0: A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("wait 400")
        A("until 628D == 01 3000")
    A("dump %s_victory" % tag)
    for m in range(1, nm + 1):
        A("until E9F5 != 00 600"); A("wait 8"); A("dump %s_msg%d" % (tag, m)); A("press a 2")
        if m < nm: A("until E9F5 == 00 600")
    for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
              "wait 60", "until 106A == 21 60", "dump %s_after" % tag): A(l)
A("quit")
open(sys.argv[2], 'w').write('\n'.join(L) + '\n')
