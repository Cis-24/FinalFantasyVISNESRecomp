"""Tests for tools/regen.sh: it merges the hand entries into recomp/symbols.toml (issue #8) and
passes the coverage captures on the command line, so the tracked recipe stays as it is.

regen.sh runs in a copy of the repository layout with the real symbols_sync.py and stand-ins
for the framework's scripts; no ROM or framework is needed. Needs bash (MSYS2 or Git Bash) on PATH.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_authority_sh import find_bash

# Stand-in for snesrecomp_cli.py: `generate` keeps the symbols.toml and the arguments it was given.
CLI = """import os, shutil, sys
cmd = sys.argv[1]
if cmd == "resolve-rom":
    if os.environ.get("FAKE_NO_ROM"):
        sys.exit(1)
    print("rom.sfc")
elif cmd == "generate":
    shutil.copy("recomp/symbols.toml", "seen.toml")
    open("seen.args", "w").write("\\n".join(sys.argv[2:]))
"""
ENTRY = '[[func]]\nname = "%s"\naddr = "%s"\nbank = 0xc0\nemit = %s\n'


@unittest.skipUnless(find_bash(), "needs bash from MSYS2 or Git Bash")
class RegenShTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.gr = Path(tmp.name) / "g r"
        for d in ("tools/ff6", "recomp", "snesrecomp/tools"):
            (self.gr / d).mkdir(parents=True)
        shutil.copy(TOOLS.parent / "regen.sh", self.gr / "tools")
        shutil.copy(TOOLS / "symbols_sync.py", self.gr / "tools" / "ff6")
        (self.gr / "snesrecomp" / "snesrecomp_cli.py").write_text(CLI)
        (self.gr / "snesrecomp" / "tools" / "rom_identity.py").write_text("print('0')\n")
        self.ovr = self.gr / "tools" / "ff6" / "symbols_overrides.toml"
        self.symbols = self.gr / "recomp" / "symbols.toml"
        self.seen = self.gr / "seen.toml"
        (self.gr / "tools" / "ff6" / "symbols_import.toml").write_text(ENTRY % ("Alpha", "1000", "false"))
        self.ovr.write_text("")
        self.symbols.write_text("# head\n\n" + ENTRY % ("Alpha", "1000", "false"), newline="\n")

    def regen(self, **env):
        r = subprocess.run([find_bash(), "tools/regen.sh"], cwd=self.gr, capture_output=True, text=True,
                           env=dict(os.environ, PYTHON=sys.executable.replace("\\", "/"), SNESRECOMP_ROOT="snesrecomp",
                                    **env))
        return r.returncode, r.stdout + r.stderr

    def test_an_edited_override_reaches_the_generator(self):
        self.ovr.write_text(ENTRY % ("Alpha", "1000", "true"))
        rc, out = self.regen()
        self.assertEqual(rc, 0, out)
        self.assertEqual([f["emit"] for f in tomllib.loads(self.seen.read_text())["func"]], [True])
        self.assertIn("symbols.toml updated", out)

    def test_nothing_is_rewritten_when_in_sync(self):
        before = self.symbols.read_bytes()
        rc, out = self.regen()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.symbols.read_bytes(), before)
        self.assertIn("symbols.toml unchanged", out)

    def test_a_broken_override_file_stops_before_generating(self):
        self.ovr.write_text("[[func]\n")
        self.assertNotEqual(self.regen()[0], 0)
        self.assertFalse(self.seen.exists())

    def test_captures_go_on_the_command_line_and_leave_the_recipe(self):
        recipe = self.gr / "recomp" / "generate.toml"
        recipe.write_bytes(b"schema = 1\n")
        self.assertEqual(self.regen()[0], 0)
        self.assertNotIn("--profile-manifest", (self.gr / "seen.args").read_text())
        (self.gr / "recomp" / "coverage").mkdir()
        for name in ("a b.json", "r01.json"):
            (self.gr / "recomp" / "coverage" / name).write_text("{}")
        rc, out = self.regen()
        self.assertEqual(rc, 0, out)
        args = (self.gr / "seen.args").read_text().splitlines()
        self.assertEqual([args[i + 1] for i, a in enumerate(args) if a == "--profile-manifest"],
                         ["recomp/coverage/a b.json", "recomp/coverage/r01.json"])
        self.assertEqual(recipe.read_bytes(), b"schema = 1\n")

    def test_without_a_rom_the_tracked_file_stays(self):
        self.ovr.write_text(ENTRY % ("Alpha", "1000", "true"))
        before = self.symbols.read_bytes()
        self.assertNotEqual(self.regen(FAKE_NO_ROM="1")[0], 0)
        self.assertEqual(self.symbols.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
