#!/usr/bin/env python3
"""Turn long recordings (MP3, or anything miniaudio decodes) into sc_radio stations: a mono 16-bit WAV excerpt.

  python tools/radio_prep.py OUT_DIR file.mp3 [file2.mp3 ...] [--start 600] [--len 600] [--sr 22050]

The module's libsndfile has no MP3 decoder, so stations must be WAV/AIFF/FLAC. Each file becomes OUT_DIR/<name>.wav:
--len seconds from --start (or from the beginning if the file is shorter), at --sr Hz, with 50 ms fades at both
ends so the station's loop point doesn't click. Needs the miniaudio Python package (pip install miniaudio).
"""
import argparse
import array
import os
import wave

import miniaudio


def prep(src, out_dir, start, length, sr):
    info = miniaudio.get_file_info(src)
    dec = miniaudio.decode_file(src, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=sr)
    x = array.array("h", dec.samples)
    total = len(x) / sr
    s0 = start if total >= start + length else max(0.0, total - length)
    a, b = int(s0 * sr), int(min(total, s0 + length) * sr)
    x = x[a:b]
    nf = int(0.05 * sr)
    for i in range(nf):
        g = i / nf
        x[i] = int(x[i] * g)
        x[-1 - i] = int(x[-1 - i] * g)
    name = os.path.splitext(os.path.basename(src))[0] + ".wav"
    path = os.path.join(out_dir, name)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x.tobytes())
    print("%s: %.1f min %d ch %d Hz -> %s: %.1f s from %.0f s, %.1f MB"
          % (os.path.basename(src), info.duration / 60, info.nchannels, info.sample_rate, name, len(x) / sr, s0,
             os.path.getsize(path) / 1e6))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--start", type=float, default=600)
    ap.add_argument("--len", type=float, default=600)
    ap.add_argument("--sr", type=int, default=22050)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for f in a.files:
        prep(f, a.out, a.start, a.len, a.sr)


if __name__ == "__main__":
    main()
