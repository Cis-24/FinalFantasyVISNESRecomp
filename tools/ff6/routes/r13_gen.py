# Builds r13 (battle commands, second part) from header, prefix (as r06), setup and a list of turns.
# Usage: python tools/ff6/routes/r13_gen.py <out> <turns> [msgs]
# State of the route (11-06): python tools/ff6/routes/r13_gen.py <out> lore,runic,mimic,capture,xmagic,gprain,jump,morph,def:2,revert,fight,control,row:2,def:0,ctrlact,rage,hp1,lore,win 3
#   <turns>: comma separated action names (see ACT), Row/Def with the character: row:2, def:0; a final ! = wait
#   before the next menu dump until the action and its animation are over (BattleLoop runs again).
#   [msgs]: number of messages after the victory; without it no ending.
# Every turn ends at the next battle menu with a dump c<nn> (tags of its own, so that the masks of r06 with
# the tags m<nn> do not apply to r13 and the other way round).
import sys
from route_env import HERE

prefix = open(HERE + "r06_prefix.txt").read()

HEADER = """# r13: battle commands (PLAN phase 8), second part: the commands r06 does not cover, in the same event battle
# against the two Narshe guards. Terra (actor 0, a real character with a spell and lore list): Lore (Aqua Rake),
# X-Magic (twice the first spell of the list, Cure), Morph, Revert, Fight, Def. Wedge: Runic, Capture, Jump, Control
# and an attack of the controlled guard. Vicks: Mimic (repeats Runic), GP Rain, Def, Row, Rage. Row and Def through
# left/right in the command window. End: guards to 1 HP, Terra Aqua Rake, victory, three messages, return to the field.
# Entry and battle start as in r06 (prefix up to $106A == 21, event at $7E:1FF7). Lag alignment as in r06: the guards'
# ATB to 0 by forcepoke, zbe set equal at every menu and before every confirming A; after Jump zbe stays fixed for
# 1000 frames. The menus do not come in turn (after Morph and Revert it is Terra's turn again at once); their order
# is equal on the reference and the recomp and is therefore fixed in the route.
# Generated with tools/ff6/routes/r13_gen.py (see make_routes.py there)."""

