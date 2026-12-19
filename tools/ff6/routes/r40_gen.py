# r40 generator: the single entries left in the battle dispatch coverage table that some code path of
# the game reaches. Base: battle_setup.txt (prefix as in r16 to r39).
# Usage: python r40_gen.py <out.txt> [battle labels, comma separated, in this order]
# Env: R40_DBG=1 adds dumps after single steps; R40_TDOWN the down presses at Terra's item target cursor (1);
# R40_P=<label>:<presses>,... and R40_PRE=<label>:<frames>,... override the press counts and the wait before a
# monster battle; R40_CHAD_HOLD the frames of the RNG hold in the Chadarnook battle (300, 0 = none), R40_CHAD_DELAY
# the frames before it (0), R40_AFTER_I the press after which it starts (1); R40_CHAD_TRACE=1 dumps every 6 frames
# for 240 frames after the first press instead; R40_END the party slot whose Fight ends battle 1 after the dead
# status poke (3, the fourth member; Terra's Fight there split the co-sim at the victory song transfer).
import sys, os, textwrap
from route_env import HERE
DBG = os.environ.get('R40_DBG') == '1'
TDOWN = int(os.environ.get('R40_TDOWN', '1'))
r = open(HERE + 'battle_setup.txt').read().split('\n')
PREFIX = r[:r.index('until 106A == 21 60') + 1]
HP = os.path.exists(HERE + 'r40_header.txt')
HDR = open(HERE + 'r40_header.txt').read().splitlines() if HP else ['# r40 draft']
L = HDR + list(PREFIX); A = L.append
def dbg(tag):
    if DBG: A("dump " + tag)
def note(s):
    for l in textwrap.wrap(s, 116): A('# ' + l)
ENTER = ("forcepoke 201F 00", "poke 1FF7 4D013F96FE", "poke 05F4 F71F7E", "poke 0594 0000CA",
         "poke 05C7 01", "poke 00E5 F71F7E0300", "poke 021B 00030A00")
FIELD_BACK = ("until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600", "until 00E7 == CA 100",
              "wait 60", "until 106A == 21 900")
# Vicks' record (15) as the base of a fourth member in record 1 (Locke's actor and graphics), Fight only
REC4 = '0101' + '9588828A92FF' + '01' + 'E703E703E703E703' + '000000' + '0000' + '00FFFFFF' + '29242D1C' + 'FF' + \
       '0A5A6984FFFF'
assert len(REC4) == 74

