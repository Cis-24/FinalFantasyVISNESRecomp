#!/usr/bin/env python3
"""Writes the sound route r49: songs as in r48 (r48_gen.py), each played for PLAY frames before its dump, so that
tools/ff6/compare_audio.py can compare what is heard with snes9x.
Usage: python r49_gen.py <out.txt> [step ...]     steps as in r48_gen.py; default: STEPS"""
import sys

import r48_gen

PLAY = 300
# Opening 1 to 3, Terra, Narshe, waterfall (noise, pitch modulation), Phantom Train (both), battle, aria, $3F (noise and
# pitch modulation without echo), overture 1, $49 (noise, pitch modulation), $4F (pitch modulation), quick load, echo delays.
STEPS = "02 03 04 06 17 1e 20 24 27 3f 41 49 4f quick echo3 echo5".split()
HEAD = f"""# r49: what is heard (PLAN phase 10). Songs started as in r48 by event scripts in WRAM, each played for {PLAY} frames.
# The output of the S-DSP before every dump is compared with snes9x by tools/ff6/compare_audio.py.
# Written by tools/ff6/routes/r49_gen.py.
"""


def main(argv):
    r48_gen.main([argv[0], argv[1], *(argv[2:] or STEPS)])
    with open(argv[1], encoding="utf-8") as f:
        text = f.read()
    text = text.replace(r48_gen.HEAD, HEAD, 1).replace("\nwait 8\ndump ", f"\nwait {PLAY}\ndump ")
    with open(argv[1], "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


if __name__ == "__main__":
    main(sys.argv)
