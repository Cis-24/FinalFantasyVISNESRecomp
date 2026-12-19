# Writes the route for list scrolling in the menu (PLAN phase 7, item on window HDMA and cursor scrolling).
#
#   python tools/ff6/routes/r12_gen.py <out.txt>
#
# Entry as in r04 until the main menu opens (same field time, otherwise frozen field counters such as
# $10D1/$10D2 wrap differently). Full inventory and all spells for Terra by poke once the menu is open.
# Every step starts at a $CF value (both sides in the same phase), then frames count:
# `press <t> 1` holds for one frame and releases for one, every dump after that lies one frame further.
# So the comparison sees every picture of the scroll animation (3 frames per row, item.asm UpdateTextScroll).
import os, sys
from route_env import ROUTES
R04 = ROUTES + 'r04_menu_tour.txt'
DST = sys.argv[1]
HEAD = """\
# r12: list scrolling in the menu (PLAN phase 7, check window HDMA and cursor scrolling against the reference).
# Item, magic, weapon and shop sell list: cursor to the edge of the page, a dump in every frame of a scroll step,
# then hold the key (repeat rate) down and up. While scrolling, the CPU rewrites the BG1 VScroll HDMA table
# $7E:9849 after the VBlank (item.asm UpdateTextScroll, 4 pixels per frame, 3 frames per row); compare_ppuw checks
# the HDMA values per line, compare_dumps the picture.
# Entry as in r04 up to the main menu (same field time, otherwise frozen field counters such as $10D1/$10D2
# wrap differently). Inventory (96 entries) and Terra's spells (all 54) by poke once the menu is open.
# Every step starts at a $CF value (both sides in the same phase, see r04), then frames count:
# `press <t> 1` holds for one frame and releases for one, the dumps follow one frame apart.
# Tags s_<list><step>_<n>: it item, mg magic, eq weapons, sh shop; d/u scroll down/up, hd/hu hold.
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
poke_block(0x1A6E, [0xFF] * 54, chunk=18)          # Terra: all 54 spells learned
out.append("poke 00CF 0000")

cf = 2
def at(n=None):
    global cf
    if n is not None:
        cf = n
    out.append(f"until16 00CF == {cf:04X} 600")

def step(btn, gap=8, sel=None):
    """One step without scrolling: wait for $CF, press for 1 frame."""
    global cf
    at(); out.append(f"press {btn} 1")
    if sel is not None:
        out.append(f"until 004B == {sel:02X} 20")
    cf += gap

def frames(tag, btn, n=7, gap=12):
    """A step with a dump in every following frame (scroll animation)."""
    global cf
    at(); out.append(f"press {btn} 1")
    for k in range(n):
        if k:
            out.append("wait 1")
        out.append(f"dump {tag}_{k}")
    cf += gap

def hold(tag, btn, nframes, gap):
    """Repeat rate: hold the key, then a dump (cursor and page must be equal)."""
    global cf
    at(); out.append(f"press {btn} {nframes}")
    out.append(f"dump {tag}_0"); out.append("wait 4"); out.append(f"dump {tag}_1")
    cf += gap

def go(btn, state, settle, tag=None):
    """Change the menu: key, wait for $26, then for a fixed $CF value (and a dump)."""
    global cf
    at(); out.append(f"press {btn} 2"); out.append(f"until 0026 == {state:02X} 300")
    cf += settle
    if tag:
        at(); out.append(f"dump {tag}")

def scroll_list(p, steps):
    """Cursor to the last row, scroll down twice, repeat rate down and up."""
    for _ in range(steps):
        step("down")
    out.append(f"# {p}: scroll down, every frame")
    frames(f"{p}d1", "down")
    frames(f"{p}d2", "down")
    out.append(f"# {p}: repeat rate down (hold for 30 frames)")
    hold(f"{p}hd", "down", 30, 60)
    out.append(f"# {p}: cursor to the top of the page, then scroll up")
    for _ in range(steps):
        step("up")
    frames(f"{p}u1", "up")
    hold(f"{p}hu", "up", 20, 50)

# Item list (10 rows, 96 entries)
at(); out.append("dump s_main")
go("a", 0x08, 48, "s_item")
scroll_list("s_it", 9)
go("b", 0x17, 16)
go("b", 0x05, 40, "s_main2")

# Skills -> magic (2 columns, 8 rows, 54 spells)
out.append("# Skills: magic list")
step("down", 9, sel=0x01)
go("a", 0x06, 11)
go("a", 0x0A, 41, "s_skills")
go("a", 0x1A, 22, "s_magic")
scroll_list("s_mg", 7)
go("b", 0x0A, 15)
go("b", 0x05, 41, "s_main3")

# Equip -> R-Hand: weapon list
out.append("# Equip: weapon list")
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

# Close the menu, return to the field (as in r04)
at(); out += ["press b 2", "wait 60", "until 0084 == 00 600", "wait 20", "until 0047 == 60 400",
              "poke 10D1 0000", "poke 053B 00", "wait 9"]

# Shop, Figaro items (CA:67BA, as in r04), sell list = inventory
out.append("# Shop: sell list")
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
print(DST, len(out), "lines, dumps", sum(1 for l in out if l.startswith("dump ")))
