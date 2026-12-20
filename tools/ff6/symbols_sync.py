#!/usr/bin/env python3
"""recomp/symbols.toml = head (everything before the first [[func]]) + symbols_import.toml
+ symbols_overrides.toml (overrides win by bank+addr).

Usage: python tools/ff6/symbols_sync.py   (tools/regen.sh runs it before it generates)
An entry edited in symbols.toml itself is lost here; hand entries belong in the overrides.
Every override key (emit, entry_m, entry_x, note, ...) is taken over.

Names in C_CLASH get the suffix `_ff6` in symbols.toml: for each emitted function the codegen
writes an alias `void <name>(CpuState *)`, and linked libraries export these names as well
(kernel32 CreateThread, gdi32 GetTextColor, user32 SetCursorPos; `nm` over the libraries of the
link line, 2026-11-03). promote_misses.py reads the names from symbols.toml, so the new name also
lands in the generated block; the import and the overrides by hand keep the disassembly's name.
"""
import os, tomllib

C_CLASH = {"CreateThread", "GetTextColor", "SetCursorPos"}

GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(GR, "recomp", "symbols.toml")
IMP = os.path.join(GR, "tools", "ff6", "symbols_import.toml")
OVR = os.path.join(GR, "tools", "ff6", "symbols_overrides.toml")


def funcs(path):
    with open(path, "rb") as f:
        return tomllib.load(f).get("func", [])


def fmt(v):
    return "true" if v is True else "false" if v is False else str(v) if isinstance(v, int) \
        else '"%s"' % str(v).replace("\\", "\\\\").replace('"', '\\"')


def main():
    head = open(OUT, encoding="utf-8").read()
    head = head[:head.index("\n[[func]]\nname")].rstrip() + "\n"
    merged = {(f["bank"], f["addr"].lower()): f for f in funcs(IMP)}
    for o in funcs(OVR):
        k = (o["bank"], o["addr"].lower())
        merged[k] = {**merged.get(k, {}), **o}
    out = [head]
    for k in sorted(merged):
        f = merged[k]
        name = f["name"] + "_ff6" if f["name"] in C_CLASH else f["name"]
        lines = ["[[func]]", f'name = "{name}"', f'addr = "{k[1]}"', f"bank = 0x{k[0]:02x}"]
        for key, v in f.items():
            if key not in ("name", "addr", "bank"):
                lines.append(f"{key} = {fmt(v)}")
        out.append("\n".join(lines) + "\n")
    new = "\n".join(out)
    if new != open(OUT, encoding="utf-8").read():
        open(OUT, "w", encoding="utf-8", newline="\n").write(new)
        print(f"symbols.toml updated ({len(merged)} functions)")
    else:
        print(f"symbols.toml unchanged ({len(merged)} functions)")


if __name__ == "__main__":
    main()
