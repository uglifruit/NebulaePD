#!/usr/bin/env python3
"""How well SpecSnap snaps real and polyphonic material (the owner, 2026-11-28: "works on monophonic sound;
programme material is far less effective").

  python tools/sc_snap_material.py [workdir] [--files DIR]

Score: in a fine spectrogram (16384-point Hann, hop 4096) of the output, the share of partial energy (peaks within
40 dB of each frame's loudest, 80 Hz - 4 kHz) that lies within +-10 cents of a target note. 1.0 = everything on a
note. The input's own score is the baseline.
Material: synthetic (one harmonic note, then a mix: a bass, a chord, a melody, noise) and, with --files, WAVs such as
the stick's factory samples. Two tasks that don't depend on the material's key:
  minor  in-tune C major material to C minor (E and B must move down a semitone)
  grid   in-tune material to a grid a quarter-tone off (chromatic, tune +50 cents: every partial must move 50 c)
Each runs with the engine's defaults and with variations (harmonic lock off, wider tonality, ...), via the native
build's snapfile (tools/specsnap_build.sh).
"""
import glob
import os
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sc_snap_tests as st  # noqa: E402

SNAPFILE = "/home/andy/specsnap/build-native/snapfile"
MAJOR, MINOR, CHROM = 2741, 1453, 4095


def harmonic_tone(f0, frames, sr, nh=10, amp=0.15, phase=0.0, vib=0.0):
    t = np.arange(frames) / sr
    x = np.zeros(frames)
    f = f0 * (1 + vib * np.sin(2 * np.pi * 5.0 * t))
    ph = np.cumsum(2 * np.pi * f / sr)
    for h in range(1, nh + 1):
        if f0 * h < sr / 2.2:
            x += amp / h * np.sin(h * ph + phase * h)
    return x


