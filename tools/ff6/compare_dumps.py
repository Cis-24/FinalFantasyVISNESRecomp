#!/usr/bin/env python3
"""Vergleicht zwei Dump-Verzeichnisse (Referenz vs. Recomp) fuer ein Tag.

Aufruf: python tools/ff6/compare_dumps.py work/ref/r01 work/run/r01 title --route r01
        [--masks validation/masks.toml] [--fb-tol N] [--kinds vram,cgram,oam,fb]

Verglichen werden WRAM, VRAM, CGRAM, OAM und der Framebuffer (24-bit BMP, Kanalabweichung
> --fb-tol zaehlt). Maskierte Bereiche stehen mit Begruendung in validation/masks.toml.
Exit 1 bei unmaskierten Abweichungen.

--route names the route (r01 or r01_boot_title): a mask applies only to the routes and tags it names
(tools/ff6/mask_config.py, issue #10). Exit 2 on a malformed masks file or a mask that ends beyond the
dump it applies to (issue #20).

A file the reference has and the run lacks is a failure (a dump the runtime stopped writing
must not pass). A file the reference lacks is skipped. Every kind prints one line either way.

--kinds compares only the named kinds (the reference scope of a route, validation/reference.toml
and tools/ff6/ref_scope.py); the others print "not compared". A named kind the reference lacks is
then a failure: the scope promises that comparison.

Renderer-Rundung: Meldet die Referenz `fb_core_pixel_format = RGB565` (Stock-snes9x),
wird der Framebuffer im nativen 5-Bit-SNES-Farbraum verglichen (je Kanal >> 3). Die
8-Bit-Erweiterung des 6-Bit-Gruens weicht sonst um 1-2 Stufen von der des Recomp ab
(Nachweis 2026-10-29, docs/STATUS.md). --fb-8bit erzwingt den 8-Bit-Vergleich.

Gruen und Farbmathe: snes9x rechnet Halb-Addition in RGB565, also mit 6 Bit Gruen samt dem
erweiterten Bit (g5 >= 16 setzt es). Bei ungerader Summe liegt die Referenz dann eine Stufe ueber
dem 5-Bit-Ergebnis. Tags in [[fb_green]] (validation/masks.toml) dulden genau das: nur Gruen,
Referenz genau +1.

Gradient phase: tags in [[fb_step]] (validation/masks.toml, with channel, lines = [first, last] and tags)
tolerate a pixel in those lines whose named channel differs by exactly one 5-bit step while the other two
channels are equal: a fixed-colour HDMA gradient that the reference shows one step out of phase. Like
[[fb_green]] it applies only to the 5-bit comparison against an RGB565 reference.

CGRAM hat 15 Bit. Der Recomp speichert Bit 15 so, wie der Gast es schreibt, snes9x loescht es;
verglichen werden deshalb nur die 15 Bit.

Nur Standardbibliothek (kein PIL), laeuft also auch mit dem MINGW64-Python.
"""
import argparse, json, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mask_config  # noqa: E402
from mask_config import FB_W, MASKS, fail  # noqa: E402

ALL_KINDS = mask_config.FILES
CHANNELS = {"r": 0, "g": 1, "b": 2}


def fb_steps(cfg, route, tag):
    """[[fb_step]] entries for a dump as (channel index, first line, last line)."""
    return [(CHANNELS[e["channel"]], e["lines"][0], e["lines"][1])
            for e in mask_config.select(cfg["fb_step"], route, tag)]


def one_step(p, q, y, steps):
    """True when pixel p (line y) differs from q only by one step in a channel an fb_step entry names."""
    d = [abs(u - v) for u, v in zip(p, q)]
    return any(first <= y <= last and d[c] == 1 and sum(d) == 1 for c, first, last in steps)


def mask_ranges(masks, kind, route, tag):
    """(start, end) inklusiv aller Masken fuer Dateiart, Route und Dump-Tag.

    fb-Masken duerfen statt start/end ein Rechteck `rect = [x0, y0, x1, y1]` (inklusiv) angeben;
    es wird in einen Bereich je Bildzeile aufgeloest.
    """
    out = []
    for m in mask_config.select(masks, route, tag):
        if m["file"] != kind:
            continue
        if "rect" in m:
            x0, y0, x1, y1 = m["rect"]
            out += [(y * FB_W + x0, y * FB_W + x1) for y in range(y0, y1 + 1)]
        else:
            out.append((m["start"], m["end"]))
    return out


def read_bmp(path):
    """24-bit-BMP ohne Kompression -> (Breite, Hoehe, Pixel [(r, g, b)] zeilenweise von oben)."""
    data = open(path, "rb").read()
    if data[:2] != b"BM":
        sys.exit(f"compare_dumps: kein BMP: {path}")
    off = struct.unpack_from("<I", data, 10)[0]
    w, h, _, bpp, comp = struct.unpack_from("<iiHHI", data, 18)
    if bpp != 24 or comp != 0:
        sys.exit(f"compare_dumps: nur 24-bit-BMP ohne Kompression: {path} ({bpp} bit, comp {comp})")
    stride = (w * 3 + 3) & ~3
    rows = range(abs(h) - 1, -1, -1) if h > 0 else range(abs(h))
    px = []
    for r in rows:
        base = off + r * stride
        px.extend((data[base + 3 * x + 2], data[base + 3 * x + 1], data[base + 3 * x])
                  for x in range(w))
    return w, abs(h), px


