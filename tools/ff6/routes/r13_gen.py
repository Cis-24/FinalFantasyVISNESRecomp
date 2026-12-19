# Baut r13 (Kampfbefehle, zweiter Teil) aus Kopf, Praefix (wie r06), Setup und einer Zugliste.
# Aufruf: python tools/ff6/routes/r13_gen.py <ausgabe> <zuege> [msgs]
# Stand der Route (11-06): python tools/ff6/routes/r13_gen.py <aus> lore,runic,mimic,capture,xmagic,gprain,jump,morph,def:2,revert,fight,control,row:2,def:0,ctrlact,rage,hp1,lore,win 3
#   <zuege>: kommagetrennte Aktionsnamen (siehe ACT), Row/Def mit Figur: row:2, def:0; Endung ! = vor dem
#   naechsten Menue-Dump warten, bis die Aktion samt Animation fertig ist (BattleLoop laeuft wieder).
#   [msgs]: Zahl der Meldungen nach dem Sieg; ohne Angabe kein Schluss.
# Jeder Zug endet beim naechsten Kampfmenue mit einem Dump c<nn> (eigene Tags, damit die Masken von r06 mit
# den Tags m<nn> nicht auf r13 greifen und umgekehrt).
import sys
from route_env import HERE

prefix = open(HERE + "r06_prefix.txt").read()

HEADER = """# r13: Kampfbefehle (PLAN Phase 8), zweiter Teil: die Befehle, die r06 nicht abdeckt, im selben Event-Kampf gegen
# die zwei Narshe-Wachen. Terra (Actor 0, eine echte Figur mit Spruch- und Lore-Liste): Lore (Aqua Rake), X-Magic
# (zweimal der erste Spruch der Liste, Cure), Morph, Revert, Fight, Def. Wedge: Runic, Capture, Jump, Control und ein
# Angriff der gesteuerten Wache. Vicks: Mimic (wiederholt Runic), GP Rain, Def, Row, Rage. Row und Def ueber
# links/rechts im Befehlsfenster. Schluss: Wachen auf 1 HP, Terra Aqua Rake, Sieg, drei Meldungen, Rueckkehr aufs Field.
# Einstieg und Kampfstart wie r06 (Praefix bis $106A == 21, Event bei $7E:1FF7). Lag-Abgleich wie r06: Wachen-ATB per
# forcepoke auf 0, zbe bei jedem Menue und vor jedem bestaetigenden A gleichgesetzt; nach Jump bleibt zbe 1000 Bilder
# fest. Die Reihenfolge der Menues ist nicht reihum (nach Morph und Revert kommt Terra sofort wieder dran), sie ist
# auf Referenz und Recomp gleich und steht deshalb fest in der Route.
# Generated with tools/ff6/routes/r13_gen.py (see make_routes.py there)."""

