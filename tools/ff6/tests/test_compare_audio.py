"""compare_audio.py on made-up sound."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import compare_audio as ca

try:
    import numpy as np
except ImportError:
    np = None

RATE = 32040
FRAME = 32040 / 60.0988


def tune(seconds, seed=1, pitch=1.0):
    """Notes of an eighth of a second, a different one each time, so that only one offset fits."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    freq = np.repeat(rng.uniform(200, 3000, n // 4000 + 1), 4000)[:n] * pitch
    x = 6000 * np.sin(2 * np.pi * np.cumsum(freq) / RATE) + 500 * np.sin(2 * np.pi * 150 * t)
    return np.stack([x, 0.5 * x], axis=1)


@unittest.skipUnless(np is not None, "needs numpy")
class CompareAudioTest(unittest.TestCase):
    def compare(self, run, ref, run_frame=400, ref_frame=400, run_tag="a"):
        with tempfile.TemporaryDirectory() as tmp:
            for name, tag, frame in (("run", run_tag, run_frame), ("ref", "a", ref_frame)):
                os.mkdir(os.path.join(tmp, name))
                with open(os.path.join(tmp, name, tag + ".info.json"), "w") as f:
                    json.dump({"frame": frame}, f)
            if run is not None:
                run.astype("<i2").tofile(os.path.join(tmp, "run", "audio.s16"))
            with wave.open(os.path.join(tmp, "ref", "audio.wav"), "wb") as w:
                w.setnchannels(2)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes(ref.astype("<i2").tobytes())
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                rc = ca.main(["compare_audio.py", os.path.join(tmp, "run"), os.path.join(tmp, "ref")])
            return rc, out.getvalue()

    def test_equal_sound(self):
        rc, out = self.compare(tune(7), tune(7))
        self.assertEqual(rc, 0, out)
        self.assertIn("1 parts, 0 findings", out)

    def test_a_shifted_start_is_aligned(self):
        late = int(40 * FRAME) + 3
        x = tune(8)
        rc, out = self.compare(np.concatenate([np.zeros((late, 2)), x]), x)
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, rf"a +{late} ")

    def test_dumps_at_other_frames(self):
        x = tune(8)
        rc, out = self.compare(np.concatenate([np.zeros((int(20 * FRAME), 2)), x]), x, run_frame=420)
        self.assertEqual(rc, 0, out)

    def test_wrong_pitch_level_and_song(self):
        for run in (tune(7, pitch=1.06), 0.8 * tune(7), tune(7, seed=2)):
            rc, out = self.compare(run, tune(7))
            self.assertEqual(rc, 1, out)
            self.assertIn("DIFF", out)

    def test_a_gap_is_a_dropout(self):
        gap = tune(7)
        gap[120000:120000 + 3 * ca.WINDOW] = 0
        for run, ref in ((gap, tune(7)), (tune(7), gap)):
            rc, out = self.compare(run, ref)
            self.assertEqual(rc, 1, out)
            self.assertRegex(out, r" [1-9]  DIFF")

    def test_silence_on_both_sides_only(self):
        quiet = np.zeros((7 * RATE, 2))
        self.assertEqual(self.compare(quiet, quiet)[0], 0)
        self.assertEqual(self.compare(quiet, tune(7))[0], 1)
        self.assertEqual(self.compare(tune(7), quiet)[0], 1)

    def test_missing_sound_and_tags(self):
        self.assertEqual(self.compare(None, tune(7))[0], 2)
        rc, out = self.compare(tune(1), tune(7))
        self.assertEqual(rc, 1, out)
        self.assertIn("no sound recorded", out)
        rc, out = self.compare(tune(7), tune(7), run_tag="b")
        self.assertEqual(rc, 1, out)
        self.assertIn("dump tags differ: a b", out)

    def test_usage(self):
        for args in ([], ["a"], ["a", "b", "--frames"], ["a", "b", "--frames", "x"]):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ca.main(["compare_audio.py", *args]), 2)


if __name__ == "__main__":
    unittest.main()
