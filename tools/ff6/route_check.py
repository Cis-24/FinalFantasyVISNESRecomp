#!/usr/bin/env python3
"""Check route scripts against the rules of both script parsers (part of regress.sh).

Usage: python tools/ff6/route_check.py <route.txt> [<route.txt> ...]

A route drives two parsers: the recomp host (`LoadScript` in
snesrecomp/runner/src/desktop/host_main.c) and the reference oracle (`load_script` in
snesrecomp/tools/snesref/frontend.cpp). They disagree on bad lines. The host skips many of
them without a message (a poke with an odd number of hex digits, a poke out of range, an
`until` with a bad operator prints one line and goes on, an unknown command or button prints
one line), so a run stays green while the route does less than it says. The oracle refuses
the whole script with exit code 6. This check accepts a line only when both parsers read it
the same way and neither drops a part of it:

  - every line, comment included, has at most 254 bytes before its line ending (the host
    reads lines with `fgets` into 256 bytes; a longer line is split and its rest is parsed
    as a command of its own),
  - the command is one of wait, press, poke, pokefor, forcepoke, reset, until, until16,
    dump, quit, in lower case (the host compares case-sensitively; `turbo`, `renderer` and
    `loadstate` do nothing on the oracle, `savestate` is unknown to it, and `p1:`/`p2:`
    buttons are host only),
  - numbers are decimal (`wait`, hold frames, timeout), addresses and values hex,
  - poke data has an even, nonzero number of hex digits and ends below $20000,
  - an `until` compares with == or != against a value that fits its width,
  - no operand is left over (both parsers ignore extra tokens without a message).

A route with a comment line `# host only: <reason>` has no reference run. It may also use
`savestate <slot>` and `loadstate <slot>`, with a slot from 0 to 15 (the host reads a missing
slot as 0 and cuts a larger one to four bits). A slot must be saved in the route before it is
loaded: every run starts without saved states, and the host goes on without a message when
there is nothing to load.

Output: one line `<file>:<line>: <reason>` per finding, then a summary.
Exit 0 when every file is clean, 1 on a finding, 2 when a file cannot be read.
"""
import re
import sys

MAX_LINE = 254
WRAM_END = 0x20000
BUTTONS = {"b", "y", "select", "start", "up", "down", "left", "right", "a", "x", "l", "r"}
DEC = re.compile(r"[0-9]+")
HEX = re.compile(r"[0-9A-Fa-f]{1,8}")
HEX_BYTES = re.compile(r"(?:[0-9A-Fa-f]{2})+")
HOST_ONLY = {"turbo", "renderer", "loadstate", "savestate"}
HOST_ONLY_MARK = re.compile(r"# host only: *\S")
STATE_SLOTS = 16
DUMP_TAG_MAX = 63  # the host reads the tag with %63s


def _operands(args, low, high):
    if len(args) < low:
        return "missing operand"
    if len(args) > high:
        return "extra operand '%s' (ignored by both parsers)" % args[high]
    return None


def _decimal(tok, what, minimum):
    if not DEC.fullmatch(tok):
        return "%s '%s' is not a decimal number" % (what, tok)
    if int(tok) < minimum:
        return "%s %s is below %d" % (what, tok, minimum)
    return None


def _address(tok):
    if not HEX.fullmatch(tok):
        return None, "address '%s' is not hex" % tok
    return int(tok, 16), None


def _buttons(tok):
    for part in re.split(r"[+,|]", tok):
        if not part:
            return "empty button in '%s'" % tok
        if re.fullmatch(r"p[12]:.*", part):
            return "button '%s': the p1:/p2: prefix is host only" % part
        if part not in BUTTONS:
            return "unknown button '%s'" % part
    return None


def _state_slot(args):
    err = _operands(args, 1, 1) or _decimal(args[0], "slot", 0)
    if not err and int(args[0]) >= STATE_SLOTS:
        return "slot %s is above %d" % (args[0], STATE_SLOTS - 1)
    return err


