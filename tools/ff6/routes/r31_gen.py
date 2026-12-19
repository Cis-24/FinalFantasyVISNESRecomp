# generator for r31: python r31_gen.py <out.txt> [battle labels, comma separated]
# Block animations (knife, sword, cape), the boomerang hit, the long Atma Weapon, a monster's Steal and a monster's
# Jump. Pattern of r27 and r30 (party ATB held at 0, A presses for the open menus, formation forced through $11E0
# where a battle is not the guards' one).
# Env: R31_DBG=1 adds dumps every 5 seconds and in the kill phase; R31_WAIT=<n> overrides the free running seconds.
import sys, os
from route_env import HERE, ROUTES, formation
DBG = os.environ.get('R31_DBG') == '1'
WAIT = os.environ.get('R31_WAIT')
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r31_header.txt').read().rstrip('\n').split('\n')
# equipment (SRAM, before the battle event): right hand, left hand, relic 1, relic 2 per character; $FF = empty
EQ_ADDR = {'terra': (0x161F, 0x1623), 'wedge': (0x1825, 0x1829), 'vicks': (0x184A, 0x184E)}
# lbl: label, form: formation (None: the guards of the event), slots: monster slots, hp: monster HP, kill: slot
# indexes killed by poke at the start, eq: hands and relics per character, pre: pokes at the start, refresh: pokes
# once a second, steps: ('press', n) A once a second, ('wait', n) seconds without input, end: 'kill' (dead poke and
# victory) or 'leave' (the monster ends the battle itself)
ALL = [
    dict(lbl='block', form=None, slots=[2, 3], hp=0x4E20, kill=[],
         eq={'terra': ('02FF', 'FFFF'), 'wedge': ('0CFF', 'FFFF'), 'vicks': ('FFFF', 'C0FF')},
         pre=[], refresh=['poke 3B55 00', 'poke 3B57 00', 'poke 3B59 00'], steps=[('wait', 30)], end='kill',
         note='the guards attack; Terra (Main Gauche), Wedge (Rune Edge) and Vicks (Zephyr Cape) evade every hit (MagicEvade $3B55 + 2 * slot = 0, which the hit check uses for physical attacks as well) and block with knife, sword and cape'),
    dict(lbl='weapons', form=None, slots=[2, 3], hp=0x4E20, kill=[],
         eq={'terra': ('47FF', 'FFFF'), 'wedge': ('1CFF', 'FFFF'), 'vicks': ('45FF', 'FFFF')},
         pre=['poke 3B1A 63'], refresh=[], steps=[('press', 6), ('wait', 8)], end='kill',
         note='Terra (Boomerang), Wedge (Atma Weapon, level 99 in battle, full HP: damage above 1000 gives the long blade) and Vicks (Full Moon) fight once each'),
    dict(lbl='ursus', form=265, slots=None, hp=0x4E20, kill=[], eq=None, pre=[], refresh=[], steps=[], end='leave',
         note='Ursus alone: Steal (two in three) in its first turn, Escape in its second'),
    dict(lbl='frog', form=324, slots=None, hp=0x4E20, kill=[1, 2, 3], eq=None, pre=[], refresh=[],
         steps=[('wait', 25)], end='kill',
         note='Reach Frog, three of the four killed by poke: Jump in its second turn'),
]
sel = sys.argv[2].split(',') if len(sys.argv) > 2 else [a['lbl'] for a in ALL]
B = [a for a in ALL if a['lbl'] in sel]
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
REFRESH = ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000']
first = True
for a in B:
    lb = a['lbl']
    slots = a['slots'] if a['slots'] is not None else [i for i, m in enumerate(formation(a['form'])[1]) if m != 0x1ff]
    out += ['# Battle %s: %s' % (lb, a['note']), 'wait %d' % a.get('pre_wait', 30)]
    if not first:
        out += ['forcepoke 3218 FFFFFFFFFFFFFFFF']
    for c, (hands, relics) in (a['eq'] or {}).items():
        h, r = EQ_ADDR[c]
        out += ['poke %X %s' % (h, hands), 'poke %X %s' % (r, relics)]
    out += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
            'forcepoke 201F 00',
            'poke 1FF7 4D013F96FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300']
    if a['form'] is not None:
        out += ['pokefor 11E0 %02X%02X 90' % (a['form'] & 0xff, a['form'] >> 8)]
    out += ['poke 021B 00030A00', 'until 7BCB == 00 3000', 'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000']
    hp = '%02X%02X' % (a['hp'] & 0xff, a['hp'] >> 8)
    out += ['poke %X %s' % (0x3BFC + 2 * s, hp) for s in slots] + ['poke %X %s' % (0x3C24 + 2 * s, hp) for s in slots]
    out += ['poke 3C1C 0F270F270F27']
    out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + slots[k])) for k in a['kill']]
    out += a['pre'] + a['refresh']
    out += ['dump b_%s_start' % lb]
    for k, (kind, n) in enumerate(a['steps']):
        if WAIT and kind == 'wait': n = int(WAIT)
        for i in range(n):
            out += REFRESH + a['refresh'] + (['press a 2', 'wait 58'] if kind == 'press' else ['wait 60'])
            if DBG and i % 5 == 4: out += ['dump b_%s_s%d_%02d' % (lb, k, i)]
        out += ['dump b_%s_p%d' % (lb, k)]
    if a['end'] == 'kill':
        live = [s for i, s in enumerate(slots) if i not in a['kill']]
        out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + s)) for s in live]
        for i in range(6):
            out += ['poke 3BF4 0F270F270F27', 'press a 2', 'wait 58'] + (['dump b_%s_k%d' % (lb, i)] if DBG else [])
        for i in range(10):
            out += ['press a 2', 'wait 58'] + (['dump b_%s_m%d' % (lb, i)] if DBG and i % 2 else [])
        out += ['dump b_%s_pre' % lb, 'until 628D == 01 6000', 'dump b_%s_victory' % lb]
        out += ['press a 2', 'wait 40'] * 12
        out += ['until16 1501 == 0182 1200']
    out += ['until 0082 == 13 6000', 'until16 00E5 == 0000 600', 'until 00E7 == CA 100',
            'wait 60', 'until 106A == 21 900', 'dump b_%s_after' % lb]
    first = False
out += ['quit']
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