def battle_party4():
    note("Battle 1: the guards with a party of four. Record 1 is filled from Vicks' record with Locke's actor and "
         "graphics and put into battle slot 4 of party 1 ($1851 = $59), so the battle menus draw the fourth "
         "slot's name, HP and gauge (DrawCharSlot4Info). Equipment: Terra a shield in the right hand and her Dirk in "
         "the left, Wedge his MithrilBlade in the left hand and the right hand empty, Vicks a shield in each hand "
         "(UpdateEquip: weapon hands 1, 9 and 0). Terra has Fight, Slot and Item; Wedge gets the zombie status once "
         "the battle runs, and Terra's Revivify removes it; then her Slot is held at 7, 7, 7 (Joker Doom on the "
         "monsters). After the dead status poke on the guards the fourth member's Fight ends the battle.")
    A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
    A("poke 1614 0000000F01FF"); A("poke 181A 000000FFFFFF"); A("poke 183F 000000FFFFFF")
    A("poke 161F 5A01"); A("poke 1825 FF0A"); A("poke 184A 5A5A")
    A("poke 1625 " + REC4); A("poke 1851 59"); A("poke 0890 59")
    A("poke 1869 F1"); A("poke 1969 09")
    A("forcepoke 3218 FFFF000000000000")
    A("wait 30")
    for l in ENTER: A(l)
    for l in ("until 7BCB == 00 3000", "until 7BC2 == 05 3000", "poke 00BE EE"): A(l)
    A("# Terra's menu is open: hold her; the guards are held at ATB 0 with HP 65535; Wedge becomes a zombie")
    A("forcepoke 3218 0000000000000000")
    for l in ("poke 3C00 FFFFFFFF", "poke 3C28 FFFFFFFF", "forcepoke 3224 00000000", "poke 3328 3F", "poke 332A 3F",
              "poke 3EE6 02", "dump b1_start"): A(l)
    A("# Terra: Item (row 2), Revivify (the first list entry), the target cursor moved down to Wedge")
    A("until 62CA == 00 60"); A("press down 2"); A("until 890F == 01 60"); A("press down 2"); A("until 890F == 02 60")
    A("press a 2"); A("until 7BC2 == 0A 300"); A("wait 8"); A("press a 2"); A("until 7B02 == 01 60"); A("press a 2")
    A("until 7BC2 == 38 300"); A("wait 8"); dbg("b1_target0")
    for _ in range(TDOWN): A("press down 2"); A("wait 8")
    dbg("b1_target1")
    A("press a 2"); A("until 7BCB == 00 3000"); A("wait 200"); A("dump b1_revivify")
    A("# Terra again: Slot (row 1), the reels held at 7, 7, 7 ($x4 above the stop at $00 of each reel table)")
    A("forcepoke 3218 FFFF"); A("until 7BC2 == 05 3000"); A("forcepoke 3218 0000")
    A("until 62CA == 00 60"); A("wait 20"); A("press down 2"); A("until 890F == 01 60")
    A("press a 2"); A("until 7BC2 == 08 300"); A("wait 20")
    dbg("b1_slot")
    for k in range(4):
        A("press a 2")
        if k == 0: A("poke 6179 00")
        A("pokefor 7B8C 040404 30")
        dbg("b1_reel%d" % k)
    A("dump b1_reels")
    A("until 7BCB == 00 3000")
    A("wait 400")
    A("dump b1_joker")
    END = int(os.environ.get('R40_END', '3'))
    who = ('Terra', 'Wedge', 'Vicks', 'the fourth member')[END]
    A("# the guards get the dead status by poke; the next Fight (%s) ends the battle" % who)
    A("poke 3EF0 80008000")
    A("forcepoke %04X FFFF" % (0x3218 + 2 * END)); A("until 7BC2 == 05 3000"); A("forcepoke %04X 0000" % (0x3218 + 2 * END))
    A("until 62CA == %02X 60" % END); A("wait 20")
    A("press a 2"); A("until 7BC2 == 38 300"); A("press a 2")
    A("until 628D == 01 3000")
    A("dump b1_victory")
    for _ in range(12): A("press a 2"); A("wait 40")
    for l in FIELD_BACK: A(l)
    A("# the fourth member leaves party 1 again (party byte and its copy in the field object, $0867 + $29 * 1)")
    A("poke 1851 00"); A("poke 0890 00")
    A("dump b1_after")

from route_env import formation
P = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R40_P', '').split(',') if x))
PRE = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R40_PRE', '').split(',') if x))
REFRESH = ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000']
CHAD_HOLD = int(os.environ.get('R40_CHAD_HOLD', '300')); CHAD_DELAY = int(os.environ.get('R40_CHAD_DELAY', '0'))
CHAD_AFTER = ((['wait %d' % CHAD_DELAY] if CHAD_DELAY else []) + ['pokefor 00BE 19 %d' % CHAD_HOLD]) if CHAD_HOLD else []
if os.environ.get('R40_CHAD_TRACE') == '1':
    CHAD_AFTER = sum((['wait 6', 'dump chad_t%03d' % (6 * k)] for k in range(1, 41)), [])
def mhp(slot, v):
    return ['poke %X %02X%02X' % (a + 2 * slot, v & 0xff, v >> 8) for a in (0x3BFC, 0x3C24)]
