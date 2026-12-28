#!/usr/bin/env python3
"""Writes the song tour r48: after the entry as in r10 the event engine plays every song once with command $F0, then the
other ways the sound program (ff6 src/sound/sound_main.asm) changes a song. Each step is a short event script in WRAM.
Usage: python r48_gen.py <out.txt> [step ...]     a step: hex song number or a name of EXTRA; default: all"""
import sys

import route_env

SONGS = 0x55
# name -> (event script without its end, song that must be current afterwards)
EXTRA = {
    "sfxptrs": ("F006", 0x06),       # after the long song $54: the pointers of the sound effects come back (TfrGameSfxPtrs)
    "pause": ("F024", 0x24),         # the battle theme pauses the current song (CheckPauseSong, spc command $14)
    "resume": ("F006", 0x06),        # the paused song goes on (ResumeSong in the SPC program)
    "alt": ("F08D", 0x0D),           # alternative start position, pauses as well
    "fadein": ("F10E20", 0x0E),      # spc commands $10 and $81
    "fadeout": ("F220", 0x0E),       # $81 with volume 0, no transfer
    "previous": ("F320", 0x0D),      # fade in the previous song ($1309)
    "stop": ("F6F10000", 0xFF),      # $F1: no current song
    "afterstop": ("F001", 0x01),
    "quick": ("F63A0000", 0x0A),     # $30 to $3F: quick load
    "echo3": ("F6FC0300F00B", 0x0B),   # echo delay 3: more room for samples, all of them are sent again
    "echo5": ("F6FC0500F00C", 0x0C),   # back to the delay InitSound sets
}
HEAD = """# r48: every song and every way to change it (PLAN phase 10). Entry as in r10, then one event script in WRAM ($1FF7) per
# step, started as in r06. $1305: current song, set right before the last transfer; $E5: 0 once the script has ended.
# What a load leaves in the SPC RAM is compared with the ROM and with snes9x by tools/ff6/compare_spc.py.
# Written by tools/ff6/routes/r48_gen.py.
"""


def entry():
    """The commands of r10 from the start to the field, without its head."""
    with open(route_env.ROUTES + "r10_field_modes.txt", encoding="utf-8") as f:
        text = f.read()
    return text[text.index("until 0019"):text.index("# $45/$46")]


def step(name, script, song):
    code = script + "FE"
    return (f"poke 1FF7 {code}\npoke 05F4 F71F7E\npoke 0594 0000CA\npoke 05C7 01\npoke 00E5 F71F7E0300\n"
            f"until 1305 == {song:02X} 900\nuntil16 00E5 == 0000 900\nwait 8\ndump {name}\n")


def main(argv):
    want = argv[2:] or [f"{i:02x}" for i in range(SONGS)] + list(EXTRA)
    out = [HEAD, entry()]
    for w in want:
        if w in EXTRA:
            out.append(step(w, *EXTRA[w]))
        else:
            out.append(step(f"song{int(w, 16):02x}", f"F0{int(w, 16):02X}", int(w, 16)))
    out.append("quit\n")
    with open(argv[1], "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(out))


if __name__ == "__main__":
    main(sys.argv)