def synth_materials(work, sr=48000, secs=6.0):
    n = int(sr * secs)
    rng = np.random.default_rng(5)
    mids = {"C2": 36, "C3": 48, "E3": 52, "G3": 55, "B3": 59, "E4": 64, "G4": 67, "C5": 72, "D5": 74}
    hz = {k: 440 * 2 ** ((m - 69) / 12) for k, m in mids.items()}
    out = {}
    # one note (monophonic): E4 with harmonics and a little vibrato
    out["mono_E4"] = harmonic_tone(hz["E4"], n, sr, vib=0.002)
    # a mix: bass C2, a C major chord C3 E3 G3 B3, a melody E4/G4/C5/D5 (half a second each), noise
    mix = harmonic_tone(hz["C2"], n, sr, nh=16, amp=0.2)
    for k in ("C3", "E3", "G3", "B3"):
        mix += harmonic_tone(hz[k], n, sr, nh=10, amp=0.08, phase=rng.uniform(0, 6), vib=0.001)
    mel = np.zeros(n)
    seq = ["E4", "G4", "C5", "D5"]
    seg = int(sr * 0.5)
    for i in range(0, n, seg):
        k = seq[(i // seg) % len(seq)]
        env = np.minimum(1, np.minimum(np.arange(seg), seg - np.arange(seg)) / (0.01 * sr))
        mel[i:i + seg] = harmonic_tone(hz[k], seg, sr, nh=8, amp=0.12)[:len(mel[i:i + seg])] * env[:len(mel[i:i + seg])]
    mix += mel + 0.01 * rng.standard_normal(n)
    out["mix_Cmaj"] = mix
    paths = {}
    for k, x in out.items():
        p = os.path.join(work, k + ".wav")
        x = (x / max(1e-9, np.max(np.abs(x))) * 0.7).astype(np.float32)
        st.write_wav(p, np.stack([x, x], axis=1))
        paths[k] = p
    return paths


def read_any(path):
    """mono float64 + sr from PCM 16/24/32 or float WAV"""
    with open(path, "rb") as f:
        raw = f.read()
    i, ch, sr, bits, fmt, data = 12, 1, 48000, 16, 1, None
    while i + 8 <= len(raw):
        cid, size = raw[i:i + 4], struct.unpack("<I", raw[i + 4:i + 8])[0]
        if cid == b"fmt ":
            fmt, ch, sr = struct.unpack("<HHI", raw[i + 8:i + 16])
            bits = struct.unpack("<H", raw[i + 22:i + 24])[0]
            if fmt == 0xFFFE:
                fmt = struct.unpack("<H", raw[i + 32:i + 34])[0]
        elif cid == b"data":
            data = raw[i + 8:i + 8 + size]
        i += 8 + size + (size & 1)
    if fmt == 3:
        x = np.frombuffer(data, "<f4").astype(np.float64)
    elif bits == 16:
        x = np.frombuffer(data[:len(data) // 2 * 2], "<i2") / 32768.0
    elif bits == 24:
        b = np.frombuffer(data[:len(data) // 3 * 3], np.uint8).reshape(-1, 3)
        x = ((b[:, 0].astype(np.int32) << 8) | (b[:, 1].astype(np.int32) << 16) | (b[:, 2].astype(np.int32) << 24)) >> 8
        x = x / 8388608.0
    else:
        x = np.frombuffer(data[:len(data) // 4 * 4], "<i4") / 2147483648.0
    x = x[:len(x) // ch * ch].reshape(-1, ch).mean(axis=1)
    return x, sr


def score(path, mask, root=0, tune=0.0, start=1.0, secs=8.0):
    x, sr = read_any(path)
    a, b = int(start * sr), min(len(x), int((start + secs) * sr))
    x = x[a:b]
    N, H = 16384, 4096
    w = np.hanning(N)
    allowed = [k for k in range(12) if mask >> k & 1]
    on = tot = dev_sum = 0.0
    for s in range(0, len(x) - N, H):
        p = np.abs(np.fft.rfft(x[s:s + N] * w)) ** 2
        k0, k1 = int(80 * N / sr), int(4000 * N / sr)
        seg = p[k0:k1]
        if seg.max() <= 0:
            continue
        thr = seg.max() * 1e-4
        pk = np.nonzero((seg[2:-2] > thr) & (seg[2:-2] > seg[1:-3]) & (seg[2:-2] >= seg[3:-1])
                        & (seg[2:-2] > seg[:-4]) & (seg[2:-2] >= seg[4:]))[0] + 2
        for k in pk:
            l0, l1, l2 = np.log(seg[k - 1] + 1e-30), np.log(seg[k] + 1e-30), np.log(seg[k + 1] + 1e-30)
            d = 0.5 * (l0 - l2) / (l0 - 2 * l1 + l2)
            f = (k0 + k + d) * sr / N
            m = 69 + 12 * np.log2(f / 440.0) - tune / 100.0 - root
            best = min(abs(m - (np.round((m - a_) / 12) * 12 + a_)) for a_ in allowed)
            wgt = seg[k]
            tot += wgt
            dev_sum += wgt * best * 100
            if best * 100 < 10:
                on += wgt
    return on / tot if tot else 0.0, dev_sum / tot if tot else 0.0


def run(src, dst, args):
    cmd = ["wsl", "-u", "andy", "--", SNAPFILE, st.wsl_path(src), st.wsl_path(dst)] + ["%s=%s" % kv for kv in args]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace"))


VARIANTS = [
    ("default", []),
    ("before (11-28)", [("lock_cents", 30), ("lock_harm", 16), ("tonal_lo", 0.1), ("tonal_hi", 0.3)]),
    ("lock off", [("harmonic", 0)]),
    ("no raise", [("lock_raise", 0)]),
    ("fund .9", [("fund_tw", 0.9)]),
    ("no raise fund .9", [("lock_raise", 0), ("fund_tw", 0.9)]),
]


def noise_level(work, vargs):
    """the level change (dB) of full-scale white noise through it: what the tonality gate protects"""
    src = os.path.join(work, "noise.wav")
    if not os.path.exists(src):
        x = np.random.default_rng(1).uniform(-1, 1, (48000 * 4, 2)).astype(np.float32) * 0.5
        st.write_wav(src, x)
    dst = os.path.join(work, "noise_out.wav")
    run(src, dst, [("mask", MAJOR), ("strength", 1), ("transients", 0.5)] + vargs)
    a, _ = read_any(src)
    b, _ = read_any(dst)
    return 20 * np.log10(np.sqrt(np.mean(b[48000:] ** 2)) / np.sqrt(np.mean(a[48000:] ** 2)))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    work = os.path.abspath(args[0]) if args else tempfile.mkdtemp(prefix="sc_snap_material_")
    os.makedirs(work, exist_ok=True)
    files_dir = None
    if "--files" in sys.argv:
        files_dir = sys.argv[sys.argv.index("--files") + 1]
    variants = VARIANTS
    if "--variants" in sys.argv:
        names = sys.argv[sys.argv.index("--variants") + 1].split(",")
        variants = [v for v in VARIANTS if v[0] in names]
    print("work dir:", work)
    mats = synth_materials(work)
    tasks = [("mono_E4", "minor", MINOR, 0.0), ("mono_E4", "grid", CHROM, 50.0),
             ("mix_Cmaj", "minor", MINOR, 0.0), ("mix_Cmaj", "grid", CHROM, 50.0)]
    if files_dir:
        for p in sorted(glob.glob(os.path.join(files_dir, "*.wav"))):
            name = os.path.splitext(os.path.basename(p))[0]
            local = os.path.join(work, "file_" + name + ".wav")
            shutil.copyfile(p, local)
            mats["file_" + name] = local
            tasks.append(("file_" + name, "grid", CHROM, 50.0))
    print("%-34s %-6s %8s   " % ("material", "task", "input") + "  ".join("%-12s" % v[0][:12] for v in variants))
    for mat, task, mask, tune in tasks:
        src = mats[mat]
        base, _ = score(src, mask, 0, tune)
        row = []
        for vname, vargs in variants:
            safe = "".join(c if c.isalnum() else "_" for c in vname)     # wsl re-parses the command line
            dst = os.path.join(work, "%s_%s_%s.wav" % (mat, task, safe))
            run(src, dst, [("mask", mask), ("tune", tune), ("strength", 1), ("transients", 0.5)] + vargs)
            sc, dv = score(dst, mask, 0, tune)
            row.append("%.2f (%2.0fc)" % (sc, dv))
        print("%-34s %-6s %8.2f   " % (mat[:34], task, base) + "  ".join("%-12s" % r for r in row))
    print("%-34s %-6s %8s   " % ("white noise: level change", "", "") +
          "  ".join("%-12s" % ("%+.2f dB" % noise_level(work, v[1])) for v in variants))


if __name__ == "__main__":
    main()
