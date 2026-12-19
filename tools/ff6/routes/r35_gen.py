# generator for r35: python r35_gen.py <out.txt> [battle labels, comma separated, in this order]
# Gau on the Veldt: Leap (BattleEnd_02) and Gau's return after a Veldt battle (battle event 27, his AI script
# GAU_VELDT with recruit_gau and end_veldt, BattleEnd_05). Battles entered through the battle event at $7E:1FF7 as in
# r16 to r34 (event battle 1, the Narshe guards in monster slots 2 and 3); the Veldt flags $11E4 are forced through
# `pokefor` because an event battle sets them from $1ED7 (field/event.asm).
# Env: R35_DBG=1 adds a dump every second press; R35_P=<label>:<presses>,... overrides the press counts;
# R35_PRE=<label>:<frames>,... the wait before a battle; R35_ZBE=<hex> the RNG index held at the battle end.
import sys, os, textwrap
from route_env import HERE, ROUTES
DBG = os.environ.get('R35_DBG') == '1'
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r35_header.txt').read().rstrip('\n').split('\n')
P = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R35_P', '').split(',') if x))
PRE = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R35_PRE', '').split(',') if x))
ZBE = os.environ.get('R35_ZBE', '66')
# R35_LW=<frames>: wait between the opening of Gau's menu and the Leap press (the battle end phase, docs/STATUS.md)
LW = int(os.environ.get('R35_LW', '0'))
# field values: Wedge's record ($1806) actor $20, graphics $0E, commands Fight, Item, Item, Item ($181C); party byte
# of record 14 ($185E) $49; $1EDF $C0 (Gau not available); record 11 ($1797, Gau's) empty: actor $FF, byte 30 $FF
REC11 = 0x1797
REC11_EMPTY = 'FF' + '00' * 29 + 'FF' + '00' * 6
# Gau's record for the return: Wedge's record with actor and graphics $0B (Gau) and Gau's commands
# Wedge's record in the field ($1806, 37 bytes; HP and MP 999 as the route sets them)
WEDGE = bytes.fromhex('200E9684838684FF01E703E703E703E7030000000000000101012823 2E1DFF0A5A6984FFFF'.replace(' ', ''))
g = bytearray(WEDGE); g[0] = g[1] = 0x0B; g[22:26] = bytes([0x00, 0x11, 0x10, 0x01])  # Fight, Leap, Rage, Item
REC11_GAU = g.hex().upper()
# party byte of a character record: $1850 + record; the field keeps a copy in the character object ($0867 + $29 *
# record) and writes it back (field/obj.asm PushCharFlags), so both are set
def party(rec, v):
    return ['poke %X %s' % (0x1850 + rec, v), 'poke %X %s' % (0x0867 + 0x29 * rec, v)]
ALL = [
    dict(lab='leap', kind='leap', presses=8, pre_wait=30,
         note='Leap on the Veldt: Wedge\'s record carries Gau (actor $0B, graphics $0B) with Leap as his first command, '
              '$1EDF bit 3 (Gau available) set and $11E4 at $02 (on the Veldt, no return), so the Leap command is '
              'enabled; only his ATB is released, A selects Leap, the leap hides him and ends the battle '
              '(BattleEnd_02 removes his record from the party, then LearnRage)'),
    dict(lab='return', kind='return', hit=False, presses=16,
         note='Gau\'s return: record 11 is Gau (actor $0B) outside the party, $1EDF bit 3 clear and $11E4 at $03, so '
              'the battle adds him as a hidden enemy character in slot 3 (character AI $0A, AI script GAU_VELDT); '
              'the party is held at ATB 0 (slots 0 to 2, his slot is never forced), the guards get the dead status, '
              'and the RNG index zbe ($BE) is held at a value whose next 14 table entries are below $A0, so Gau '
              'appears (battle event 27); battle switch 13 bit 1 (Gau obtained, $1DD2 in the field) is set, so on his '
              'turn he recruits himself (AI effect $03) and ends the battle with end_veldt (AI effect $09, '
              'BattleEnd_05); with the switch clear he only says he is hungry, each turn'),
    dict(lab='hit', kind='return', hit=True, presses=16,
         note='Gau appears and is hit: as before with switch 13 clear (Gau not obtained) and his ATB (slot 3) held at '
              '0; Terra\'s ATB is released once he '
              'has appeared, and her Fight hits him: his counter runs battle event 28 (Gau runs away) and ends the '
              'battle'),
]
sel = sys.argv[2].split(',') if len(sys.argv) > 2 else [a['lab'] for a in ALL]
B = [next(a for a in ALL if a['lab'] == x) for x in sel]
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
REFRESH = ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000']
ENTER = ['forcepoke 201F 00',
         'poke 1FF7 4D013F96FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300']
