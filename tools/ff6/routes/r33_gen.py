# generator for r33: python r33_gen.py <out.txt> [formation ids, comma separated]
# Boss death and Chadarnook animations, the formation change (AI command $F2, graphics command CHANGE_BATTLE) and a
# monster's Roulette. Pattern of r30 (formation forced through $11E0, party ATB held at 0 once the first menu is open).
# Env: R33_DBG=1 adds dumps every 5 seconds.
import sys, os
from route_env import HERE, ROUTES, formation
DBG = os.environ.get('R33_DBG') == '1'
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r33_header.txt').read().rstrip('\n').split('\n')
# b: formation, hp: monster HP per formation slot, pre: pokes at the start, steps: ('press', n) A once a second,
# ('wait', n) seconds without input, ('poke', [lines]) raw lines (pokes or untils); end_slots: formation slots that get the dead status
# at the end (default: the slots of b)
ALL = [
    dict(b=471, tiers=True,
         note='the final battle: the three statue tiers (471, 512, 513) at 1 HP fall to the party\'s Fights (ATB not held), CheckFinalBattle loads the next tier with the background scroll, then Final Kefka (514) gets the dead status as in r30'),
    dict(b=451, hp={0: 0x4E20}, pre=['poke 3DB4 01', 'poke 3EB0 07'], steps=[('wait', 20)],
         note='Nerapa: monster switch 0 set (no Condemned) and battle variable 0 at 7, so its first turn is Roulette'),
    dict(b=452, hp={0: 0x0001}, pre=[], steps=[('press', 40)], end_slots=[1],
         note='SrBehemoth at 1 HP: the first Fight kills it, its counter runs chars_run_left and change_battle 424 (the undead SrBehemoth)'),
    dict(b=456, hp={0: 0x4E20, 1: 0x4E20}, pre=['poke 3DB4 01', 'poke 3EB3 01'],
         steps=[('wait', 20), ('poke', ['until 201E == 02 2400', 'poke 3BFE 0100', 'wait 10']), ('press', 8)], end='self', pre_wait=43,
         note='Chadarnook: the girl\'s monster switch 0 set (no dialog) and battle variable 3 at 1, so her third turn switches to the demon; once only the demon is shown ($201E) he is set to 1 HP and the first Fight kills him (boss death)'),
]
sel = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [a['b'] for a in ALL]
B = [a for a in ALL if a['b'] in sel]
out = HDR + prefix + ['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.',
    'poke 1609 E703E703E703E703', 'poke 1614 000000020101', 'poke 161E 00', 'poke 180F E703E703E703E703',
    'poke 181A 000000010101', 'poke 1834 E703E703E703E703', 'poke 183F 000000010101', 'poke 1A97 FF']