def ranges(idx, gap=16):
    out = []
    for i in idx:
        if out and i - out[-1][1] <= gap:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref"); ap.add_argument("run"); ap.add_argument("tag")
    ap.add_argument("--route", required=True, help="route id or name: which masks apply")
    ap.add_argument("--masks", default=MASKS)
    ap.add_argument("--fb-tol", type=int, default=0)
    ap.add_argument("--fb-8bit", action="store_true")
    ap.add_argument("--kinds", help="compare only these kinds (comma separated), see the docstring")
    a = ap.parse_args()
    cfg = mask_config.load(a.masks)
    masks = cfg["mask"]
    bad = 0
    kinds = ALL_KINDS if a.kinds is None else tuple(k for k in a.kinds.split(",") if k)
    if not kinds or set(kinds) - set(ALL_KINDS):
        sys.exit(f"compare_dumps: --kinds takes one or more of {','.join(ALL_KINDS)}")

    cache = {}

    def masked(kind, i):
        if kind not in cache:
            cache[kind] = mask_ranges(masks, kind, a.route, a.tag)
        return any(s <= i <= e for s, e in cache[kind])

    def in_bounds(kind, size, unit):
        """Stops when a mask of this dump ends beyond it (issue #20): a mask that covers nothing
        it names is a typing error, not a tolerance."""
        for s, e in mask_ranges(masks, kind, a.route, a.tag):
            if e >= size:
                fail(f"compare_dumps: a {kind} mask of {a.route} {a.tag} ends at {e:#x}, beyond the "
                     f"dump ({size} {unit}), validation/masks.toml")

    def present(kind, pa, pb):
        """True when both sides have the file; prints the line and counts the failure otherwise."""
        nonlocal bad
        if kind not in kinds:
            print(f"{kind}: not compared (--kinds)")
            return False
        if not os.path.exists(pa):
            if a.kinds is not None:
                print(f"{kind}: missing in the reference, --kinds names it")
                bad += 1
                return False
            print(f"{kind}: skipped (not in the reference)")
            return False
        if not os.path.exists(pb):
            print(f"{kind}: missing in the run, the reference has {os.path.basename(pa)}")
            bad += 1
            return False
        return True

    for kind in ("wram", "vram", "cgram", "oam"):
        pa, pb = (os.path.join(d, f"{a.tag}.{kind}.bin") for d in (a.ref, a.run))
        if not present(kind, pa, pb):
            continue
        ra, rb = open(pa, "rb").read(), open(pb, "rb").read()
        n = min(len(ra), len(rb))
        in_bounds(kind, n, "bytes")
        if kind == "cgram":
            ra = bytes(v & 0x7f if i & 1 else v for i, v in enumerate(ra))
            rb = bytes(v & 0x7f if i & 1 else v for i, v in enumerate(rb))
        diff = [i for i in range(n) if ra[i] != rb[i] and not masked(kind, i)]
        print(f"{kind}: {len(diff)} Bytes unmaskiert abweichend" +
              ("" if len(ra) == len(rb) else f" (Laengen {len(ra)}/{len(rb)}!)"))
        if len(ra) != len(rb):
            bad += 1
        for s, e in ranges(diff)[:20]:
            print(f"   {s:#06x}-{e:#06x} ref={ra[s:e+1][:8].hex()} run={rb[s:e+1][:8].hex()}")
        bad += bool(diff)
    fa, fb = (os.path.join(d, f"{a.tag}.fb.bmp") for d in (a.ref, a.run))
    if present("fb", fa, fb):
        (wa, ha, pa_), (wb, hb, pb_) = read_bmp(fa), read_bmp(fb)
        if (wa, ha) != (wb, hb):
            print(f"fb: Groesse {(wa, ha)} != {(wb, hb)}"); bad += 1
        else:
            if wa != FB_W and mask_ranges(masks, "fb", a.route, a.tag):
                fail(f"compare_dumps: fb masks assume a width of {FB_W}, the dump of {a.tag} is {wa} wide")
            in_bounds("fb", wa * ha, "pixels")
            info = os.path.join(a.ref, f"{a.tag}.info.json")
            fmt = json.load(open(info)).get("fb_core_pixel_format") if os.path.exists(info) else None
            sh = 3 if fmt == "RGB565" and not a.fb_8bit else 0
            dp = [i for i, (p, q) in enumerate(zip(pa_, pb_))
                  if max(abs((u >> sh) - (v >> sh)) for u, v in zip(p, q)) > a.fb_tol
                  and not masked("fb", i)]
            green = 0
            if sh and mask_config.select(cfg["fb_green"], a.route, a.tag):
                def only_green(i):
                    (r0, g0, b0), (r1, g1, b1) = ((c >> sh for c in px) for px in (pa_[i], pb_[i]))
                    return r0 == r1 and b0 == b1 and g0 == g1 + 1
                keep = [i for i in dp if not only_green(i)]
                green = len(dp) - len(keep)
                dp = keep
            step = 0
            steps = fb_steps(cfg, a.route, a.tag) if sh else []
            if steps:
                keep = [i for i in dp if not one_step([c >> sh for c in pa_[i]], [c >> sh for c in pb_[i]],
                                                       i // wa, steps)]
                step = len(dp) - len(keep)
                dp = keep
            print(f"fb: {len(dp)} Pixel abweichend (Toleranz {a.fb_tol}, "
                  f"{'5-Bit, Ref RGB565' if sh else '8-Bit'})"
                  + (f", {green} geduldet (Gruen +1, Farbmathe)" if green else "")
                  + (f", {step} tolerated (one step, fb_step)" if step else ""))
            if dp:
                ys = [i // wa for i in dp]; xs = [i % wa for i in dp]
                print(f"   Bereich x {min(xs)}-{max(xs)}, y {min(ys)}-{max(ys)}")
            bad += bool(dp)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
