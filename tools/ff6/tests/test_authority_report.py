"""Test for authority_report.py: it prints the whole summary of the export report."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "authority_report.py"


class AuthorityReportTest(unittest.TestCase):
    def test_the_summary_ends_at_the_blank_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            summary = [f"line {i}" for i in range(12)]
            (d / "export.txt").write_text("\n".join([*summary, "", "dropped: detail"]) + "\n")
            (d / "audit.json").write_text("{}")
            (d / "manifest.json").write_text(json.dumps({"nodes": {"a": {"disposition": "aot_eligible"}}}))
            r = subprocess.run([sys.executable, "-I", str(TOOL), "--export", str(d / "export.txt"),
                                "--audit", str(d / "audit.json"), "--manifest", str(d / "manifest.json"),
                                "--baseline", str(d / "manifest.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[:15], ["-- export --", *summary, "", "-- audit --"])
        self.assertNotIn("detail", r.stdout)


if __name__ == "__main__":
    unittest.main()
