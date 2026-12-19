# r43 generator: color math HDMA ($D4, $80/$37) and mosaic ($BE) against the snes9x reference.
# Base: battle_setup.txt and r16_gen.py (Terra with Magic, all spells known, the magic list in the default order A:
# healing, attack, effect; entry n is n // 2 downs and n % 2 rights).
# Battle 1: Terra casts the spells in B1 (default Fire 3, Ice 3, Bio, Slow 2), then Bserk (42), which lands on her;
#           the guards are set to 1 HP and her own attack ends the battle (r17 mode 'berserk').
# Battle 2: Warp (51) leaves the battle (r17 mode 'escape').
# Usage: python r43_gen.py <out.txt> [keys.json]
# Env: R43_DBG=<step> dumps every <step> frames for R43_SPAN frames, R43_PRE frames after each spell's confirm
#      (drafts);
#      R43_B1=18,19,17,49 the spells of battle 1 before Bserk; R43_WB=390 the wait before Bserk; R43_W2=30 the wait
#      before battle 2.
# keys.json: {"<spell>": [[tag, width, addr, op, value(, wait(, thread))], ...]}: after the confirm wait for each
# key, hold `thread` for two frames, wait for `wait` frames, and dump there (an empty tag only waits). R43_PLUS=1,2 (drafts) adds dumps 1, 2 frames later.
import sys, os, json
from route_env import HERE
here = os.path.dirname(os.path.abspath(__file__))
DBG = int(os.environ.get('R43_DBG', '0'))
SPAN = int(os.environ.get('R43_SPAN', '240'))
PRE = int(os.environ.get('R43_PRE', '0'))
PLUS = [int(x) for x in os.environ.get('R43_PLUS', '').split(',') if x]   # drafts: dumps 1, 2, .. frames after a key
B1 = [int(x) for x in os.environ.get('R43_B1', '18,19,17,49').split(',') if x]
W2 = int(os.environ.get('R43_W2', '30'))
WB = int(os.environ.get('R43_WB', '390'))   # the wait before Bserk
keys = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
r = open(HERE + 'battle_setup.txt').read().split('\n')
i = r.index('poke 00BE EE')
k0 = r.index('poke 1FF7 4D013F96FE')
SETUP = r[:k0]
BATTLE_HEAD = r[k0:i + 1]
L = list(SETUP); A = L.append   # the header (r43_header.txt) is prepended by make_routes.py
cnt = [0]


def nb():
    cnt[0] += 1
    return cnt[0] % 16


def menu_back():
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))


def cast(n):
    A("press down 2"); A("until 890F == 01 60"); A("press a 2"); A("until 7BC2 == 0E 300")
    for _ in range(n // 2): A("press down 2"); A("wait 10")
    if n % 2: A("press right 2"); A("wait 10")
    A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2")
    if DBG:
        if PRE: A("wait %d" % PRE)
        A("dump d%02d_%03d" % (n, PRE))
        for f in range(DBG, SPAN + 1, DBG): A("wait %d" % DBG); A("dump d%02d_%03d" % (n, PRE + f))
    for k in keys.get(str(n), []):
        tag, w, addr, op, val = k[:5]
        A("until%s %s %s %s 900" % ('16' if w == 2 else '', addr, op, val))
        if len(k) > 6 and k[6] is not None:
            # hold the thread up to the dump: its frame counter (wAnimThread::AnimFrameCounter, $6A35 + 16 i) counts
            # down once a frame and the thread runs at 0; wait + 3 keeps the tables it writes unchanged until the dump
            A("poke %04X %02X" % (0x6A35 + 16 * k[6], (k[5] or 0) + 3))
        if len(k) > 5 and k[5]: A("wait %d" % k[5])   # the reference shows a step one frame later (see the header)
        if tag: A("dump %s" % tag)
        for j in PLUS:
            A("wait 1"); A("dump %s_p%d" % (tag, j))


def battle_start():
    for l in BATTLE_HEAD: A(l)
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "forcepoke 321A 00000000",
              "forcepoke 3C08 E703", "forcepoke 3BF4 E703"): A(l)


def field_return(tag):
    for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600",
              "until 00E7 == CA 100", "wait 60", "until 106A == 21 900", "dump %s" % tag): A(l)


A("# Battle 1: color math. Spells %s, then Bserk on Terra ends it" % ','.join(map(str, B1)))
A("wait 30")
battle_start()
for idx, n in enumerate(B1):
    cast(n)
    menu_back(); A("poke 3C00 FFFFFFFF")
    if idx == 0:   # Wedge and Vicks pass once (as in r16), so Terra's next menu opens after theirs
        for _ in range(2):
            A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % nb()); A("press a 2"); menu_back()
    # the last wait before Bserk: the co-sim (docs/STATUS.md, "Victory song split") needs 390 here, not 400
    A("wait %d" % (WB if idx == len(B1) - 1 else 400))
cast(42)
A("poke 3C00 01000100"); A("until 628D == 01 6000")
if DBG: A("dump b1_victory")
for _ in range(12): A("press a 2"); A("wait 40")
field_return("cm_after")
A("# Battle 2: mosaic. Warp leaves the battle")
A("wait %d" % W2)
battle_start()
cast(51)
A("until 0082 == 13 3000"); A("until 106A == 21 3000"); A("dump mo_after")
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
