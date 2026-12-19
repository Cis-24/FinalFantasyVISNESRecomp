# Builds r06 (battle commands) from header, prefix, setup and a list of turns.
# Usage: python tools/ff6/routes/r06_gen.py <out> <turns> [msgs]
#   <turns>: comma separated, per turn character:command number, e.g. 1:0,0:0 (character 0 Terra, 1 Wedge, 2 Vicks)
#   [msgs]: number of messages after the victory; without it no ending.
# Every turn ends at the next battle menu with a dump m<nn>.
# State of the committed route (11-05): python tools/ff6/routes/r06_gen.py <out> 0:0,1:0,2:0,0:1,1:1,2:2,0:2,1:2,2:3,0:3,1:3,2:1 3
import sys
from route_env import HERE

prefix = open(HERE + "r06_prefix.txt").read()

HEADER = """# r06: battle commands (PLAN phase 8), first part: twelve commands in an event battle against the two Narshe guards.
# Terra: Fight, Magic (Cure), Summon (Ramuh), Item (Tonic). Wedge: Steal, SwdTech (Slash), Throw (Shuriken),
# Tools (AutoCrossbow). Vicks: Blitz (Pummel), Sketch, Slot, Dance (Love Sonata). Then the guards to 1 HP, Terra
# Summon, Wedge Tools, victory, four messages, return to the field.
# Entry as in r03 up to the free field ($106A == 21). Instead of a bsnes SRAM (PLAN 5.1; the bsnes core gives no WRAM)
# the route sets party, inventory and skills by poke and starts the battle through an event at $7E:1FF7 as in r04:
# 4D 01 3F (battle group 1 = battle 2 twice), 96 (fade in, $4D turns the automatic fade-in off), FE.
# Battle menu: $7BC2 state (btlgfx/menu.asm MENU_INPUT), $890F+character command cursor, $62CA active character.
# Lag: the battle menu runs in the NMI (btlgfx/menu.asm:3955), BattleLoop with ATB and zbe in the main loop.
# snes9x has lag frames during animations, the recomp has not. Hence: the guards' ATB to 0 by forcepoke (they
# never act), zbe set equal at every menu and before every confirming A. From m10 on damage values still
# differ (spread by Rand at execution time); the masks for that are in validation/masks.toml.
# Generated with tools/ff6/routes/r06_gen.py (see make_routes.py there)."""

SETUP = """# Party: HP/MP 999, status clear (no Magitek), commands. Slot 0 Terra $1600, slot 14 $1806, slot 15 $182B.
poke 1609 E703E703E703E703
poke 1614 000000021901
poke 161E 00
poke 180F E703E703E703E703
poke 181A 000005070809
poke 1834 E703E703E703E703
poke 183F 00000A130D0F
# Items: Tonic, Shuriken, AutoCrossbow, NoiseBlaster
poke 1869 E841AAA3
poke 1969 05050202
# Skills: SwdTech 1-4, Blitz 1-4, Dance Love Sonata (bit 3). Lore needs a spell list, which only characters
# with actor < Gogo have (battle/party.asm, InitSpellList), so not the soldiers. Love Sonata is the dance of the
# battle background NARSHE_EXT (data/battle_bg_dance.asm): then the dance command does not roll whether the
# background changes or the character stumbles (battle/battle_cmd.asm:632-635, RandCarry at execution time).
poke 1CF7 0F
poke 1D28 0F
poke 1D4C 08
# Event: 4D 01 3F (battle group 1 = battle 2 twice), 96 (fade in: $4D turns off the automatic fade-in
# after the battle, field/event.asm EventCmd_4d), FE
poke 1FF7 4D013F96FE
poke 05F4 F71F7E
poke 0594 0000CA
poke 05C7 01
poke 00E5 F71F7E0300
until 8233 == 3F 300
poke 021B 00030A00
until 7BCB == 00 3000
until 7BC2 == 05 3000
poke 00BE EE
# Guards (monsters 6, 7) to 5000 HP. Their ATB ($3218 + 2 * entry, battle/atb.asm:113) stays 0: the guards
# never act. The battle menu runs in the NMI (btlgfx/menu.asm:3955), BattleLoop with ATB and zbe in the
# main loop; snes9x has lag frames there, the recomp has not. Otherwise monster turns would fall between
# different menu steps on the two sides. zbe is set equal at every menu and before every confirming A.
poke 3C00 88138813
poke 3C28 88138813
forcepoke 3224 00000000
dump m01
"""


def cursor(fig, n):
    out = []
    for i in range(1, n + 1):
        out += ["press down 2", "until %04X == %02X 60" % (0x890F + fig, i)]
    return out


def tgt():
    return ["until 7BC2 == 38 300", "press a 2"]


def sub(state):
    return ["until 7BC2 == %02X 300" % state, "press a 2"]


