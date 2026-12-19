# generator for r30: python r30_gen.py <out.txt> [formation ids, comma separated]
# Monster attacks with their own animation init (ExecAnimType) or animation sub-commands (magic_code00): TekBarrier,
# Soul Out, WaveCannon, the monster side of Shock Wave, Delta Hit, Goner and Hyperdrive. Pattern of r27 (formation
# forced through $11E0, party ATB held at 0, A presses for the open menus).
# Env: R30_DBG=1 adds dumps every 5 seconds; R30_WAIT=<n> overrides the free running seconds of every battle.
import sys, os
from route_env import HERE, ROUTES, formation
DBG = os.environ.get('R30_DBG') == '1'
WAIT = os.environ.get('R30_WAIT')
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r30_header.txt').read().rstrip('\n').split('\n')
# b: formation, hp: monster HP, kill: formation slots killed by poke at the start, act: battle actor numbers set by
# poke at the start ($3ED8 + slot, restored before the end), pre: further pokes at the start, steps: ('press', n) A
# once a second, ('wait', n) seconds without input
ALL = [
    dict(b=64, hp=0x4E20, kill=[], act={0x3EDA: 0x06}, pre=[], steps=[('wait', 20)],
         note='HeavyArmor: TekBarrier on its next turn once Celes (actor 6) is in the party (Wedge\'s slot)'),
    dict(b=247, hp=0x4E20, kill=[], act={}, pre=[], steps=[('wait', 40)], rng='19',
         note='Powerdemon: Soul Out in its second turn, the RNG index held at $19'),
    dict(b=137, hp=0x4E20, kill=[], act={}, pre=[], steps=[('wait', 40)], rng='A7', pre_wait=40,
         note='IO: WaveCannon in its fourth turn, the RNG index held at $A7; a wait of 40 frames before the battle event (battle start phase)'),
    dict(b=427, hp=0x4E20, kill=[1], act={}, pre=[], steps=[('wait', 20)],
         note='Hemophyte, the Retainer killed by poke: Shock Wave once it is alone'),
    dict(b=460, hp=0x4E20, kill=[], act={0x3EDC: 0x07}, pre=['poke 3A44 4000'], steps=[('wait', 30)],
         note='Curley, Larry and Moe: Delta Hit once Strago (actor 7, Vicks\' slot) is present and the battle timer is past 30'),
    dict(b=514, hp=0x4E20, kill=[], act={}, pre=[], steps=[('press', 6), ('wait', 30)], end='fade', prng='19',
         note='Final Kefka at 20000 HP: Goner on his turn, Hyperdrive as the counter to a Fight, the RNG index held at $19 while the party fights'),
]
sel = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [a['b'] for a in ALL]
B = [a for a in ALL if a['b'] in sel]
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
REFRESH = ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000']
ACTOR = {0x3ED8: 0x00, 0x3EDA: 0x20, 0x3EDC: 0x21}
first = True
for a in B:
    b = a['b']
    slots = [i for i, m in enumerate(formation(b)[1]) if m != 0x1ff]
    out += ['# Battle: formation %d. %s' % (b, a['note']), 'wait %d' % a.get('pre_wait', 30)]
    if not first:
        out += ['forcepoke 3218 FFFFFFFFFFFFFFFF']
    out += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
            'forcepoke 201F 00',
            'poke 1FF7 4D013F96FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300',
            'pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8),
            'poke 021B 00030A00', 'until 7BCB == 00 3000',
            'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000']
    hp = '%02X%02X' % (a['hp'] & 0xff, a['hp'] >> 8)
    out += ['poke %X %s' % (0x3BFC + 2 * s, hp) for s in slots] + ['poke %X %s' % (0x3C24 + 2 * s, hp) for s in slots]
    out += ['poke 3C1C 0F270F270F27']
    out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + slots[k])) for k in a['kill']]
    out += ['poke %X %02X' % (k, v) for k, v in a['act'].items()] + a['pre']
    out += ['dump b%d_start' % b]
    for k, (kind, n) in enumerate(a['steps']):
        if WAIT and kind == 'wait': n = int(WAIT)
        for i in range(n):
            if kind == 'press' and a.get('prng'): out += REFRESH + ['press a 2', 'pokefor 00BE %s 58' % a['prng']]
            elif kind == 'press': out += REFRESH + ['press a 2', 'wait 58']
            elif a.get('rng'): out += REFRESH + ['pokefor 00BE %s 60' % a['rng']]
            else: out += REFRESH + ['wait 60']
            if DBG and i % 5 == 4: out += ['dump b%d_s%d_%02d' % (b, k, i)]
        out += ['dump b%d_p%d' % (b, k)]
    out += ['poke %X %02X' % (k, ACTOR[k]) for k in a['act']]
    out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + s)) for s in slots]
    if a.get('end') == 'fade':
        # the battle fades out on its own after the dead status poke, without a victory sequence
        out += ['dump b%d_pre' % b]
    else:
        for i in range(6):
            out += ['poke 3BF4 0F270F270F27', 'press a 2', 'wait 58'] + (['dump b%d_k%d' % (b, i)] if DBG else [])
        for i in range(10):
            out += ['press a 2', 'wait 58'] + (['dump b%d_m%d' % (b, i)] if DBG and i % 2 else [])
        out += ['dump b%d_pre' % b, 'until 628D == 01 6000', 'dump b%d_victory' % b]
        out += ['press a 2', 'wait 40'] * 12
        out += ['until16 1501 == 0182 1200']
    out += ['until 0082 == 13 6000', 'until16 00E5 == 0000 600', 'until 00E7 == CA 100',
            'wait 60', 'until 106A == 21 900', 'dump b%d_after' % b]
    first = False
out += ['quit']
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
