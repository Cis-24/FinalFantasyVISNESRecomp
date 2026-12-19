# r42 generator: the monster side of the Mode 7 attacks against the reference.
# Battle 1: H-Bomb through Terra's Slot against the Narshe guards (pattern of r32_gen.py, without the item menu part).
# Battle 2: Doom Dragon (formation 300), S. Cross as the first of its three AI picks (RNG index held at $7F: the next
#           eight RNGTbl values are below $56, so AIRand3 picks the first attack).
# Battle 3: Goddess (formation 469), Overcast with battle var 3 above 8 (as in r24).
# Battles 2 and 3 are entered like r30 (event at $7E:1FF7, formation forced through `pokefor 11E0`). The monster in
# slot 0 is held at ATB 0 by forcepoke ($3220) and released at a known point by forcing its gauge to $FFFF.
# Every battle pokes $E9F0 to 0 at its start; LoadMode7AnimGfx sets it to $FF, which marks the start of the effect.
# Usage: python r42_gen.py <out.txt> [keys.json]
# Env: R42_DBG=<step> dumps every <step> frames for R42_SPAN frames after the effect start (drafts);
#      R42_BATTLES=1,2,3 selects the battles; R42_Z0E=<hex> (default 00) is poked into the frame counter $0E once
#      Overcast's amplitude $E9F0 reaches R42_Z0E_AT (default F9, its first rotation step).
# keys.json: {"1": [[tag, width, addr, op, value], ...], ...}: after the effect start wait for each key, dump there
# (an empty tag only waits).
import sys, os, json
from route_env import HERE
DBG = int(os.environ.get('R42_DBG', '0'))
SPAN = int(os.environ.get('R42_SPAN', '600'))
SEL = [int(x) for x in os.environ.get('R42_BATTLES', '1,2,3').split(',')]
Z0E = os.environ.get('R42_Z0E', '00')
Z0E_AT = os.environ.get('R42_Z0E_AT', 'F9')
keys = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
r = open(HERE + 'battle_setup.txt').read().split('\n')
PREFIX = r[:r.index('until 106A == 21 60') + 1]
L = list(PREFIX); A = L.append   # the header (r42_header.txt) is prepended by make_routes.py
HPP = ["poke 1609 E703E703E703E703", "poke 180F E703E703E703E703", "poke 1834 E703E703E703E703"]


def effect(n):
    """wait for the effect start, then draft dumps or keyed dumps"""
    A("until E9F0 == FF 1500")
    if n == 3 and Z0E != 'none':
        # Overcast's rotation angle is -2 * $0E (magic_init_94); $0E counts the main loop frames of the battle, which
        # differ between the two sides by their lag history, so both get the same $0E at the same rotation step
        A("until E9F0 == %s 300" % Z0E_AT); A("poke 000E %s" % Z0E)
    if DBG:
        A("dump b%d_e000" % n)
        for f in range(DBG, SPAN + 1, DBG):
            A("wait %d" % DBG); A("dump b%d_e%03d" % (n, f))
    for tag, w, addr, op, val in keys.get(str(n), []):
        A("until%s %s %s %s 900" % ('16' if w == 2 else '', addr, op, val))
        if tag: A("dump %s" % tag)


def field_return(n):
    for l in ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600",
              "until 00E7 == CA 100", "wait 60", "until 106A == 21 900"):
        A(l)
    # the last dump gets a tag of its own: masks.toml keys masks by tag, and b3_after is a dump of other routes
    if DBG or n == SEL[-1]: A("dump %s" % ("m7_after" if not DBG and n == SEL[-1] else "b%d_after" % n))


A("# Party: HP/MP 999. Terra: Fight, Slot, Item; Wedge and Vicks: Fight")
for l in HPP: A(l)
A("poke 1614 0000000F01FF"); A("poke 181A 000000FFFFFF"); A("poke 183F 000000FFFFFF")

if 1 in SEL:
    A("# Battle 1: the guards. H-Bomb through the Slot (reels held as in r32)")
    A("forcepoke 3218 FFFF")
    A("wait 30")
    for l in ("forcepoke 201F 00", "poke 1FF7 4D013F96FE", "poke 05F4 F71F7E", "poke 0594 0000CA",
              "poke 05C7 01", "poke 00E5 F71F7E0300", "poke 021B 00030A00"): A(l)
    for l in ("until 7BCB == 00 3000", "until 7BC2 == 05 3000", "poke 00BE EE"): A(l)
    A("forcepoke 3218 0000")
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "poke 3328 3F", "poke 332A 3F",
              "poke E9F0 00"): A(l)
    if DBG: A("dump b1_start")
    A("until 62CA == 00 60")
    A("# Slot (row 1): three airships give H-Bomb (r32)")
    A("press down 2"); A("until 890F == 01 60")
    A("press a 2"); A("until 7BC2 == 08 300"); A("wait 20")
    for k in range(4):
        A("press a 2")
        if k == 0: A("poke 6179 00")
        A("pokefor 7B8C 344424 30")
    effect(1)
    A("until 7BCB == 00 3000")
    A("wait 200")
    A("poke 3EF0 80008000")
    for _ in range(10): A("press a 2"); A("wait 28")
    A("until 628D == 01 3000")
    if DBG: A("dump b1_victory")
    for _ in range(12): A("press a 2"); A("wait 40")
    field_return(1)

MON = {2: dict(b=300, rng='7F', pre=[], note='Doom Dragon: S. Cross as the first of three picks, the RNG index held at $7F'),
       3: dict(b=469, rng='7F', pre=['poke 3EB3 09'],
               note='Goddess: battle var 3 above 8, Overcast; the RNG index held at $7F for its hit rolls')}
for n in (2, 3):
    if n not in SEL: continue
    a = MON[n]; b = a['b']
    A("# Battle %d: formation %d. %s" % (n, b, a['note']))
    A("wait 30")
    A("forcepoke 3218 FFFFFFFFFFFFFFFF0000")   # party menus open first, the monster in slot 0 held at ATB 0
    for l in HPP: A(l)
    for l in ('forcepoke 201F 00', 'poke 1FF7 4D013F96FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01',
              'poke 00E5 F71F7E0300', 'pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8), 'poke 021B 00030A00',
              'until 7BCB == 00 3000', 'until 7BC2 == 05 3000', 'forcepoke 3218 00000000000000000000'):
        A(l)
    A("poke 3BFC 204E"); A("poke 3C24 204E"); A("poke 3C1C 0F270F270F27"); A("poke 3BF4 0F270F270F27")
    for l in a['pre']: A(l)
    A("poke E9F0 00")
    if DBG: A("dump b%d_start" % n)
    # one turn: the gauge forced to $FFFF overflows at once; forced back to 0 it cannot overflow again
    if a['rng']: A("pokefor 00BE %s 30" % a['rng'])
    A("forcepoke 3220 FFFF")
    if a['rng']: A("pokefor 00BE %s 8" % a['rng'])
    else: A("wait 8")
    A("forcepoke 3220 0000")
    effect(n)
    A("until 7BCB == 00 3000")
    A("wait 120")
    A("poke 3BF4 0F270F270F27"); A("poke 3EE4 0000000000000000")
    A("poke 3EEC 8000")
    for i in range(6): A("poke 3BF4 0F270F270F27"); A("press a 2"); A("wait 58")
    for i in range(10): A("press a 2"); A("wait 58")
    if DBG: A("dump b%d_pre" % n)
    A("until 628D == 01 6000")
    if DBG: A("dump b%d_victory" % n)
    for _ in range(12): A("press a 2"); A("wait 40")
    field_return(n)
A("quit")
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
