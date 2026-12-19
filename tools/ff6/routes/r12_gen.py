# Erzeugt die Probe-Route fuer Listen-Scrollen im Menue (PLAN Phase 7, Punkt "Fenster-HDMA und Cursor-Scrolling").
#
#   python tools/ff6/routes/r12_gen.py <out.txt>
#
# Einstieg wie r04 bis zum Oeffnen des Hauptmenues (gleiche Field-Zeit, sonst laufen eingefrorene Field-Zaehler wie
# $10D1/$10D2 anders ueber). Volles Inventar und alle Zauber fuer Terra erst im offenen Menue per poke.
# Jeder Schritt beginnt auf einem $CF-Stand (beide Seiten in derselben Phase), danach zaehlen Frames:
# `press <t> 1` haelt einen Frame und laesst einen los, jeder Dump danach liegt einen Frame weiter.
# So sieht der Vergleich jedes Bild der Scroll-Animation (3 Frames je Zeile, item.asm UpdateTextScroll).
import os, sys
from route_env import ROUTES
R04 = ROUTES + 'r04_menu_tour.txt'
DST = sys.argv[1]
HEAD = """\
# r12: Listen-Scrollen im Menue (PLAN Phase 7, "Fenster-HDMA und Cursor-Scrolling gegen die Referenz pruefen").
# Item-, Magie-, Waffen- und Shop-Verkaufsliste: Cursor an den Seitenrand, je Scrollschritt ein Dump in jedem Frame,
# danach Taste halten (Wiederholrate) ab- und aufwaerts. Beim Scrollen schreibt die CPU die BG1-VScroll-HDMA-Tabelle
# $7E:9849 nach dem VBlank um (item.asm UpdateTextScroll, 4 Pixel je Frame, 3 Frames je Zeile); compare_ppuw prueft
# die HDMA-Werte je Zeile, compare_dumps das Bild.
# Einstieg wie r04 bis zum Hauptmenue (gleiche Field-Zeit, sonst laufen eingefrorene Field-Zaehler wie $10D1/$10D2
# anders ueber). Inventar (96 Eintraege) und Terras Zauber (alle 54) per poke erst im offenen Menue.
# Jeder Schritt beginnt auf einem $CF-Stand (beide Seiten in derselben Phase, siehe r04), danach zaehlen Frames:
# `press <t> 1` haelt einen Frame und laesst einen los, die Dumps folgen im Abstand von einem Frame.
# Tags s_<liste><schritt>_<n>: it Item, mg Magie, eq Waffen, sh Shop; d/u ab/auf scrollen, hd/hu halten.
# Generated with tools/ff6/routes/r12_gen.py (see make_routes.py there).""".split("\n")

src = open(R04, newline="").read().replace("\r\n", "\n").split("\n")
cut = src.index("until 0026 == 05 300") + 1
out = HEAD + [l for l in src[:cut] if not l.startswith("#")]
out.append("wait 20")

def poke_block(addr, data, chunk=16):
    for i in range(0, len(data), chunk):
        out.append(f"poke {addr + i:04X} " + "".join(f"{b:02X}" for b in data[i:i + chunk]))

items = list(range(0x60)) + [0xFF] * (256 - 0x60)
qty = [(i % 99) + 1 for i in range(0x60)] + [0] * (256 - 0x60)
poke_block(0x1869, items)
poke_block(0x1969, qty)
poke_block(0x1A6E, [0xFF] * 54, chunk=18)          # Terra: alle 54 Zauber gelernt
out.append("poke 00CF 0000")

cf = 2
def at(n=None):
    global cf
    if n is not None:
        cf = n
    out.append(f"until16 00CF == {cf:04X} 600")

def step(btn, gap=8, sel=None):
    """Einzelschritt ohne Scrollen: auf $CF warten, 1 Frame druecken."""
    global cf
    at(); out.append(f"press {btn} 1")
    if sel is not None:
        out.append(f"until 004B == {sel:02X} 20")
    cf += gap