MON = [
    dict(lab='chad', b=456, menu=mhp(0, 20000) + mhp(1, 20000) + ['poke 3DB4 01', 'forcepoke 3220 0000'],
         after_first=CHAD_AFTER, presses=10,
         note='Chadarnook (formation 456): the girl (monster 286) at 20000 HP with her monster switch 0 set (no '
              'dialog) and her ATB held at 0 (a forcepoke, so this battle comes last). The Fight of the first open menu '
              'hits her; her counter to a hit (AI condition $05) draws one of nothing, Fight and Phantasm (AI command '
              '$F0 $FE $EE $E1, AIRand3: RandA(3) on RNGTbl). The RNG index $BE is held at $19 for 300 frames from the '
              'confirm: RNGTbl[$1A] to RNGTbl[$1F] are all at least $AB, so the draw is Phantasm, whose target effect '
              'sets the phantasm flag on each character (TARGET_EFFECT $3E); its sap damage then ends the battle '
              'after the dead status poke'),
    dict(lab='icedragon', b=366, menu=mhp(4, 30000), presses=16,
         note='Ice Dragon (formation 366, monster 329 in slot 5) at 30000 HP: its first turn draws N.Cross in two of '
              'three (AI command $F0 $EE $C5 $C5), which sets the frozen status on the characters it hits '
              '(SET_STATUS FROZEN, the freeze counter)'),
    dict(lab='ifrit', b=439, menu=mhp(0, 20000), start=['poke 3EB3 05'], presses=16,
         note='Ifrit (formation 439, monster 265 in slot 1; Shiva and a second pair hidden in slots 2 to 4) with '
              'battle variable 3 ($3EB3) at 5: his first turn hides himself without allowing the battle to end '
              '(AI command $F5 $0A $04 $01, MONSTER_ENTRY_EXIT $04) and brings Shiva in'),
]
def battle_mon(a):
    lab, b = a['lab'], a['b']
    n = P.get(lab, a['presses'])
    note('Battle %s: formation %d. %s' % (lab, b, a['note']))
    A('wait %d' % PRE.get(lab, 40))
    A('forcepoke 3218 FFFFFFFFFFFFFFFF')
    A("poke 1609 E703E703E703E703"); A("poke 180F E703E703E703E703"); A("poke 1834 E703E703E703E703")
    for l in ENTER[:-1]: A(l)
    A('pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8)); A(ENTER[-1])
    A('until 7BCB == 00 3000')
    for l in a.get('start', []): A(l)
    A('until 7BC2 == 05 3000'); A('forcepoke 3218 0000000000000000')
    for l in a['menu']: A(l)
    A('poke 3C1C 0F270F270F27'); A('dump %s_start' % lab)
    for i in range(n):
        for l in REFRESH: A(l)
        A('press a 2')
        if i == int(os.environ.get('R40_AFTER_I', '1')):
            for l in a.get('after_first', []): A(l)
        A('wait 58')
        if DBG and i % 2 == 1: A('dump %s_s%02d' % (lab, i))
    A('dump %s_p' % lab)
    slots = [i for i, m in enumerate(formation(b)[1]) if m != 0x1ff]
    for s in slots: A('poke %X 8000' % (0x3EE4 + 2 * (4 + s)))
    for i in range(6):
        A('poke 3BF4 0F270F270F27'); A('press a 2'); A('wait 58')
        if DBG: A('dump %s_k%d' % (lab, i))
    for i in range(10): A('press a 2'); A('wait 58')
    A('dump %s_pre' % lab); A('until 628D == 01 6000'); A('dump %s_victory' % lab)
    for i in range(12): A('press a 2'); A('wait 40')
    for l in FIELD_BACK: A(l)
    A('dump %s_after' % lab)

ALL = dict(party4=battle_party4)
for lab in ('icedragon', 'ifrit', 'chad'):
    a = next(x for x in MON if x['lab'] == lab)
    ALL[lab] = (lambda a: lambda: battle_mon(a))(a)
sel = sys.argv[2].split(',') if len(sys.argv) > 2 else list(ALL)
for s in sel: ALL[s]()
A("quit")
for l in L: assert len(l) < 200, l
open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