def check_command(cmd, args, host_only=False):
    """The reason this command line is not read the same way by both parsers, or None.

    host_only: the route has no reference run, and save states are allowed."""
    if host_only and cmd in ("savestate", "loadstate"):
        return _state_slot(args)
    if cmd in HOST_ONLY:
        return "'%s' has no effect on the reference oracle" % cmd
    if cmd == "wait":
        return _operands(args, 1, 1) or _decimal(args[0], "frame count", 0)
    if cmd == "press":
        err = _operands(args, 1, 2) or _buttons(args[0])
        if not err and len(args) == 2:
            err = _decimal(args[1], "hold", 1)
        return err
    if cmd in ("poke", "pokefor", "forcepoke"):
        need = 3 if cmd == "pokefor" else 2
        err = _operands(args, need, need)
        if err:
            return err
        addr, err = _address(args[0])
        if err:
            return err
        data = args[1]
        if not HEX_BYTES.fullmatch(data):
            if re.fullmatch(r"[0-9A-Fa-f]+", data):
                return "data '%s' has an odd number of hex digits" % data
            return "data '%s' is not hex" % data
        if addr + len(data) // 2 > WRAM_END:
            return "data at %X with %d bytes ends past $1FFFF" % (addr, len(data) // 2)
        if cmd == "pokefor":
            return _decimal(args[2], "frame count", 1)
        return None
    if cmd in ("until", "until16"):
        err = _operands(args, 3, 4)
        if err:
            return err
        addr, err = _address(args[0])
        if err:
            return err
        width = 2 if cmd == "until16" else 1
        if addr + width > WRAM_END:
            return "address %X ends past $1FFFF" % addr
        if args[1] not in ("==", "!="):
            return "operator '%s' is neither == nor !=" % args[1]
        if not HEX.fullmatch(args[2]):
            return "value '%s' is not hex" % args[2]
        if int(args[2], 16) > (0xFFFF if width == 2 else 0xFF):
            return "value %s does not fit %d bit" % (args[2], 8 * width)
        if len(args) == 4:
            return _decimal(args[3], "timeout", 0)
        return None
    if cmd == "dump":
        err = _operands(args, 1, 1)
        if err:
            return err
        if re.search(r"[/\\:]", args[0]):
            return "dump tag '%s' contains a path separator" % args[0]
        if len(args[0]) > DUMP_TAG_MAX:
            return "dump tag '%s' is longer than %d characters" % (args[0], DUMP_TAG_MAX)
        return None
    if cmd in ("quit", "reset"):
        return _operands(args, 0, 0)
    if cmd.lower() != cmd:
        return "command '%s' is not lower case (the host does not know it)" % cmd
    return "unknown command '%s'" % cmd


def check_text(text):
    """Findings (line number, reason) for the text of one route."""
    findings = []
    lines = text.splitlines()
    host_only = any(HOST_ONLY_MARK.match(line) for line in lines)
    saved = set()
    for n, raw in enumerate(lines, 1):
        if len(raw.encode("utf-8")) > MAX_LINE:
            findings.append((n, "line has %d bytes, more than %d (the host splits it)"
                             % (len(raw.encode("utf-8")), MAX_LINE)))
            continue
        tokens = raw.split("#", 1)[0].split()
        if not tokens:
            continue
        err = check_command(tokens[0], tokens[1:], host_only)
        if not err and tokens[0] == "savestate":
            saved.add(int(tokens[1]))
        elif not err and tokens[0] == "loadstate" and int(tokens[1]) not in saved:
            err = "slot %s is loaded before the route saves it" % tokens[1]
        if err:
            findings.append((n, err))
    return findings


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv else 2
    bad = 0
    for path in argv:
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as e:
            print("%s: cannot read: %s" % (path, e))
            return 2
        for n, reason in check_text(text):
            print("%s:%d: %s" % (path, n, reason))
            bad += 1
    print("route_check: %d file(s), %d finding(s)" % (len(argv), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
