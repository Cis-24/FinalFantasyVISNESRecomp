# generator for r37: python r37_gen.py <out.txt> [battle labels, comma separated, in this order]
# Monster AI that is left (AIRand3, CheckAITarget, GetBattleVar): battles chosen by scanning the AI scripts for the
# conditions, targets and misc. effects no route used. Battles entered through the battle event at $7E:1FF7 with the
# formation forced through $11E0 as in r27, r30, r33 and r34. Pattern of r34's fight battle: the party's ATB is full
# until the first menu opens, then held at 0; the open menu's Fight hits a monster, the monsters act alone, A is
# pressed once a second; party HP and status are refreshed with each press; the end through a dead status poke.
# Env: R37_DBG=1 adds a dump every second press; R37_P=<label>:<presses>,... overrides the press counts;
# R37_PRE=<label>:<frames>,... the wait before a battle.
import sys, os, textwrap
from route_env import HERE, ROUTES, formation
DBG = os.environ.get('R37_DBG') == '1'
base = open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix = base[9:37]
HDR = open(HERE + 'r37_header.txt').read().rstrip('\n').split('\n')
P = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R37_P', '').split(',') if x))
PRE = dict((k, int(v)) for k, v in (x.split(':') for x in os.environ.get('R37_PRE', '').split(',') if x))
def hp(slot, v, cur_only=False):
    o = ['poke %X %02X%02X' % (0x3BFC + 2 * slot, v & 0xff, v >> 8)]
    return o if cur_only else o + ['poke %X %02X%02X' % (0x3C24 + 2 * slot, v & 0xff, v >> 8)]
def dead(slot):
    return ['poke %X 8000' % (0x3EE4 + 2 * (4 + slot))]
