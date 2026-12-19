# generator for r34: python r34_gen.py <out.txt> [formation ids, comma separated]
# The battle event animations (ExecEventAnimCmd, ExecAnimType $79 and $7A). Four battles entered through the battle
# event at $7E:1FF7 with the formation forced through $11E0 as in r27, r30 and r33. Three of them end by themselves:
# the monster's AI runs the battle event (AI command $F7) and ends the battle (AI command $FB $02).
# Env: R34_DBG=1 adds a dump every second press; R34_P=<formation>:<presses>,... overrides the press counts.
import sys, os, textwrap
from route_env import HERE, ROUTES, formation
DBG = os.environ.get('R34_DBG') == '1'
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r34_header.txt').read().rstrip('\n').split('\n')
P = {int(k): int(v) for k, v in (x.split(':') for x in os.environ.get('R34_P', '').split(',') if x)}
# frames between the battle start ($7BCB cleared) and the first press of an event battle; before the first battle of
# the route $7BCB is already 0 in the field, so the wait also keeps the presses out of the field to battle transition
LEAD = int(os.environ.get('R34_LEAD', '120'))
# R34_PRE=<formation>:<frames>,... overrides the wait before a battle (the battle start phase, docs/STATUS.md)
PRE = {int(k): int(v) for k, v in (x.split(':') for x in os.environ.get('R34_PRE', '').split(',') if x)}
# character records: actor and graphics (offset 0 and 1); field values Terra 00 00, Wedge 20 0E, Vicks 21 0E
REC = {'terra': 0x1600, 'wedge': 0x1806, 'vicks': 0x182B}
FIELD = {'terra': '0000', 'wedge': '200E', 'vicks': '210E'}
ALL = [
    dict(b=447, kind='event', recs={}, presses=44, pre_wait=50,
         note='Tritoch (monster 276) runs battle event 4 (the intro scene): the monster animation of the sparkle (event animation command $0D) and Terra\'s Tritoch animation; Terra, Wedge and Vicks are the party as in the intro'),
    dict(b=385, kind='event', recs={'wedge': '2A15', 'vicks': '0101'}, presses=42, pre_wait=30,
         note='the event monster 379 runs battle event 20 (Kefka at the sealed gate): Wedge\'s record carries Kefka (actor $2A, graphics $15), Vicks\' record Locke; event animation commands $00, $08, $0C and $0E, the esper animations through animation init $79'),
    dict(b=497, kind='event', recs={'terra': '2B15'}, presses=44,
         note='the esper (monster 378) casts Fire, Fira and Firaga, then runs battle event 26: Kefka (actor $2B in Terra\'s record, slot 0) turns it into magicite (animation init $7A)'),
    dict(b=387, kind='fight', recs={'terra': '0101', 'wedge': '0707', 'vicks': '0808'}, hp={0: 9000}, presses=66,
         note='Ultros (monster 302) at 9000 HP: a Fight hits it and its counter runs battle event 22 (own HP below 10240, battle switch 0 bit 4 clear), where Relm (actor 8 in Vicks\' record) is shown (event animation command $10); Strago (Wedge\'s record) and Locke (Terra\'s record) are the other characters of the event'),
]
sel = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [a['b'] for a in ALL]
B = [next(a for a in ALL if a['b'] == x) for x in sel]  # in the order given
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
REFRESH = ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000']
ENTER = ['forcepoke 201F 00',
         'poke 1FF7 4D013F96FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300']
FIELD_BACK = ['until 0082 == 13 6000', 'until16 00E5 == 0000 600', 'until 00E7 == CA 100', 'wait 60', 'until 106A == 21 900']
for a in B:
    b = a['b']
    n = P.get(b, a['presses'])
    # host_main.c reads script lines into 256 bytes, so the note is wrapped (a longer line's rest parses as a command)
    out += ['# ' + l for l in textwrap.wrap('Battle: formation %d. %s' % (b, a['note']), 116)]
    out += ['wait %d' % PRE.get(b, a.get('pre_wait', 40))]
    for k, v in sorted(a['recs'].items()):
        out += ['poke %X %s' % (REC[k], v)]
    if a['kind'] == 'event':
        # the party is held at ATB 0 from the start (no menu); HP 9999 in the records, the battle ends by itself, so
        # no WRAM poke follows the battle start
        out += ['forcepoke 3218 0000000000000000',
                'poke 1609 0F270F27E703E703', 'poke 180F 0F270F27E703E703', 'poke 1834 0F270F27E703E703']
        out += ENTER + ['pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8), 'poke 021B 00030A00',
                        'until 7BCB == 00 3000', 'wait %d' % LEAD, 'dump b%d_start' % b]
        for i in range(n):
            out += ['press a 2', 'wait 58'] + (['dump b%d_s%02d' % (b, i)] if DBG and i % 2 == 1 else [])
        out += ['dump b%d_pre' % b] + FIELD_BACK + ['dump b%d_after' % b]
    else:
        # the first menu opens (ATB released), then the party is held at 0; the open menu's Fight hits Ultros
        slots = [i for i, m in enumerate(formation(b)[1]) if m != 0x1ff]
        out += ['forcepoke 3218 FFFFFFFFFFFFFFFF',
                'poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703']
        out += ENTER + ['pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8), 'poke 021B 00030A00',
                        'until 7BCB == 00 3000', 'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000']
        for s, v in sorted(a['hp'].items()):
            out += ['poke %X %02X%02X' % (0x3BFC + 2 * s, v & 0xff, v >> 8), 'poke %X %02X%02X' % (0x3C24 + 2 * s, v & 0xff, v >> 8)]
        out += ['poke 3C1C 0F270F270F27', 'dump b%d_start' % b]
        for i in range(n):
            out += REFRESH + ['press a 2', 'wait 58'] + (['dump b%d_s%02d' % (b, i)] if DBG and i % 2 == 1 else [])
        out += ['dump b%d_p' % b]
        out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + s)) for s in slots]
        for i in range(6):
            out += ['poke 3BF4 0F270F270F27', 'press a 2', 'wait 58'] + (['dump b%d_k%d' % (b, i)] if DBG else [])
        for i in range(10):
            out += ['press a 2', 'wait 58']
        out += ['dump b%d_pre' % b, 'until 628D == 01 6000', 'dump b%d_victory' % b]
        out += ['press a 2', 'wait 40'] * 12
        out += ['until16 1501 == 0182 1200'] + FIELD_BACK + ['dump b%d_after' % b]
    if a['recs']:
        out += ['# the character records back to their field values']
        out += ['poke %X %s' % (REC[k], FIELD[k]) for k in sorted(a['recs'])]
out += ['quit']
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