SETUP = """# Party: HP/MP 999, Status frei (kein Magitek), Befehle. Slot 0 Terra $1600, Slot 14 Wedge $1806, Slot 15 Vicks $182B.
# Terra: Lore, X-Magic, Morph, Fight. Wedge: Runic, Capture, Jump, Control. Vicks: Mimic, GP Rain, Rage, Item.
# Runic braucht eine Waffe mit Runic-Flag (battle/party.asm UpdateCmdList); Wedge traegt die MithrilBlade
# (data/item_prop.asm: BUSHIDO, TWO_HAND, RUNIC).
poke 1609 E703E703E703E703
poke 1614 00000C170300
poke 161E 00
poke 180F E703E703E703E703
poke 181A 00000B06160E
poke 1834 E703E703E703E703
poke 183F 000012181001
# Morph: $1DD1.2 (als w7e3eb0 + 12 in den Kampf kopiert, battle/init.asm:43) gibt den Befehl frei, die Morph-Leiste
# $1CF6 muss ueber $0F liegen (battle/party.asm InitCmdList, UpdateCmdList). $FF: Morph haelt rund 2000 ATB-Takte.
poke 1CF6 FF
poke 1DD1 04
# Event: 4D 01 3F (Kampfgruppe 1 = zweimal Kampf 2), 96 (einblenden), FE (wie r06)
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
# Wachen (Monster 6, 7) auf 5000 HP, ihre ATB bleibt 0 (wie r06).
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


# Aktion -> (Figur, Zeilen). Cursorplaetze wie im Setup.
ACT = {
    "lore": (0, lambda: ["# Terra: Lore, Aqua Rake. Die Lore-Liste hat feste Plaetze (Index = Lore-Nummer), Aqua Rake ist",
                         "# Nummer 3; Zeile $8927 + Figur (btlgfx/cursor.asm LORE_SELECT)."]
             + ["press a 2", "until 7BC2 == 1B 300"]
             + sum((["press down 2", "until 8927 == %02X 60" % i] for i in range(1, 4)), [])
             + ["press a 2"] + tgt()),
    "xmagic": (0, lambda: ["# Terra: X-Magic, zweimal Fire"] + cursor(0, 1) + ["press a 2"] + sub(0x0E) + tgt()
               + sub(0x0E) + tgt()),
    "morph": (0, lambda: ["# Terra: Morph (Ziel ist Terra selbst)"] + cursor(0, 2) + ["press a 2"] + tgt()),
    "revert": (0, lambda: ["# Terra: Revert (ersetzt Morph auf demselben Platz)"] + cursor(0, 2) + ["press a 2"] + tgt()),
    "fight": (0, lambda: ["# Terra: Fight"] + cursor(0, 3) + ["press a 2"] + tgt()),
    "runic": (1, lambda: ["# Wedge: Runic"] + ["press a 2"] + tgt()),
    "capture": (1, lambda: ["# Wedge: Capture"] + cursor(1, 1) + ["press a 2"] + tgt()),
    "jump": (1, lambda: ["# Wedge: Jump. Die Landung kommt ueber die Advance-Wait-Warteschlange (battle/action_1.asm _00e4)",
                         "# rund 750 Bilder spaeter; ob vor oder nach dem naechsten Menue, entscheidet der Lag. zbe bleibt deshalb",
                         "# 1000 Bilder lang fest, die Landung (Schaden per Rand) liegt auf beiden Seiten in diesem Fenster."]
             + cursor(1, 2) + ["press a 2"] + tgt() + ["pokefor 00BE {zbe} 1000"]),
    "control": (1, lambda: ["# Wedge: Control"] + cursor(1, 3) + ["press a 2"] + tgt()),
    "ctrlact": (1, lambda: ["# Wedge steuert die Wache: erster Eintrag im Control-Menue"] + ["press a 2"] + tgt()),
    "mimic": (2, lambda: ["# Vicks: Mimic"] + ["press a 2"] + tgt()),
    "gprain": (2, lambda: ["# Vicks: GP Rain"] + cursor(2, 1) + ["press a 2"] + tgt()),
    "rage": (2, lambda: ["# Vicks: Rage, erster bekannter Rage (Ziel ist Vicks selbst, btlgfx/cursor.asm RAGE_SELECT)"]
             + cursor(2, 2) + ["press a 2"] + sub(0x1E) + tgt()
             + ["# Mit Rage handelt Vicks danach selbstaendig (wie nach Dance in r06); seine ATB ($321C) bleibt 0.",
                "forcepoke 321C 0000"]),
}


def row(fig):
    return ["# Figur %d: Row (links im Befehlsfenster, btlgfx/cursor.asm CMD_SELECT)" % fig, "press left 2"] + sub(0x24)


def defend(fig):
    return ["# Figur %d: Def (rechts im Befehlsfenster)" % fig, "press right 2"] + sub(0x27)


def commit(acts, k):
    # zbe vor dem letzten A (Bestaetigung) gleichsetzen
    i = len(acts) - 1 - acts[::-1].index("press a 2")
    z = "%02X" % ((k * 16 + 9) & 0xFF)
    return [a.replace("{zbe}", z) for a in acts[:i] + ["poke 00BE " + z] + acts[i:]]


def menu(k, idle=False):
    out = ["until 7BCB == 00 3000", "until 7BC2 == 05 3000"]
    if idle:
        out += ["# Warten, bis die Aktion samt Animation fertig ist: BattleLoop erhoeht zbe erst danach wieder.",
                "poke 00BE %02X" % ((k * 16) & 0xFF), "until 00BE != %02X 600" % ((k * 16) & 0xFF)]
    return out + ["poke 00BE %02X" % ((k * 16 + 1) & 0xFF), "dump c%02d" % k]


def turn(name):
    if ":" in name:
        a, f = name.split(":")
        return (row if a == "row" else defend)(int(f))
    return ACT[name][1]()


HP1 = ["# Schluss: Wachen auf 1 HP. Lore Aqua Rake trifft beide (Fire aus X-Magic richtet bei den Wachen keinen",
       "# Schaden an, schon im Zug davor nicht).",
       "poke 3C00 01000100"]


def victory(msgs):
    # Sieg, Meldungen, Rueckkehr aufs Field (wie r05/r06)
    out = ["until 628D == 01 3000", "dump c_victory"]
    for i in range(1, msgs + 1):
        out += ["until E9F5 != 00 600", "wait 8", "dump c_msg%d" % i, "press a 2", "until E9F5 == 00 600"]
    out += ["until16 1501 == 0182 1200", "until 0082 == 13 3000", "until16 00E5 == 0000 600",
            "until 00E7 == CA 100", "wait 60", "dump c_after"]
    return out


def build(turns, msgs=None, quit=True):
    # Sondermarken: hp1 (Wachen auf 1 HP vor dem naechsten Zug), win (der vorige Zug beendet den Kampf).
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