ALL = [
    dict(lab='dadaluma', b=438, menu=[], presses=24,
         note='Dadaluma (monster 263) alone: the first condition of its script is "status clear" on itself (Silence), '
              'AI condition $09 (IF_STATUS_CLR), checked on each of its turns'),
    dict(lab='ultros', b=475, menu=hp(0, 20000), presses=30,
         note='Ultros (monster 302) at 20000 HP (above 15360 and 10240, so neither its Haste block nor the counter '
              'with battle event 22 runs): its first turn shows dialog $4F and sets battle switch 0 bit 6, the next '
              'turns check battle var 1 below 8, AI condition $0C (IF_BATTLE_VAR_LESS)'),
    dict(lab='specter', b=476, menu=hp(0, 9999), presses=10,
         note='Specter (monster 342) at 9999 HP: Terra\'s Fight hits it, its counter ("if hit") targets the previous '
              'attacker, AI target $45 (PREV_ATTACKER)'),
    dict(lab='phunbaba', b=420, menu=[], presses=14, fanfare=False,
         note='Phunbaba (monster 362, the first Mobliz battle): its first turn makes itself invincible, misc. AI '
              'effect $01 (INVINCIBLE_ON); the dead status poke ends the battle with its boss death, without the '
              'victory fanfare'),
    dict(lab='vargas', b=435, menu=hp(0, 20000) + dead(1) + hp(2, 1, True), presses=14, fanfare=False,
         note='Vargas (monster 259) at 20000 HP with two Ipooh (333): the Ipooh in slot 2 gets the dead status, the '
              'one in slot 3 1 HP; Terra\'s Fight kills it, and its counter finds both Ipooh dead and makes Vargas '
              'targettable, misc. AI effect $06 (TARGET_ON); the battle ends without the victory fanfare'),
    dict(lab='piranha', b=79, menu=dead(2) + hp(4, 1, True), presses=14,
         note='Two Piranhas (340) of the Lete River battle: the one in slot 3 gets the dead status, the one in slot 5 '
              '1 HP; Terra\'s Fight kills it, and its counter (no monster left, in slot 5) hides it and brings back '
              'the Piranhas of slots 2 to 4, misc. AI effect $0D (HIDE_PIRANHA)'),
    dict(lab='wrexsoul', b=462, start=['pokefor 3EB0 03 20'], menu=[], presses=20,
         note='Wrexsoul (monster 290) with two Soul Savers (359): battle switch 0 bits 0 and 1 are set from the '
              'battle start ($7BCB cleared) on, so his intro (a dialog) and Zinger are skipped and his turns run the Thundaga block with the '
              'target "all monsters with Reflect", AI target $41 (ALL_REFLECT_MONSTERS); the Soul Savers cast '
              'Reflect on themselves while he is alive (AI condition $09 again)'),
    dict(lab='face', b=471, kind='final', presses=40, each=['poke 3228 FFFF'],
         note='The first statue tier of the final battle (Long Arm 343, Short Arm 344, Face 345 at 30000 HP, above '
              'the 10240 of its Dread block), party from the order list $0205 as in r33; Face\'s ATB gauge ($3228, '
              'slot 5) is set nearly full with each press, so his turns come once a second; his fifth turn targets '
              'a random other monster, AI target $39 (RAND_OTHER_MONSTER); then the end of battle event 4 ($3A6E = 8 '
              'as the AI command $FB $02 sets it, with $3EE0 = 1 because the final battle disables these events) '
              'ends the battle through BattleEnd_04 without the tier change'),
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
# $7BCB is 0 in the field before the first battle of a route, so a battle with start pokes must not come first
assert not B[0].get('start'), 'a battle with start pokes must not be the first'
for a in B:
    lab, b = a['lab'], a['b']
    n = P.get(lab, a['presses'])
    # host_main.c reads script lines into 256 bytes, so the note is wrapped (a longer line's rest parses as a command)
    out += ['# ' + l for l in textwrap.wrap('Battle %s: formation %d. %s' % (lab, b, a['note']), 116)]
    out += ['wait %d' % PRE.get(lab, a.get('pre_wait', 40))]
    slots = [i for i, m in enumerate(formation(b)[1]) if m != 0x1ff]
    if a.get('kind') == 'final':
        # the final battle takes its party from the order list $0205 (battle/init_2.asm InitParty, 12 character
        # records, $FF = none): Terra, Wedge and Vicks (records 0, 14, 15); background $33 as in r33
        out += ['forcepoke 3218 FFFFFFFFFFFFFFFF',
                'poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703',
                'forcepoke 201F 00', 'poke 0205 000E0FFFFFFFFFFFFFFFFFFF',
                'poke 1FF7 4D013396FE', 'poke 05F4 F71F7E', 'poke 0594 0000CA', 'poke 05C7 01', 'poke 00E5 F71F7E0300',
                'pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8), 'poke 021B 00030A00', 'until 7BCB == 00 3000',
                'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000', 'poke 3C1C 0F270F270F27',
                'dump %s_start' % lab]
        for i in range(n):
            out += REFRESH + a.get('each', []) + ['press a 2', 'wait 58'] + (['dump %s_s%02d' % (lab, i)] if DBG and i % 2 == 1 else [])
        # no WRAM poke after the end of battle event: after the battle the refresh addresses belong to the field
        # the final battle runs with the end of battle events disabled ($3EE0 = 0, so CheckBattleEnd calls
        # CheckFinalBattle); both bytes are set together
        out += ['dump %s_p' % lab, 'poke 3EE0 01', 'poke 3A6E 08']
        for i in range(10):
            out += ['press a 2', 'wait 58'] + (['dump %s_k%d' % (lab, i)] if DBG and i % 2 else [])
        out += ['dump %s_pre' % lab] + FIELD_BACK + ['dump %s_after' % lab,
                '# the order list back to its field value (0), the battle set the used entries to $FF',
                'poke 0205 000000000000000000000000']
        continue
    out += ['forcepoke 3218 FFFFFFFFFFFFFFFF',
            'poke 1609 E703E703E703E703', 'poke 180F E703E703E703E703', 'poke 1834 E703E703E703E703']
    out += ENTER + ['pokefor 11E0 %02X%02X 90' % (b & 0xff, b >> 8), 'poke 021B 00030A00',
                    'until 7BCB == 00 3000'] + a.get('start', []) + [
                    'until 7BC2 == 05 3000', 'forcepoke 3218 0000000000000000']
    out += a['menu'] + ['poke 3C1C 0F270F270F27', 'dump %s_start' % lab]
    for i in range(n):
        out += REFRESH + ['press a 2', 'wait 58'] + (['dump %s_s%02d' % (lab, i)] if DBG and i % 2 == 1 else [])
    out += ['dump %s_p' % lab]
    out += sum((dead(s) for s in slots), [])
    for i in range(6):
        out += ['poke 3BF4 0F270F270F27', 'press a 2', 'wait 58'] + (['dump %s_k%d' % (lab, i)] if DBG else [])
    if not a.get('fanfare', True):
        # the boss death ends the battle without the victory fanfare ($628D stays 0); no press after the dead
        # status phase, so no A press reaches the field
        out += ['dump %s_pre' % lab] + FIELD_BACK + ['dump %s_after' % lab]
        continue
    for i in range(10):
        out += ['press a 2', 'wait 58']
    out += ['dump %s_pre' % lab, 'until 628D == 01 6000', 'dump %s_victory' % lab]
    out += ['press a 2', 'wait 40'] * 12
    out += ['until16 1501 == 0182 1200'] + FIELD_BACK + ['dump %s_after' % lab]
out += ['quit']
for l in out:
    assert len(l) < 200, l
open(sys.argv[1], 'w', newline='\n').write('\n'.join(out) + '\n')
