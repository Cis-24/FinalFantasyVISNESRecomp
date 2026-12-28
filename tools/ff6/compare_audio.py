#!/usr/bin/env python3
"""Compares the sound of a run with snes9x (PLAN phase 10).

  python tools/ff6/compare_audio.py <run dir> <reference dir> [--frames N]

Both directories hold the dumps of one route and the raw output of the S-DSP, 16-bit stereo at its own rate of about
32040 Hz: audio.s16 of a run with FF6_AUDIO_DUMP (src/audio_dump.h), audio.wav of tools/ff6/reference/run_route.sh with
AUDIO=1. For every dump tag the N frames before the dump (default 280) are compared.

The two sides do not play the same samples: the SPC program starts a note up to four samples earlier or later, because its
timers run at another phase, and the runtime's DSP mixes a whole sample at once. A song also starts earlier or later before
its dump (docs/STATUS.md, "SPC upload and song change (12-28)"). So the parts are first aligned, at most ALIGN_FRAMES
apart, and then compared by level and by the energy in bands of 250 Hz over windows of 64 ms:

  level     difference of the total level in dB
  bands     median over the windows of the relative difference of the band energies
  dropouts  windows that are silent on one side and clearly heard on the other

Exit code 0: every part within the limits, 1: findings, 2: usage or missing data. Needs numpy."""
import json
import os
import sys
import wave

try:
    import numpy as np
except ImportError:
    np = None

WINDOW = 2048
BANDS = 64
ALIGN_FRAMES = 64
MAX_LEVEL_DB = 1.0
MAX_BANDS = 0.30
SILENT = 0.001      # share of the part's mean window energy below which a window is silent
HEARD = 10          # times that share: clearly heard
QUIET_RMS = 4.0     # a part below this level on both sides is silence


def load_run(path):
    return np.fromfile(path, "<i2").reshape(-1, 2).astype(np.float64)


def load_ref(path):
    with wave.open(path, "rb") as f:
        if f.getnchannels() != 2 or f.getsampwidth() != 2:
            raise ValueError(f"{path}: not 16-bit stereo")
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2).astype(np.float64)


def frames_of(folder):
    """tag -> frame of every dump"""
    out = {}
    for name in os.listdir(folder):
        if name.endswith(".info.json"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                out[name[:-len(".info.json")]] = json.load(f)["frame"]
    return out


def best_offset(a, b, reach):
    """d, for which b[i + d] fits a[i] best, |d| <= reach (cross-correlation of the mono sums)"""
    a, b = a.sum(axis=1), b.sum(axis=1)
    size = 1 << (len(a) + len(b)).bit_length()
    c = np.fft.irfft(np.conj(np.fft.rfft(a, size)) * np.fft.rfft(b, size), size)
    c = np.concatenate([c[-reach:], c[:reach + 1]])
    return int(np.argmax(c)) - reach


def band_energy(x):
    n = len(x) // WINDOW
    s = np.abs(np.fft.rfft(x[:n * WINDOW].reshape(n, WINDOW, 2) * np.hanning(WINDOW)[:, None], axis=1))[:, :WINDOW // 2]
    return (s.reshape(n, BANDS, -1, 2) ** 2).sum(axis=2)


def compare_part(run, ref, reach):
    """Compares two parts of about equal length; returns level (dB), bands, dropouts, offset."""
    d = best_offset(ref, run, reach)
    a, b = (ref, run[d:]) if d >= 0 else (ref[-d:], run)
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    ra, rb = np.sqrt((a ** 2).mean()), np.sqrt((b ** 2).mean())
    if ra < QUIET_RMS and rb < QUIET_RMS:
        return 0.0, 0.0, 0, d
    level = 20 * np.log10(max(rb, 1e-3) / max(ra, 1e-3))
    ea, eb = band_energy(a), band_energy(b)
    pa, pb = ea.sum(axis=(1, 2)), eb.sum(axis=(1, 2))
    floor = max(pa.mean(), pb.mean()) * SILENT
    # Silent on one side, clearly heard on the other. The window before and after must be heard there too: at the edge of a
    # rest a few samples decide.
    drop = 0
    for mine, other in ((pa, pb), (pb, pa)):
        for i in np.flatnonzero((mine < floor) & (other > HEARD * floor)):
            drop += bool((other[max(0, i - 1):i + 2] > floor).all())
    err = np.sqrt(((np.sqrt(ea) - np.sqrt(eb)) ** 2).sum(axis=(1, 2)) / np.maximum(pa, floor))
    return float(level), float(np.median(err)), drop, d


def check(run_dir, ref_dir, frames):
    run, ref = load_run(os.path.join(run_dir, "audio.s16")), load_ref(os.path.join(ref_dir, "audio.wav"))
    fr, ff = frames_of(run_dir), frames_of(ref_dir)
    tags = sorted(set(fr) & set(ff), key=lambda t: ff[t])
    bad = 0 if set(fr) == set(ff) else 1
    if bad:
        print("dump tags differ: " + " ".join(sorted(set(fr) ^ set(ff))))
    rate = 32040 / 60.0988
    worst = [0.0, 0.0]
    print(f"{'part':12} {'offset':>6} {'level dB':>8} {'bands':>6} {'dropouts':>8}")
    for t in tags:
        parts = []
        for data, f in ((run, fr[t]), (ref, ff[t])):
            end = int(f * rate)
            if end > len(data) + rate * ALIGN_FRAMES or f < frames:
                parts = None
                break
            parts.append(data[int((f - frames) * rate):end])
        if not parts:
            print(f"{t:12} no sound recorded at this frame")
            bad += 1
            continue
        level, bands, drop, d = compare_part(*parts, int(ALIGN_FRAMES * rate))
        fail = abs(level) > MAX_LEVEL_DB or bands > MAX_BANDS or drop > 0
        bad += fail
        worst = [max(worst[0], abs(level)), max(worst[1], bands)]
        print(f"{t:12} {d:6} {level:+8.2f} {bands:6.3f} {drop:8}{'  DIFF' if fail else ''}")
    if not tags:
        print("no dump in common")
        bad += 1
    print(f"{len(tags)} parts, {bad} findings, level at most {worst[0]:.2f} dB, bands at most {worst[1]:.3f} apart")
    return 1 if bad else 0


def main(argv):
    args, frames = argv[1:], 280
    if "--frames" in args:
        i = args.index("--frames")
        if i + 1 >= len(args) or not args[i + 1].isdigit() or int(args[i + 1]) < 16:
            print("--frames needs a number of at least 16", file=sys.stderr)
            return 2
        frames = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    if np is None:
        print("compare_audio.py needs numpy", file=sys.stderr)
        return 2
    try:
        return check(args[0], args[1], frames)
    except (OSError, ValueError, wave.Error) as e:
        print(f"compare_audio.py: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
