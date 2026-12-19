# generator for r24: python r24_gen.py <out.txt> [battle ids, comma separated]
# Monster special attacks: bosses whose AI scripts use the attacks with the special effects no route reached
# (DoTargetEffect, DoAttackerEffect). Pattern of r20 (r20_gen.py): party ATB held at 0, A once a second.
import sys
from route_env import HERE, ROUTES, formation
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r24_header.txt').read().rstrip('\n').split('\n')
# b: battle id, g: event battle group, hp: monster HP, start: pokes at battle start,
# phases: list of (presses, pokes before the phase, party mode) with mode 'hold' (ATB 0) or 'fight' (ATB full)
ALL = [
    dict(b=450, g=0x50, hp=0x2710, start=[], phases=[(75, [], 'hold')], note='Atma Weapon: HP below 12800, Mind Blast and Flare Star'),
    dict(b=454, g=0x54, hp=0x1388, start=['poke 3EF8 04'], phases=[(45, [], 'hold')], note='Tentacles: Slow on Terra, Seize and Discard'),
    dict(b=468, g=0x62, hp=0x4E20, start=['poke 3EB3 09'], phases=[(25, [], 'hold'), (60, ['poke 3DB4 00'], 'hold')], note='Doom: battle var 3 above 8 (R.Polarity), the first Fight sets monster switch 0 (Targetting), then switch 0 cleared (N.Cross)'),
    dict(b=469, g=0x63, hp=0x9C40, start=['poke 3EB3 09'], phases=[(90, [], 'hold')], note='Goddess: HP 40000, battle var 3 above 8 (Overcast), Love Token as the counter to the first Fight, her Charm sequence'),
    dict(b=455, g=0x55, hp=0x4E20, start=['poke 3EF8 80', 'poke 3EFA 80', 'poke 3EFC 80', 'poke 3EB1 09'], phases=[(25, [], 'hold'), (25, ['poke 3EB1 09'], 'hold'), (25, ['poke 3EB1 09'], 'hold')], note='Dullahan: Reflect on the party (Reflect???), battle var 1 above 8 three times (N.Cross)'),
    dict(b=441, g=0x48, hp=0x1388, start=[], phases=[(45, [], 'hold')], note='Number 024: Wall Change'),
]
sel = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [a['b'] for a in ALL]
B = [a for a in ALL if a['b'] in sel]
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
first = True
for a in B:
    b, g = a['b'], a['g']
    slots = [i for i, m in enumerate(formation(b)[1]) if m != 0x1ff]
    out += ['# Battle %d: event battle group $%02X. %s' % (b, g, a['note']), 'wait 30']
    if not first:
        out += ['forcepoke 3218 FFFFFFFFFFFFFFFF']
    out += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
            'poke 1FF7 4D%02X3F96FE' % g, 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300',
            'until 8233 == 3F 300', 'forcepoke 201F 00', 'poke 021B 00030A00', 'until 7BCB == 00 3000',
            'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000']
    hp = '%02X%02X' % (a['hp'] & 0xff, a['hp'] >> 8)
    out += ['poke %X %s' % (0x3BFC + 2 * s, hp) for s in slots] + ['poke %X %s' % (0x3C24 + 2 * s, hp) for s in slots]
    out += ['poke 3C1C 0F270F270F27'] + a['start'] + ['dump b%d_start' % b]
    mode = 'hold'
    for k, (n, pk, m) in enumerate(a['phases']):
        out += pk
        if m != mode:
            out += ['forcepoke 3218 FFFFFFFFFFFFFFFF' if m == 'fight' else 'forcepoke 3218 0000000000000000']
            mode = m
        for i in range(n):
            out += ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000', 'press a 2', 'wait 58']
        out += ['dump b%d_p%d' % (b, k)]
    out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + s)) for s in slots]
    for i in range(6):
        out += ['poke 3BF4 0F270F270F27', 'press a 2', 'wait 58']
    out += ['press a 2', 'wait 58'] * 10 + ['dump b%d_pre' % b, 'until 628D == 01 6000', 'dump b%d_victory' % b]
    out += ['press a 2', 'wait 40'] * 12
    out += ['until16 1501 == 0182 1200', 'until 0082 == 13 3000', 'until16 00E5 == 0000 600', 'until 00E7 == CA 100',
            'wait 60', 'until 106A == 21 900', 'dump b%d_after' % b]
    first = False
out += ['quit']
open(sys.argv[1], 'w').write('\n'.join(out) + '\n')