# Commands per character, in the order of the command list
ACT = {
    (0, 0): lambda: ["# Terra: Fight", "press a 2"] + tgt(),
    (0, 1): lambda: ["# Terra: Magic, first spell of the list (Cure, the list starts with the healing spells)"] + cursor(0, 1) + ["press a 2"] + sub(0x0E) + tgt(),
    (0, 2): lambda: ["# Terra: Summon (Ramuh), automatic target (all enemies), no target selection"] + cursor(0, 2) + ["press a 2"],
    (0, 3): lambda: ["# Terra: Item, Tonic. The first A selects the item for a swap ($7B02), the second A uses it"]
    + cursor(0, 3) + ["press a 2"] + sub(0x0A) + ["until 7B02 == 01 60", "press a 2"] + tgt(),
    (1, 0): lambda: ["# Wedge: Steal", "press a 2"] + tgt(),
    (1, 1): lambda: ["# Wedge: SwdTech, level 3 (counter $7B82 / 32 = 2)"] + cursor(1, 1)
    + ["press a 2", "until 7BC2 == 37 300", "until 7B82 == 50 600", "press a 2"],
    (1, 2): lambda: ["# Wedge: Throw, Shuriken"] + cursor(1, 2) + ["press a 2"] + sub(0x2D) + tgt(),
    (1, 3): lambda: ["# Wedge: Tools, AutoCrossbow"] + cursor(1, 3) + ["press a 2"] + sub(0x30) + tgt(),
    (2, 0): lambda: ["# Vicks: Blitz, Pummel (left, right, left)", "press a 2", "until 7BC2 == 3D 300",
                     "wait 4", "press left 2", "wait 4", "press right 2", "wait 4", "press left 2", "wait 4",
                     "press a 2"],
    (2, 1): lambda: ["# Vicks: Dance, Love Sonata. The list has fixed places in two columns (index = row * 2 + column,",
                     "# battle/init_skills.asm:15-24, btlgfx/cursor.asm _c1849e), cursor column $8937+character, row $893B+character.",
                     "# Love Sonata is index 3. The target is the dancer ($7A84 = 2)."]
    + cursor(2, 1) + ["press a 2", "until 7BC2 == 21 300", "press down 2", "until 893D == 01 60",
                      "press right 2", "until 8939 == 01 60", "press a 2"] + tgt()
    + ["# A dancing Vicks then acts alone as soon as the ATB gauge is full (battle/action_1.asm",
       "# RandDanceAction), at different times on the two sides. So the ATB of Vicks ($321C) stays at 0 like",
       "# that of the guards."
       , "forcepoke 321C 0000"],
    (2, 2): lambda: ["# Vicks: Sketch"] + cursor(2, 2) + ["press a 2"] + tgt(),
    (2, 3): lambda: ["# Vicks: Slot. The reels $7B8C-$7B8E run by -4 per frame from 0 and stop after A at the next",
                     "# multiple of 16 ($7B8F-$7B91 set, btlgfx/cursor.asm:2672). Keyed on xC, 2 frames of margin.",
                     "# The fourth press after reel 3 has stopped confirms (GetSlotAttack)."]
    + cursor(2, 3) + ["press a 2", "until 7BC2 == 08 300",
                      "until 7B8C == AC 300", "press a 2", "until 7B8F == 01 120",
                      "until 7B8D == 6C 300", "press a 2", "until 7B90 == 01 300",
                      "until 7B8E == 2C 300", "press a 2", "until 7B91 == 01 300",
                      "dump slot", "press a 2"],
}

# After these turns wait before the dump until the main loop runs again: set zbe to a value and wait
# until BattleLoop counts it up (battle/main.asm:18). The main loop does not run during an animation.
# Trial L3 (11-05) with a wait before every dump: worse (waits differ per side, damage differs
# from m07 on). So only after the dance.
IDLE_AFTER = {(2, 1)}


def commit(acts, k):
    # set zbe equal before the last A (the confirmation)
    i = len(acts) - 1 - acts[::-1].index("press a 2")
    return acts[:i] + ["poke 00BE %02X" % (k * 16 + 9)] + acts[i:]


def menu(k, idle=False):
    out = ["until 7BCB == 00 3000", "until 7BC2 == 05 3000"]
    if idle:
        out += ["# Wait until the action and its animation are over: only then BattleLoop counts zbe up again.",
                "poke 00BE %02X" % (k * 16), "until 00BE != %02X 600" % (k * 16)]
    return out + ["poke 00BE %02X" % (k * 16 + 1), "dump m%02d" % k]


def finale(msgs):
    # Guards to 1 HP, then attacks on all enemies: Ramuh hits only one guard (the other stays at 1 HP),
    # AutoCrossbow the second one. Victory, messages, return to the field (as in r05).
    out = ["# End: guards to 1 HP, Terra Summon, Wedge Tools, victory ($628D == 01)",
           "# Guard 0 has Sap since m09 (status 2 bit 6, $3EE5 + 2 * 6, common/const.inc STATUS2). The Sap damage ticks",
           "# by time (counter $3AF0,x); at 1 HP the lag would decide whether Sap or an attack kills the guard.",
           "poke 3C00 01000100",
           "poke 3EF1 00"]
    out += commit(ACT[(0, 2)](), 14) + menu(14)
    out += commit(ACT[(1, 3)](), 15)
    out += ["until 628D == 01 3000", "dump victory"]
    for i in range(1, msgs + 1):
        out += ["until E9F5 != 00 600", "wait 8", "dump msg%d" % i, "press a 2", "until E9F5 == 00 600"]
    out += ["until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600",
            "until 00E7 == CA 100", "wait 60", "dump after"]
    return out


def build(turns, quit=True, fin=None):
    out = [HEADER, prefix.rstrip("\n"), SETUP.rstrip("\n")]
    for k, (f, c) in enumerate(turns, start=2):
        out += commit(ACT[(f, c)](), k) + menu(k, (f, c) in IDLE_AFTER)
    if fin:
        out += finale(fin)
    if quit:
        out.append("quit")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    turns = [tuple(int(x) for x in t.split(":")) for t in sys.argv[2].split(",") if ":" in t] if len(sys.argv) > 2 else []
    fin = int(sys.argv[3]) if len(sys.argv) > 3 else None
    open(sys.argv[1], "w", newline="\n").write(build(turns, fin=fin))