FIELD_BACK = ['until 0082 == 13 6000', 'until16 00E5 == 0000 600', 'until 00E7 == CA 100', 'wait 60', 'until 106A == 21 900']
def presses(lab, n, tag='s'):
    o = []
    for i in range(n):
        o += ['press a 2', 'wait 58'] + (['dump %s_%s%02d' % (lab, tag, i)] if DBG and i % 2 == 1 else [])
    return o
for a in B:
    lab = a['lab']
    n = P.get(lab, a['presses'])
    out += ['# ' + l for l in textwrap.wrap('Battle: %s. %s' % (lab, a['note']), 116)]
    out += ['wait %d' % PRE.get(lab, a.get('pre_wait', 40))]
    out += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703']
    if a['kind'] == 'leap':
        out += ['poke 1806 0B0B', 'poke 181C 11001001', 'poke 1EDF C8',
                '# only Gau\'s ATB (slot 1) is released until his menu opens; slot 3 is not forced (Gau\'s return)']
        out += ['forcepoke 3218 0000FFFF0000'] + ENTER + ['pokefor 11E4 02 90',
                'until 7BCB == 00 3000', 'until 7BC2 == 05 3000', 'forcepoke 3218 000000000000',
                'poke 3C1C 0F270F270F27', 'dump %s_start' % lab] + (['wait %d' % LW] if LW else [])
        out += presses(lab, n) + ['dump %s_pre' % lab] + FIELD_BACK + ['dump %s_after' % lab]
        out += ['# Wedge back: actor and graphics, commands, party byte (BattleEnd_02 removed him)',
                'poke 1806 200E', 'poke 181C 00010101'] + party(14, '49') + ['poke 1EDF C0']
    else:
        out += ['poke %X %s' % (REC11, REC11_GAU)] + party(11, '00') + ['poke 1EDF C0',
                'forcepoke 3218 000000000000'] + (['forcepoke 321E 0000'] if a['hit'] else ['poke 1DD2 02']) + ENTER + [
                'pokefor 11E4 03 90',
                'until 7BCB == 00 3000', 'wait 120', 'poke 3C1C 0F270F270F27', 'dump %s_start' % lab]
        out += REFRESH + ['wait 60', 'dump %s_kill' % lab,
                '# the dead status on both guards (monster slots 2 and 3), then zbe held through the battle end check',
                'poke 3EF0 80008000', 'pokefor 00BE %s 180' % ZBE, 'dump %s_end' % lab]
        if a['hit']:
            # A closes the dialog of battle event 27; then Terra's menu opens and her Fight targets Gau
            out += presses(lab, 4, 'd') + ['forcepoke 3218 FFFF', 'until 7BC2 == 05 3000',
                    'forcepoke 3218 0000', 'dump %s_menu' % lab] + presses(lab, n)
        else:
            out += presses(lab, n)
        out += ['dump %s_pre' % lab] + FIELD_BACK + ['dump %s_after' % lab]
        out += ['# record 11 empty again and out of the party, Gau not available, switch 13 clear',
                'poke %X %s' % (REC11, REC11_EMPTY)] + party(11, '00') + ['poke 1EDF C0', 'poke 1DD2 00']
out += ['quit']
for l in out:
    assert len(l) < 200, l
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
