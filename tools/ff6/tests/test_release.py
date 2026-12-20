"""Tests for the release path: release.yml (issues #14, #15 and #16), scripts/toolchain_pin.sh
(#14) and the default platform tag of scripts/package_release.sh (#39).

The workflow is checked as text, since it runs only on GitHub. The scripts run in a copy of the
repository layout with stand-ins for gh, uname, python3 and the framework's packager; no network,
build or framework is needed. The script tests need bash (MSYS2 or Git Bash) on PATH.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_authority_sh import find_bash

GR = Path(__file__).resolve().parents[3]
WORKFLOW = GR / ".github" / "workflows" / "release.yml"
PACKS = ("cmake-clang-v1-linux-x64.zip", "cmake-clang-v1-windows-x64.zip", "cmake-clang-v1-macos-universal.zip")


def run_scripts(text):
    """The run scripts of a workflow as (line number, script)."""
    lines = text.split("\n")
    found = []
    for i, line in enumerate(lines):
        m = re.match(r"( *(?:- )?)run:\s*(.*)$", line)
        if not m:
            continue
        body = [m.group(2)]
        if re.match(r"[|>]", m.group(2)):
            for after in lines[i + 1:]:
                if after.strip() and len(after) - len(after.lstrip()) <= len(m.group(1)):
                    break
                body.append(after)
        found.append((i + 1, "\n".join(body)))
    return found


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")

    def input_default(self, name):
        block = re.search(r"^      %s:\n((?:        .*\n)+)" % name, self.text, re.M).group(1)
        return re.search(r"^        default: (.*)$", block, re.M).group(1)

    def test_every_action_is_named_by_commit(self):
        uses = re.findall(r"^ *(?:- )?uses: (.*)$", self.text, re.M)
        self.assertGreaterEqual(len(uses), 8)
        for u in uses:
            self.assertRegex(u, r"^[\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")

    def test_the_framework_pins_are_checked_by_default(self):
        self.assertEqual(self.input_default("verify_pins"), "true")

    def test_the_toolchain_comes_from_the_preflight_job(self):
        self.assertNotIn("'latest'", self.text)
        key = re.search(r"^ *key: (cmake-clang-v1-.*)$", self.text, re.M).group(1)
        self.assertIn("needs.preflight.outputs.toolchain", key)
        self.assertIn("hashFiles('toolchain_pins.txt')", key)
        scripts = [s for _, s in run_scripts(self.text)]
        self.assertTrue(any("fetch_toolchain.sh" in s and '--tag "${TOOLCHAIN_TAG}"' in s for s in scripts))
        self.assertTrue(any("notes.md" in s and "${TOOLCHAIN_TAG}" in s for s in scripts))

    def test_a_second_run_does_not_cancel_the_first(self):
        self.assertEqual(re.findall(r"^ *cancel-in-progress: (.*)$", self.text, re.M), ["false"])

    def test_no_expression_is_pasted_into_a_script(self):
        scripts = run_scripts(self.text)
        self.assertEqual(len(scripts), len(re.findall(r"^ *(?:- )?run:", self.text, re.M)))
        self.assertGreaterEqual(len(scripts), 10)
        self.assertEqual([n for n, s in scripts if "${{" in s], [])

    def test_the_parser_sees_an_expression_in_a_script(self):
        text = ("      - name: a\n        run: |\n          set -e\n\n          echo ${{ inputs.x }}\n"
                "      - run: echo ${{ inputs.y }}\n      - name: b\n        env:\n          Z: ${{ inputs.z }}\n"
                "        run: echo $Z\n")
        self.assertEqual([n for n, s in run_scripts(text) if "${{" in s], [2, 6])


class ScriptCase(unittest.TestCase):
    """A copy of the layout with a space in its path and a directory of stand-ins first on PATH."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.gr = Path(tmp.name) / "g r"
        self.bin = Path(tmp.name) / "bin"
        (self.gr / "scripts").mkdir(parents=True)
        self.bin.mkdir()

    def stand_in(self, name, body):
        p = self.bin / name
        p.write_text("#!/usr/bin/env bash\n" + body, newline="\n")
        p.chmod(0o755)

    def run_script(self, name, *args, **env):
        shutil.copy(GR / "scripts" / name, self.gr / "scripts")
        base = {k: v for k, v in os.environ.items() if k not in ("PLATFORM", "BUILD_DIR", "GITHUB_OUTPUT")}
        base["PATH"] = str(self.bin) + os.pathsep + base["PATH"]
        r = subprocess.run([find_bash(), "scripts/" + name, *args], cwd=self.gr, capture_output=True, text=True,
                           env=dict(base, **env))
        return r.returncode, r.stdout + r.stderr