REFRESH = ['poke 3BF4 0F270F270F27', 'poke 3EE4 0000000000000000']
TIER_PRESS = int(os.environ.get('R33_TIER', '70'))
KEFKA_PRESS = int(os.environ.get('R33_KEFKA', '30'))
# R33_PRE=452:50,456:40 overrides the wait before a battle event (the battle start phase, docs/STATUS.md)
PRE = {int(k): int(v) for k, v in (x.split(':') for x in os.environ.get('R33_PRE', '').split(',') if x)}
def tiers(a, first):
    # the final battle: the formation of the first statue tier, its background, the party's ATB free; each tier at
    # 1 HP falls to the Fights of the open menus (A once a second); Final Kefka is held and gets the dead status
    o = ['# Battle: formation 471. ' + a['note'], 'wait 40']
    if not first:
        o += ['forcepoke 3218 FFFFFFFFFFFFFFFF']
    # the final battle takes its party from the order list $0205 (battle/init_2.asm InitParty, 12 character records,
    # $FF = none), which the party select of the last dungeon fills: Terra, Wedge and Vicks (records 0, 14, 15)
    o += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
          'forcepoke 201F 00', 'poke 0205 000E0FFFFFFFFFFFFFFFFFFF',
          'poke 1FF7 4D013396FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300',
          'pokefor 11E0 D701 90', 'poke 021B 00030A00', 'until 7BCB == 00 3000', 'until 7BC2 == 05 3000']
    for t, f in enumerate([471, 512, 513]):
        sl = [i for i, m in enumerate(formation(f)[1]) if m != 0x1ff]
        mask = sum(1 << i for i in sl)
        if t:
            o += ['until16 11E0 == %04X 3000' % f, 'until 3A75 == %02X 3000' % mask, 'wait 2']
        for s in sl:
            o += ['poke %X 0100' % (0x3BFC + 2 * s), 'poke %X 0100' % (0x3C24 + 2 * s)]
        o += ['poke 3C1C 0F270F270F27', 'dump b%d_start' % f]
        for i in range(TIER_PRESS):
            o += REFRESH + ['press a 2', 'wait 58'] + (['dump b%d_s%02d' % (f, i)] if DBG and i % 4 == 3 else [])
        o += ['dump b%d_p' % f]
    # Final Kefka: the party is held and refreshed through the scroll, his entry and his intro (A for the dialog);
    # an until without refresh here let Kefka kill the party before his battle started
    o += ['until16 11E0 == 0202 3000', 'forcepoke 3218 0000000000000000', 'dump b514_start']
    for i in range(KEFKA_PRESS):
        o += REFRESH + ['press a 2', 'wait 58'] + (['dump b514_s%02d' % i] if DBG and i % 5 == 4 else [])
    o += ['poke 3EEC 8000', 'dump b514_pre',
          'until 0082 == 13 6000', 'until16 00E5 == 0000 600', 'until 00E7 == CA 100',
          'wait 60', 'until 106A == 21 900', 'dump b514_after',
          '# the order list back to its field value (0), the battle set the used entries to $FF',
          'poke 0205 000000000000000000000000']
    return o

first = True
for a in B:
    b = a['b']
    if a.get('tiers'):
        out += tiers(a, first)
        first = False
        continue
    slots = [i for i, m in enumerate(formation(b)[1]) if m != 0x1ff]
    out += ['# Battle: formation %d. %s' % (b, a['note']), 'wait %d' % PRE.get(b, a.get('pre_wait', 40))]
    if not first:
        out += ['forcepoke 3218 FFFFFFFFFFFFFFFF']
    out += ['poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
            'forcepoke 201F 00',
            'poke 1FF7 4D013F96FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300',
            'pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8),
            'poke 021B 00030A00', 'until 7BCB == 00 3000',
            'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000']
    for s, v in sorted(a['hp'].items()):
        out += ['poke %X %02X%02X' % (0x3BFC + 2 * s, v & 0xff, v >> 8), 'poke %X %02X%02X' % (0x3C24 + 2 * s, v & 0xff, v >> 8)]
    out += ['poke 3C1C 0F270F270F27'] + a['pre'] + ['dump b%d_start' % b]
    for k, st in enumerate(a['steps']):
        kind = st[0]
        if kind == 'poke':
            out += st[1]
            continue
        n = st[1]
        for i in range(n):
            if kind == 'press': out += REFRESH + ['press a 2', 'wait 58']
            else: out += REFRESH + ['wait 60']
            if DBG and i % 5 == 4: out += ['dump b%d_s%d_%02d' % (b, k, i)]
        out += ['dump b%d_p%d' % (b, k)]
    if a.get('end') != 'self':
        # the dead status on the monsters ends the battle after the next action
        es = a.get('end_slots', slots)
        out += ['poke %X 8000' % (0x3EE4 + 2 * (4 + s)) for s in es]
        for i in range(6):
            out += ['poke 3BF4 0F270F270F27', 'press a 2', 'wait 58'] + (['dump b%d_k%d' % (b, i)] if DBG else [])
    # end 'self': the monsters end the battle (boss death), so no WRAM poke may follow the press phase: after the
    # battle the refresh addresses belong to the field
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
