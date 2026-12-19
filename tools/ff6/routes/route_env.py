"""Paths and ROM lookups shared by the route generators (see make_routes.py)."""
import functools
import os

HERE = os.path.dirname(os.path.abspath(__file__)) + "/"
GR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ROUTES = os.path.join(GR, "validation", "routes") + "/"
ROM = os.path.abspath(os.environ.get("SNESRECOMP_ROM")
                      or os.path.join(os.path.dirname(GR), "rom", "Final Fantasy III (USA).sfc"))


@functools.cache
def rom():
    with open(ROM, "rb") as f:
        return f.read()


def formation(battle):
    """(flags, [six monster ids]) of a battle from BattleMonsters ($CF6200, 15 bytes each);
    an empty slot has id $1FF."""
    data = rom()
    o = 0x0F6200 + 15 * battle + len(data) % 0x8000
    ids = [data[o + 2 + j] | ((data[o + 14] >> j & 1) << 8) for j in range(6)]
    return data[o] | data[o + 1] << 8, ids
