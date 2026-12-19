# generator for r36: python r36_gen.py <out.txt> [battle labels, comma separated, in this order]
# Banon's death (BattleEnd_03, LoseBattle with battle message $36) and battle event 30 (Kefka kills Gestahl, the
# message in the top window, battle event command $00). Battles entered through the battle event at $7E:1FF7 as in
# r16 to r35 (event battle 1, the Narshe guards in monster slots 2 and 3); formation 393 forced through $11E0.
# Env: R36_DBG=1 adds a dump every second press; R36_P=<label>:<presses>,... overrides the press counts;
# R36_PRE=<label>:<frames>,... the wait before a battle; R36_LW=<frames> the wait between Terra's menu and the first
# press of the Banon battle; R36_LEAD=<frames> the frames between the start of the event battle and its first press.
import sys, os, textwrap
from route_env import HERE, ROUTES
DBG = os.environ.get('R36_DBG') == '1'
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r36_header.txt').read().rstrip('\n').split('\n')
P = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R36_P', '').split(',') if x))
PRE = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R36_PRE', '').split(',') if x))
LW = int(os.environ.get('R36_LW', '0'))
LEAD = int(os.environ.get('R36_LEAD', '120'))
# character records: actor and graphics (offsets 0 and 1); field values Terra 00 00, Wedge 20 0E, Vicks 21 0E
REC = {'terra': 0x1600, 'wedge': 0x1806, 'vicks': 0x182B}
FIELD = {'terra': '0000', 'wedge': '200E', 'vicks': '210E'}
ALL = [
    dict(lab='gestahl', kind='event', b=393, recs={'terra': '0015', 'wedge': '0116'}, presses=110,
         note='the event monster 379 runs battle event 30 (Kefka kills Gestahl, AI script EVENT with battle id 393): '
              'the script animates actor 0 as Kefka and actor 1 as Gestahl, so Terra\'s record carries Kefka\'s '
              'graphics ($15) and Wedge\'s record actor 1 with Gestahl\'s graphics ($16); its three Fire 3 lines are '
              'messages in the top window (battle event command $00); then the battle ends by itself'),
    dict(lab='banon', kind='banon', recs={'wedge': '0E11'}, presses=4,
         note='Banon\'s death: Wedge\'s record carries Banon (actor $0E, graphics $11, slot 1); only Terra\'s ATB is '
              'released until her menu opens, then Banon gets the wound status and Terra\'s Fight hits a guard; '
              'after her action AfterAction1 finds Banon wounded and sets the end of battle event 3, and '
              'CheckBattleEnd runs BattleEnd_03 (LoseBattle with the message "Banon fell", game over flag $1DD1 '
              'bit 0, which the field keeps; the route clears it afterwards)'),
]
sel = sys.argv[2].split(',') if len(sys.argv) > 2 else [a['lab'] for a in ALL]
B = [next(a for a in ALL if a['lab'] == x) for x in sel]
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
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
    # host_main.c reads script lines into 256 bytes, so the note is wrapped (a longer line's rest parses as a command)
    out += ['# ' + l for l in textwrap.wrap('Battle: %s. %s' % (lab, a['note']), 116)]
    out += ['wait %d' % PRE.get(lab, a.get('pre_wait', 40))]
    for k, v in sorted(a['recs'].items()):
        out += ['poke %X %s' % (REC[k], v)]
    if a['kind'] == 'event':
        # the party is held at ATB 0 from the start (no menu); HP 9999 in the records, the battle ends by itself, so
        # no WRAM poke follows the battle start
        out += ['forcepoke 3218 0000000000000000',
                'poke 1609 0F270F27E703E703', 'poke 180F 0F270F27E703E703', 'poke 1834 0F270F27E703E703']
        out += ENTER + ['pokefor 11E0 %02X%02X 90' % (a['b'] & 0xff, a['b'] >> 8), 'poke 021B 00030A00',
                        'until 7BCB == 00 3000', 'wait %d' % LEAD, 'dump %s_start' % lab]
        out += presses(lab, n) + ['dump %s_pre' % lab] + FIELD_BACK + ['dump %s_after' % lab]
    else:
        out += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
                '# only Terra\'s ATB (slot 0) is released until her menu opens']
        out += ['forcepoke 3218 FFFF00000000'] + ENTER + [
                'until 7BCB == 00 3000', 'until 7BC2 == 05 3000', 'forcepoke 3218 000000000000',
                'poke 3C1C 0F270F270F27', 'dump %s_start' % lab,
                '# the wound status on Banon (slot 1)', 'poke 3EE6 8000'] + (['wait %d' % LW] if LW else [])
        out += presses(lab, n) + ['dump %s_pre' % lab] + FIELD_BACK + ['dump %s_after' % lab]
        out += ['# the game over flag of the lost battle cleared (battle switch byte 8, field value 0)', 'poke 1DD1 00']
    if a['recs']:
        out += ['# the character records back to their field values']
        out += ['poke %X %s' % (REC[k], FIELD[k]) for k in sorted(a['recs'])]
out += ['quit']
for l in out:
    assert len(l) < 200, l
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
