"""Tests for authority.sh: how the pipeline treats the exporter's exit code and report.

authority.sh runs in a copy of the workspace layout where the exporter, the framework
tools and authority_report.py are stand-ins; no ROM, ff6 build or framework is needed.
Needs bash (MSYS2 or Git Bash) on PATH.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]

# Stand-in for every Python script authority.sh calls; it acts by its own file name.
STUB = """import os, sys
name = os.path.basename(sys.argv[0])
args = sys.argv[1:]
def opt(n):
    return args[args.index(n) + 1]
with open(os.environ["FAKE_CALLS"], "a") as f:
    f.write(name + "\\n")
if name == "export_ca65_authority.py":
    mode = os.environ.get("FAKE_EXPORT", "ok")
    open(opt("--out-authority"), "w").write("{}")
    if mode == "crash":                       # traceback after the authority, before the report
        raise KeyError("emit")
    open(opt("--out-symbols"), "w").write("# import\\n")
    if mode != "noreport":
        open(opt("--out-report"), "w").write("fresh report\\n")
    sys.exit(int(os.environ.get("FAKE_EXPORT_RC", "0")))
elif name == "audit_disassembly.py":
    open(opt("--report"), "w").write("{}")
elif name == "disassembly_layout.py":
    if os.environ.get("FAKE_LAYOUT") == "crash":
        raise KeyError("schema")
    open(opt("--out"), "w").write(os.environ.get("FAKE_LAYOUT", '{"entries": [1], "provenance": 1}'))
elif name == "authority_report.py":
    print(open(opt("--export")).read(), end="")
"""


def find_bash():
    bash = shutil.which("bash")
    # C:\\Windows\\System32\\bash.exe is WSL, which does not see this layout.
    if not bash or "system32" in bash.lower():
        return None
    return bash


@unittest.skipUnless(find_bash(), "needs bash from MSYS2 or Git Bash")
class AuthorityShTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name)
        self.gr = self.ws / "gr"
        ff6 = self.gr / "tools" / "ff6"
        snes = self.gr / "snesrecomp" / "tools"
        rom = self.ws / "ff6" / "build" / "en" / "rom"
        for d in (ff6, snes, rom):
            d.mkdir(parents=True)
        for f in ("authority.sh", "layout_update.py"):
            shutil.copy(TOOLS / f, ff6 / f)
        self.layout = self.gr / "recomp" / "disassembly-layout.json"
        self.layout.parent.mkdir()
        self.layout.write_text('{"entries": [1], "provenance": 0}')
        for p in (ff6 / "export_ca65_authority.py", ff6 / "authority_report.py",
                  snes / "ingest_disassembly_authority.py", snes / "v2_emit.py", snes / "audit_disassembly.py",
                  snes / "disassembly_layout.py"):
            p.write_text(STUB)
        for p in (rom / "ff6-en.dbg", rom / "ff6-en.sfc", self.ws / "rom.sfc"):
            p.write_bytes(b"")
        self.report = self.ws / "work" / "authority" / "export_report.txt"
        self.report.parent.mkdir(parents=True)
        self.report.write_text("stale report\n")
        self.calls = self.ws / "calls.txt"

    def tearDown(self):
        self._tmp.cleanup()

    def run_pipeline(self, **fake):
        env = dict(os.environ, FAKE_CALLS=str(self.calls), SNESRECOMP_ROM="../rom.sfc",
                   FF6_WORK=str(self.ws / "work"),
                   PYTHON=sys.executable.replace("\\", "/"))
        env.update((k, str(v)) for k, v in fake.items())
        r = subprocess.run([find_bash(), "tools/ff6/authority.sh"], cwd=self.gr, env=env,
                           capture_output=True, text=True)
        calls = self.calls.read_text().splitlines() if self.calls.exists() else []
        return r.returncode, r.stdout + r.stderr, calls

    def test_clean_export_runs_through(self):
        rc, out, calls = self.run_pipeline()
        self.assertEqual(rc, 0, out)
        self.assertIn("fresh report", out)
        self.assertEqual(calls[-1], "authority_report.py", calls)

    def test_the_default_work_directory_is_in_the_repository(self):
        rc, out, _ = self.run_pipeline(FF6_WORK="")
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.gr / "work" / "authority" / "audit.json").exists(), out)
        self.assertEqual(self.report.read_text(), "stale report\n")      # FF6_WORK's, not touched

    def test_the_layout_is_replaced_only_when_its_content_changes(self):
        rc, out, _ = self.run_pipeline()
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(self.layout.read_text())["provenance"], 0)
        self.assertIn("disassembly-layout.json unchanged", out)
        rc, out, _ = self.run_pipeline(FAKE_LAYOUT='{"entries": [2], "provenance": 1}')
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(self.layout.read_text()), {"entries": [2], "provenance": 1})
        self.assertIn("rewritten, changed: entries", out)

    def test_a_failing_layout_step_leaves_the_tracked_file(self):
        before = self.layout.read_text()
        for fake in ("crash", "{"):
            self.assertNotEqual(self.run_pipeline(FAKE_LAYOUT=fake)[0], 0)
            self.assertEqual(self.layout.read_text(), before)

    def test_conflicts_run_through(self):
        # Conflicts are findings for the report, not a failure of the pipeline.
        rc, out, _ = self.run_pipeline(FAKE_EXPORT_RC=3)
        self.assertEqual(rc, 0, out)
        self.assertIn("fresh report", out)

    def test_crash_stops_the_pipeline(self):
        rc, out, calls = self.run_pipeline(FAKE_EXPORT="crash")
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("stale report", out)
        self.assertEqual(calls, ["export_ca65_authority.py"])

    def test_unexpected_exit_code_stops_the_pipeline(self):
        for code in (1, 2):
            self.calls.unlink(missing_ok=True)
            rc, out, calls = self.run_pipeline(FAKE_EXPORT_RC=code)
            self.assertNotEqual(rc, 0, out)
            self.assertEqual(calls, ["export_ca65_authority.py"], code)

    def test_missing_report_stops_the_pipeline(self):
        # The old report must not stand in for a run that wrote none.
        rc, out, calls = self.run_pipeline(FAKE_EXPORT="noreport")
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("stale report", out)
        self.assertEqual(calls, ["export_ca65_authority.py"])


if __name__ == "__main__":
    unittest.main()
