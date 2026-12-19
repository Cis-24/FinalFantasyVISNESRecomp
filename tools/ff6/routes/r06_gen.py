# Baut r06 (Kampfbefehle) aus Kopf, Praefix, Setup und einer Zugliste.
# Aufruf: python tools/ff6/routes/r06_gen.py <ausgabe> <zuege> [msgs]
#   <zuege>: kommagetrennt, je Zug Figur:Befehlsnummer, z. B. 1:0,0:0 (Figur 0 Terra, 1 Wedge, 2 Vicks)
#   [msgs]: Zahl der Meldungen nach dem Sieg; ohne Angabe kein Schluss.
# Jeder Zug endet beim naechsten Kampfmenue mit einem Dump m<nn>.
# Stand der committeten Route (11-05): python tools/ff6/routes/r06_gen.py <aus> 0:0,1:0,2:0,0:1,1:1,2:2,0:2,1:2,2:3,0:3,1:3,2:1 3
import sys
from route_env import HERE

prefix = open(HERE + "r06_prefix.txt").read()

HEADER = """# r06: Kampfbefehle (PLAN Phase 8), erster Teil: zwoelf Befehle in einem Event-Kampf gegen die zwei Narshe-Wachen.
# Terra: Fight, Magic (Cure), Summon (Ramuh), Item (Tonic). Wedge: Steal, SwdTech (Slash), Throw (Shuriken),
# Tools (AutoCrossbow). Vicks: Blitz (Pummel), Sketch, Slot, Dance (Love Sonata). Danach Wachen auf 1 HP, Terra
# Summon, Wedge Tools, Sieg, vier Meldungen, Rueckkehr aufs Field.
# Einstieg wie r03 bis zum freien Field ($106A == 21). Statt bsnes-SRAM (PLAN 5.1; der bsnes-Core liefert kein WRAM)
# setzt die Route Party, Inventar und Skills per poke und startet den Kampf ueber ein Event bei $7E:1FF7 wie r04:
# 4D 01 3F (Kampfgruppe 1 = zweimal Kampf 2), 96 (einblenden, $4D schaltet das automatische Einblenden ab), FE.
# Kampfmenue: $7BC2 Zustand (btlgfx/menu.asm MENU_INPUT), $890F+Figur Befehlscursor, $62CA aktive Figur.
# Lag: Das Kampfmenue laeuft im NMI (btlgfx/menu.asm:3955), BattleLoop mit ATB und zbe in der Hauptschleife.
# snes9x hat waehrend Animationen Lag-Frames, der Recomp nicht. Deshalb: Wachen-ATB per forcepoke auf 0 (sie
# handeln nie), zbe bei jedem Menue und vor jedem bestaetigenden A gleichgesetzt. Ab m10 weichen trotzdem
# Schadenswerte ab (Streuung per Rand zur Ausfuehrungszeit); die Masken dafuer stehen in validation/masks.toml.
# Generated with tools/ff6/routes/r06_gen.py (see make_routes.py there)."""