SETUP = """# Party: HP/MP 999, status clear (no Magitek), commands. Slot 0 Terra $1600, slot 14 Wedge $1806, slot 15 Vicks $182B.
# Terra: Lore, X-Magic, Morph, Fight. Wedge: Runic, Capture, Jump, Control. Vicks: Mimic, GP Rain, Rage, Item.
# Runic needs a weapon with the Runic flag (battle/party.asm UpdateCmdList); Wedge carries the MithrilBlade
# (data/item_prop.asm: BUSHIDO, TWO_HAND, RUNIC).
poke 1609 E703E703E703E703
poke 1614 00000C170300
poke 161E 00
poke 180F E703E703E703E703
poke 181A 00000B06160E
poke 1834 E703E703E703E703
poke 183F 000012181001
# Morph: $1DD1.2 (copied into the battle as w7e3eb0 + 12, battle/init.asm:43) enables the command, and the Morph
# gauge $1CF6 must be above $0F (battle/party.asm InitCmdList, UpdateCmdList). $FF: Morph lasts about 2000 ATB ticks.
poke 1CF6 FF
poke 1DD1 04
# Event: 4D 01 3F (battle group 1 = battle 2 twice), 96 (fade in), FE (as in r06)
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
# Guards (monsters 6, 7) to 5000 HP, their ATB stays 0 (as in r06).
poke 3C00 88138813
poke 3C28 88138813
forcepoke 3224 00000000
dump c01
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


# action -> (character, lines). Cursor places as in the setup.
ACT = {
    "lore": (0, lambda: ["# Terra: Lore, Aqua Rake. The lore list has fixed places (index = lore number), Aqua Rake is",
                         "# number 3; row $8927 + character (btlgfx/cursor.asm LORE_SELECT)."]
             + ["press a 2", "until 7BC2 == 1B 300"]
             + sum((["press down 2", "until 8927 == %02X 60" % i] for i in range(1, 4)), [])
             + ["press a 2"] + tgt()),
    "xmagic": (0, lambda: ["# Terra: X-Magic, Fire twice"] + cursor(0, 1) + ["press a 2"] + sub(0x0E) + tgt()
               + sub(0x0E) + tgt()),
    "morph": (0, lambda: ["# Terra: Morph (the target is Terra)"] + cursor(0, 2) + ["press a 2"] + tgt()),
    "revert": (0, lambda: ["# Terra: Revert (replaces Morph in the same place)"] + cursor(0, 2) + ["press a 2"] + tgt()),
    "fight": (0, lambda: ["# Terra: Fight"] + cursor(0, 3) + ["press a 2"] + tgt()),
    "runic": (1, lambda: ["# Wedge: Runic"] + ["press a 2"] + tgt()),
    "capture": (1, lambda: ["# Wedge: Capture"] + cursor(1, 1) + ["press a 2"] + tgt()),
    "jump": (1, lambda: ["# Wedge: Jump. The landing comes through the advance wait queue (battle/action_1.asm _00e4)",
                         "# about 750 frames later; whether before or after the next menu depends on the lag. So zbe stays",
                         "# fixed for 1000 frames, and the landing (damage by Rand) falls into that window on both sides."]
             + cursor(1, 2) + ["press a 2"] + tgt() + ["pokefor 00BE {zbe} 1000"]),
    "control": (1, lambda: ["# Wedge: Control"] + cursor(1, 3) + ["press a 2"] + tgt()),
    "ctrlact": (1, lambda: ["# Wedge controls the guard: first entry of the Control menu"] + ["press a 2"] + tgt()),
    "mimic": (2, lambda: ["# Vicks: Mimic"] + ["press a 2"] + tgt()),
    "gprain": (2, lambda: ["# Vicks: GP Rain"] + cursor(2, 1) + ["press a 2"] + tgt()),
    "rage": (2, lambda: ["# Vicks: Rage, the first known rage (the target is Vicks, btlgfx/cursor.asm RAGE_SELECT)"]
             + cursor(2, 2) + ["press a 2"] + sub(0x1E) + tgt()
             + ["# With Rage Vicks then acts alone (as after Dance in r06); the ATB of Vicks ($321C) stays 0.",
                "forcepoke 321C 0000"]),
}


def row(fig):
    return ["# Character %d: Row (left in the command window, btlgfx/cursor.asm CMD_SELECT)" % fig, "press left 2"] + sub(0x24)


def defend(fig):
    return ["# Character %d: Def (right in the command window)" % fig, "press right 2"] + sub(0x27)


def commit(acts, k):
    # set zbe equal before the last A (the confirmation)
    i = len(acts) - 1 - acts[::-1].index("press a 2")
    z = "%02X" % ((k * 16 + 9) & 0xFF)
    return [a.replace("{zbe}", z) for a in acts[:i] + ["poke 00BE " + z] + acts[i:]]


def menu(k, idle=False):
    out = ["until 7BCB == 00 3000", "until 7BC2 == 05 3000"]
    if idle:
        out += ["# Wait until the action and its animation are over: only then BattleLoop counts zbe up again.",
                "poke 00BE %02X" % ((k * 16) & 0xFF), "until 00BE != %02X 600" % ((k * 16) & 0xFF)]
    return out + ["poke 00BE %02X" % ((k * 16 + 1) & 0xFF), "dump c%02d" % k]


def turn(name):
    if ":" in name:
        a, f = name.split(":")
        return (row if a == "row" else defend)(int(f))
    return ACT[name][1]()


HP1 = ["# End: guards to 1 HP. Lore Aqua Rake hits both (Fire from X-Magic does no damage to the guards,",
       "# nor did it in the turn before).",
       "poke 3C00 01000100"]


def victory(msgs):
    # Victory, messages, return to the field (as in r05/r06)
    out = ["until 628D == 01 3000", "dump c_victory"]
    for i in range(1, msgs + 1):
        out += ["until E9F5 != 00 600", "wait 8", "dump c_msg%d" % i, "press a 2", "until E9F5 == 00 600"]
    out += ["until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600",
            "until 00E7 == CA 100", "wait 60", "dump c_after"]
    return out


def build(turns, msgs=None, quit=True):
    # Special marks: hp1 (guards to 1 HP before the next turn), win (the previous turn ends the battle).
    out = [HEADER, prefix.rstrip("\n"), SETUP.rstrip("\n")]
    k = 1
    for i, t in enumerate(turns):
        if t == "hp1":
            out += HP1
            continue
        if t == "win":
            out += victory(msgs or 0)
            break
        k += 1
        idle = t.endswith("!")
        out += commit(turn(t.rstrip("!")), k)
        if i + 1 < len(turns) and turns[i + 1] == "win":
            continue
        out += menu(k, idle)
    if quit:
        out.append("quit")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    turns = [t for t in sys.argv[2].split(",") if t] if len(sys.argv) > 2 else []
    msgs = int(sys.argv[3]) if len(sys.argv) > 3 else None
    open(sys.argv[1], "w", newline="\n").write(build(turns, msgs))
