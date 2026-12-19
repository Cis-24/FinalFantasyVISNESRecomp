# generator for r27: python r27_gen.py <out.txt> [formation ids, comma separated]
# Monster attacks with special effects (Escape, Launcher, Fallen One, Evil Toot, Engulf, Bababreath). Pattern of
# r24 (party ATB held at 0, A presses for the one Fight of the open menu); the formation is forced through $11E0.
import sys, os
from route_env import HERE, ROUTES, formation
DBG = os.environ.get('R27_DBG') == '1'
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r27_header.txt').read().rstrip('\n').split('\n')
# b: formation, hp: monster HP, start: pokes at battle start (k = list of formation slots killed by poke),
# steps: ('press', n) A once a second, ('wait', n) seconds without input; end: 'kill' (dead poke, victory) or
# 'leave' (the monsters end the battle themselves)
ALL = [
    dict(b=46, hp=0x2710, kill=[0], steps=[], end='leave', presses=True, note='Doberman x2: one killed by poke, the other runs (Escape) when alone'),
    dict(b=300, hp=0x4E20, kill=[], steps=[('press', 6), ('wait', 15)], end='kill', pre_wait=33, note='Doom Drgn: Fallen One (one in three) as the counter to each of the three Fights'),
    dict(b=402, hp=0x4E20, kill=[], steps=[('wait', 45)], end='kill', note='Proto Armor alone: Launcher, Schiller or Tek Laser'),
    dict(b=315, hp=0x4E20, kill=[], steps=[('wait', 40)], end='kill', note='Critic and three Pan Doras: Evil Toot'),
    dict(b=501, hp=0x4E20, kill=[], steps=[('wait', int(os.environ.get('R27_ZONE', '12')))], end='kill', note='Zone Eater: Engulf'),
    dict(b=422, hp=0x2710, kill=[], steps=[('press', 3)], end='leave', note='Phunbaba 3 at 10000 HP: Bababreath twice as the counter to the first Fight, then the battle ends'),
]
sel = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [a['b'] for a in ALL]
B = [a for a in ALL if a['b'] in sel]
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
REFRESH = ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000']
# R27_PRE=300:35 overrides the wait before a battle event (default: pre_wait of the battle, else 30)
PRE = {int(k): int(v) for k, v in (x.split(':') for x in os.environ.get('R27_PRE', '').split(',') if x)}
first = True
for a in B:
    b = a['b']
    slots = [i for i, m in enumerate(formation(b)[1]) if m != 0x1ff]
    out += ['# Battle: formation %d. %s' % (b, a['note']), 'wait %d' % PRE.get(b, a.get('pre_wait', 30))]
    if not first:
        out += ['forcepoke 3218 FFFFFFFFFFFFFFFF']
    out += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
            # battle type normal: the forcepoke stays in force from here on, as in r14 to r26 after their first
            # battle; it comes before the event because `until 8233 == 3F` only fits the guards' formation
            'forcepoke 201F 00',
            'poke 1FF7 4D013F96FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300',
            'pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8),
            'poke 021B 00030A00', 'until 7BCB == 00 3000',
            'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000']
    hp = '%02X%02X' % (a['hp'] & 0xff, a['hp'] >> 8)
    out += ['poke %X %s' % (0x3BFC + 2 * s, hp) for s in slots] + ['poke %X %s' % (0x3C24 + 2 * s, hp) for s in slots]
    out += ['poke 3C1C 0F270F270F27']
    out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + slots[k])) for k in a['kill']]
    out += ['dump b%d_start' % b]
    for k, (kind, n) in enumerate(a['steps']):
        for i in range(n):
            out += REFRESH + (['press a 2', 'wait 58'] if kind == 'press' else ['wait 60'])
            if DBG and i % 5 == 4: out += ['dump b%d_s%d_%02d' % (b, k, i)]
        out += ['dump b%d_p%d' % (b, k)]
    if a['end'] == 'kill':
        out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + s)) for s in slots]
        for i in range(6):
            out += ['poke 3BF4 0F270F270F27', 'press a 2', 'wait 58']
        out += ['press a 2', 'wait 58'] * 10 + ['dump b%d_pre' % b, 'until 628D == 01 6000', 'dump b%d_victory' % b]
        out += ['press a 2', 'wait 40'] * 12
        out += ['until16 1501 == 0182 1200']
    elif a.get('presses'):
        # the battle ends as a victory: the killed monster's rare drop (one in eight, battle/win.asm) shows a message
        # that waits for A, so A is pressed as after the victories above
        out += ['until 628D == 01 6000'] + ['press a 2', 'wait 40'] * 12 + ['until16 1501 == 0182 1200']
    out += ['until 0082 == 13 6000', 'until16 00E5 == 0000 600', 'until 00E7 == CA 100',
            'wait 60', 'until 106A == 21 900', 'dump b%d_after' % b]
    first = False
out += ['quit']
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