SETUP = """# Party: HP/MP 999, Status frei (kein Magitek), Befehle. Slot 0 Terra $1600, Slot 14 $1806, Slot 15 $182B.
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
# Skills: SwdTech 1-4, Blitz 1-4, Dance Love Sonata (Bit 3). Lore braucht eine Spruchliste, die haben nur Figuren
# mit Actor < Gogo (battle/party.asm, InitSpellList), also nicht die Soldaten. Love Sonata ist der Tanz zum
# Kampfhintergrund NARSHE_EXT (data/battle_bg_dance.asm): Dann wuerfelt der Tanzbefehl nicht, ob der Hintergrund
# wechselt oder die Figur stolpert (battle/battle_cmd.asm:632-635, RandCarry zur Ausfuehrungszeit).
poke 1CF7 0F
poke 1D28 0F
poke 1D4C 08
# Event: 4D 01 3F (Kampfgruppe 1 = zweimal Kampf 2), 96 (einblenden: $4D schaltet das automatische Einblenden
# nach dem Kampf ab, field/event.asm EventCmd_4d), FE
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
# Wachen (Monster 6, 7) auf 5000 HP. Ihre ATB ($3218 + 2 * Eintrag, battle/atb.asm:113) bleibt 0: Die Wachen
# handeln nie. Das Kampfmenue laeuft im NMI (btlgfx/menu.asm:3955), BattleLoop mit ATB und zbe in der
# Hauptschleife; snes9x hat dort Lag-Frames, der Recomp nicht. Monsterzuege landeten sonst auf beiden Seiten
# zwischen verschiedenen Menueschritten. zbe wird bei jedem Menue und vor jedem bestaetigenden A gleichgesetzt.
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


# Befehle je Figur, Reihenfolge wie in der Befehlsliste
ACT = {
    (0, 0): lambda: ["# Terra: Fight", "press a 2"] + tgt(),
    (0, 1): lambda: ["# Terra: Magic, erster Spruch der Liste (Cure, die Liste beginnt mit den Heilzaubern)"] + cursor(0, 1) + ["press a 2"] + sub(0x0E) + tgt(),
    (0, 2): lambda: ["# Terra: Summon (Ramuh), Ziel automatisch (alle Gegner), keine Zielauswahl"] + cursor(0, 2) + ["press a 2"],
    (0, 3): lambda: ["# Terra: Item, Tonic. Erstes A waehlt das Item zum Tauschen ($7B02), zweites A benutzt es"]
    + cursor(0, 3) + ["press a 2"] + sub(0x0A) + ["until 7B02 == 01 60", "press a 2"] + tgt(),
    (1, 0): lambda: ["# Wedge: Steal", "press a 2"] + tgt(),
    (1, 1): lambda: ["# Wedge: SwdTech, Stufe 3 (Zaehler $7B82 / 32 = 2)"] + cursor(1, 1)
    + ["press a 2", "until 7BC2 == 37 300", "until 7B82 == 50 600", "press a 2"],
    (1, 2): lambda: ["# Wedge: Throw, Shuriken"] + cursor(1, 2) + ["press a 2"] + sub(0x2D) + tgt(),
    (1, 3): lambda: ["# Wedge: Tools, AutoCrossbow"] + cursor(1, 3) + ["press a 2"] + sub(0x30) + tgt(),
    (2, 0): lambda: ["# Vicks: Blitz, Pummel (links, rechts, links)", "press a 2", "until 7BC2 == 3D 300",
                     "wait 4", "press left 2", "wait 4", "press right 2", "wait 4", "press left 2", "wait 4",
                     "press a 2"],
    (2, 1): lambda: ["# Vicks: Dance, Love Sonata. Die Liste hat feste Plaetze in zwei Spalten (Index = Zeile * 2 + Spalte,",
                     "# battle/init_skills.asm:15-24, btlgfx/cursor.asm _c1849e), Cursor Spalte $8937+Figur, Zeile $893B+Figur.",
                     "# Love Sonata ist Index 3. Ziel ist der Taenzer selbst ($7A84 = 2)."]
    + cursor(2, 1) + ["press a 2", "until 7BC2 == 21 300", "press down 2", "until 893D == 01 60",
                      "press right 2", "until 8939 == 01 60", "press a 2"] + tgt()
    + ["# Ein tanzender Vicks handelt danach selbstaendig, sobald seine ATB voll ist (battle/action_1.asm",
       "# RandDanceAction), auf beiden Seiten zu verschiedenen Zeiten. Seine ATB ($321C) bleibt deshalb wie die der",
       "# Wachen auf 0."
       , "forcepoke 321C 0000"],
    (2, 2): lambda: ["# Vicks: Sketch"] + cursor(2, 2) + ["press a 2"] + tgt(),
    (2, 3): lambda: ["# Vicks: Slot. Walzen $7B8C-$7B8E laufen je Bild -4 ab 0 und halten nach A am naechsten",
                     "# Vielfachen von 16 ($7B8F-$7B91 gesetzt, btlgfx/cursor.asm:2672). Gekeyt auf xC, 2 Bilder Spiel.",
                     "# Vierter Druck nach dem Halt von Walze 3 bestaetigt (GetSlotAttack)."]
    + cursor(2, 3) + ["press a 2", "until 7BC2 == 08 300",
                      "until 7B8C == AC 300", "press a 2", "until 7B8F == 01 120",
                      "until 7B8D == 6C 300", "press a 2", "until 7B90 == 01 300",
                      "until 7B8E == 2C 300", "press a 2", "until 7B91 == 01 300",
                      "dump slot", "press a 2"],
}

# Nach diesen Zuegen vor dem Dump warten, bis die Hauptschleife wieder laeuft: zbe auf einen Wert setzen und warten,
# bis BattleLoop ihn erhoeht (battle/main.asm:18). Waehrend einer Animation laeuft die Hauptschleife nicht.
# Probe L3 (11-05) mit Warten vor jedem Dump: schlechter (Wartezeiten je Seite verschieden, Schaden ab m07
# verschieden). Deshalb nur nach dem Tanz.
IDLE_AFTER = {(2, 1)}


def commit(acts, k):
    # zbe vor dem letzten A (Bestaetigung) gleichsetzen
    i = len(acts) - 1 - acts[::-1].index("press a 2")
    return acts[:i] + ["poke 00BE %02X" % (k * 16 + 9)] + acts[i:]


def menu(k, idle=False):
    out = ["until 7BCB == 00 3000", "until 7BC2 == 05 3000"]
    if idle:
        out += ["# Warten, bis die Aktion samt Animation fertig ist: BattleLoop erhoeht zbe erst danach wieder.",
                "poke 00BE %02X" % (k * 16), "until 00BE != %02X 600" % (k * 16)]
    return out + ["poke 00BE %02X" % (k * 16 + 1), "dump m%02d" % k]


def finale(msgs):
    # Wachen auf 1 HP, dann Angriffe auf alle Gegner: Ramuh trifft nur eine Wache (die andere bleibt bei 1 HP),
    # AutoCrossbow die zweite. Sieg, Meldungen, Rueckkehr aufs Field (wie r05).
    out = ["# Schluss: Wachen auf 1 HP, Terra Summon, Wedge Tools, Sieg ($628D == 01)",
           "# Wache 0 hat seit m09 Sap (Status 2 Bit 6, $3EE5 + 2 * 6, common/const.inc STATUS2). Der Sap-Schaden tickt",
           "# zeitgesteuert (Zaehler $3AF0,x); bei 1 HP entschiede der Lag, ob Sap oder ein Angriff die Wache toetet.",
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