@unittest.skipUnless(find_bash(), "needs bash from MSYS2 or Git Bash")
class ToolchainPinTest(ScriptCase):
    def setUp(self):
        super().setUp()
        self.digests = {p: str(i) * 64 for i, p in enumerate(PACKS)}
        self.write_pins(self.digests)
        # gh: the digests of $FAKE_ASSETS for a release that exists, else its error.
        self.stand_in("gh", 'case "$2" in\n  */releases/tags/v1.0|*/releases/tags/v0.9) cat "$FAKE_ASSETS" ;;\n'
                            '  *) echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;\nesac\n')
        self.out = self.gr / "output.txt"

    def write_pins(self, digests):
        (self.gr / "toolchain_pins.txt").write_text(
            "# head\ntag=v1.0\n" + "".join("%s=%s\n" % d for d in digests.items()), newline="\n")

    def pin(self, *args, published=None):
        assets = self.gr / "assets.txt"
        published = self.digests if published is None else published
        assets.write_text("".join("%s=%s\n" % d for d in published.items()), newline="\n")
        self.out.write_text("")
        rc, text = self.run_script("toolchain_pin.sh", *args, FAKE_ASSETS=assets.as_posix(),
                                   GITHUB_OUTPUT=self.out.as_posix())
        return rc, text, self.out.read_text()

    def test_the_recorded_release_is_the_default(self):
        for args in ((), ("",), ("v1.0",)):
            rc, text, out = self.pin(*args)
            self.assertEqual((rc, out), (0, "tag=v1.0\n"), text)
            self.assertEqual(text.count(": ok ("), 3)

    def test_a_replaced_pack_stops_the_run(self):
        for pack in PACKS:
            rc, text, out = self.pin(published=dict(self.digests, **{pack: "f" * 64}))
            self.assertNotEqual(rc, 0)
            self.assertEqual(out, "")
            self.assertIn(pack + " of v1.0 is not the recorded file", text)

    def test_a_missing_pack_or_digest_stops_the_run(self):
        for published in ({p: d for p, d in self.digests.items() if p != PACKS[1]}, dict(self.digests, **{PACKS[1]: ""})):
            rc, text, out = self.pin(published=published)
            self.assertNotEqual(rc, 0)
            self.assertEqual(out, "")
            self.assertIn("publishes no digest for " + PACKS[1], text)

    def test_an_incomplete_pin_file_stops_the_run(self):
        self.write_pins({PACKS[0]: self.digests[PACKS[0]]})
        rc, text, out = self.pin()
        self.assertNotEqual(rc, 0)
        self.assertEqual(out, "")
        self.assertIn("records 1 packs, expected 3", text)

    def test_another_release_is_used_with_a_warning(self):
        rc, text, out = self.pin("v0.9", published={})
        self.assertEqual((rc, out), (0, "tag=v0.9\n"), text)
        self.assertIn("::warning::", text)

    def test_an_unknown_release_or_a_bad_tag_stops_the_run(self):
        for tag, message in (("latest", "cannot read release latest"), ('v1"; id; "', "is not a release tag")):
            rc, text, out = self.pin(tag)
            self.assertNotEqual(rc, 0)
            self.assertEqual(out, "")
            self.assertIn(message, text)

    def test_the_tracked_pin_file_is_complete(self):
        lines = [l for l in (GR / "toolchain_pins.txt").read_text().splitlines() if not l.startswith("#")]
        pins = dict(l.split("=", 1) for l in lines)
        self.assertRegex(pins.pop("tag"), r"^v\d+\.\d+\.\d+$")
        self.assertEqual(sorted(pins), sorted(PACKS))
        for digest in pins.values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")


@unittest.skipUnless(find_bash(), "needs bash from MSYS2 or Git Bash")
class PackageReleaseTest(ScriptCase):
    def setUp(self):
        super().setUp()
        ci = self.gr / "snesrecomp" / "tools" / "ci"
        ci.mkdir(parents=True)
        (ci / "stage_setup_host.sh").write_text(
            'while [ $# -gt 0 ]; do case "$1" in --artifact|--build-dir) echo "$1 $2"; shift ;; esac; shift; done\n',
            newline="\n")
        self.stand_in("python3", "echo x\n")
        self.stand_in("uname", 'case "$1" in -s) echo "$FAKE_OS" ;; -m) echo "$FAKE_ARCH" ;; esac\n')

    def package(self, system, arch, *args, **env):
        return self.run_script("package_release.sh", *args, FAKE_OS=system, FAKE_ARCH=arch, **env)

    def test_the_default_tag_is_one_the_framework_accepts(self):
        for system, arch, tag in (("Linux", "x86_64", "linux-x64"), ("Darwin", "arm64", "macos-arm64"),
                                  ("Darwin", "x86_64", "macos-x64"), ("MINGW64_NT-10.0-26300", "x86_64", "windows-x64"),
                                  ("UCRT64_NT-10.0-26300", "x86_64", "windows-x64"),
                                  ("MSYS_NT-10.0-26300-WOW64", "x86_64", "windows-x64")):
            rc, out = self.package(system, arch)
            self.assertEqual(rc, 0, out)
            self.assertEqual(out.splitlines(), ["--build-dir build", "--artifact " + tag])

    def test_a_given_tag_wins(self):
        self.assertIn("--artifact linux-x64", self.package("Plan9", "mips", "b", "linux-x64")[1])
        self.assertIn("--artifact macos-x64", self.package("Plan9", "mips", PLATFORM="macos-x64")[1])

    def test_an_unknown_host_stops_before_the_packager(self):
        rc, out = self.package("Linux", "riscv64")
        self.assertNotEqual(rc, 0)
        self.assertIn("no setup pack for this host (Linux-riscv64)", out)
        self.assertNotIn("--artifact", out)


if __name__ == "__main__":
    unittest.main()