def frames(tag, btn, n=7, gap=12):
    """Schritt mit Dump in jedem folgenden Frame (Scroll-Animation)."""
    global cf
    at(); out.append(f"press {btn} 1")
    for k in range(n):
        if k:
            out.append("wait 1")
        out.append(f"dump {tag}_{k}")
    cf += gap

def hold(tag, btn, nframes, gap):
    """Wiederholrate: Taste halten, danach Dump (Cursor und Seite muessen gleich sein)."""
    global cf
    at(); out.append(f"press {btn} {nframes}")
    out.append(f"dump {tag}_0"); out.append("wait 4"); out.append(f"dump {tag}_1")
    cf += gap

def go(btn, state, settle, tag=None):
    """Menue wechseln: Taste, auf $26 warten, dann auf einen festen $CF-Stand (und Dump)."""
    global cf
    at(); out.append(f"press {btn} 2"); out.append(f"until 0026 == {state:02X} 300")
    cf += settle
    if tag:
        at(); out.append(f"dump {tag}")

def scroll_list(p, steps):
    """Cursor auf die unterste Zeile, zweimal abwaerts scrollen, Wiederholrate ab- und aufwaerts."""
    for _ in range(steps):
        step("down")
    out.append(f"# {p}: Scrollen abwaerts, jedes Bild")
    frames(f"{p}d1", "down")
    frames(f"{p}d2", "down")
    out.append(f"# {p}: Wiederholrate abwaerts (30 Frames halten)")
    hold(f"{p}hd", "down", 30, 60)
    out.append(f"# {p}: Cursor an den Seitenanfang, dann aufwaerts scrollen")
    for _ in range(steps):
        step("up")
    frames(f"{p}u1", "up")
    hold(f"{p}hu", "up", 20, 50)

# Item-Liste (10 Zeilen, 96 Eintraege)
at(); out.append("dump s_main")
go("a", 0x08, 48, "s_item")
scroll_list("s_it", 9)
go("b", 0x17, 16)
go("b", 0x05, 40, "s_main2")

# Skills -> Magie (2 Spalten, 8 Zeilen, 54 Zauber)
out.append("# Skills: Magie-Liste")
step("down", 9, sel=0x01)
go("a", 0x06, 11)
go("a", 0x0A, 41, "s_skills")
go("a", 0x1A, 22, "s_magic")
scroll_list("s_mg", 7)
go("b", 0x0A, 15)
go("b", 0x05, 41, "s_main3")

# Equip -> R-Hand: Waffenliste
out.append("# Equip: Waffenliste")
step("down", 9, sel=0x01)
step("down", 9, sel=0x02)
go("a", 0x06, 11)
go("a", 0x36, 41, "s_equip")
go("a", 0x55, 15)
go("a", 0x57, 23, "s_eqlist")
scroll_list("s_eq", 8)
go("b", 0x55, 15)
go("b", 0x36, 15)
go("b", 0x05, 41, "s_main4")

# Menue schliessen, Rueckkehr aufs Field (wie r04)
at(); out += ["press b 2", "wait 60", "until 0084 == 00 600", "wait 20", "until 0047 == 60 400",
              "poke 10D1 0000", "poke 053B 00", "wait 9"]

# Shop Figaro-Items (CA:67BA, wie r04), Verkaufsliste = Inventar
out.append("# Shop: Verkaufsliste")
out += ["poke 05F4 BA67CA", "poke 0594 0000CA", "poke 05C7 01", "poke 00E5 BA67CA0300",
        "until 0026 == 25 300", "wait 20", "poke 00CF 0000"]
cf = 2
at(); out.append("dump s_shop")
step("right", 9, sel=0x01)
go("a", 0x29, 22, "s_shsell")
scroll_list("s_sh", 9)
go("b", 0x25, 15, "s_shop2")
out.append("quit")

open(DST, "w", newline="\n").write("\n".join(out) + "\n")
print(DST, len(out), "Zeilen, Dumps", sum(1 for l in out if l.startswith("dump ")))
