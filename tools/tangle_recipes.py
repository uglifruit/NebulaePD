#!/usr/bin/env python3
"""Render the sound recipes in the tangle guide (docs/manual/17ii_tangle.md) and measure them.

  wsl -u andy -- python3 /mnt/c/Users/andyu/Documents/NebulaePD/tools/tangle_recipes.py [recipe ...]

Each recipe is a set of knob positions (0..1, as on the panel), with a short description of what it should sound like.
The script renders it through real Csound, writes firmware/dist/tangle_sim/recipe_<name>.wav to listen to, and prints:
  level   RMS of the output (L / R, dBFS)
  on      the share of 20 ms windows within 20 dB of the loudest (low = sparse bleeps, high = a continuous sound)
  events  sound onsets per second (the envelope rising through that threshold)
  pitch   the strongest spectral peak, and how harmonic the spectrum is (the share of the 12 strongest peaks that sit
          within 8 % of the lowest's spacing of a whole multiple of the lowest of them: 1.0 = a plain pitched tone, low = metallic/clangorous)
  gate    gate-out rises per second
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tangle_sim as T   # noqa: E402

SR = T.SR


def knobs(**kw):
    return "".join("gk%s = %g\n" % (k, v) for k, v in kw.items())


# name: (mode presses, knob settings, extra automation, input wav, what to expect). Fast to slow, as in the guide.
PING = dict(speed=0.10, pitch=0.0, loopstart=1.0, loopsize=T.size_for(16), density=0.3, loopstart_alt=0.5)
RECIPES = {
    "metal": (0, knobs(speed=0.80, pitch=1.0, loopstart=0.6, loopsize=T.size_for(5), density=0.5, window=0.75,
                       overlap=0.75, blend=0.3, window_alt=0.4),
              "gkfreeze = (kt > 6 ? 1 : 0)\n", None,
              "Classic: the register clocked at audio rate; clangorous, inharmonic; Freeze at 6 s steadies it"),
    "clang": (3, knobs(speed=0.78, pitch=0.95, loopstart=0.5, loopsize=T.size_for(4), density=0.4, freeze=1),
              "", None, "Digital: right = OSC1 XOR OSC2, a ring-mod clang"),
    "growl": (0, knobs(speed=0.60, pitch=0.5, loopstart=0.5, loopsize=T.size_for(8), density=0.6, window=0.45,
                       overlap=0.6, blend=0.5),
              "", None, "Classic: the clock at 20-150 Hz; rough and growling"),
    "seq": (2, knobs(speed=0.33, pitch=0.6, loopstart=0.5, loopsize=T.size_for(8), density=0, freeze=1),
            "", None, "Dual: Freeze on, OSC1 steps round an 8-note loop (a sequencer); the gate = its rhythm"),
    "wobble": (1, knobs(speed=0.38, pitch=0.35, loopstart=0.4, loopsize=T.size_for(7), density=0.3, window=0.30,
                        overlap=0.85, blend=0.5, window_alt=0.6, density_alt=0.1),
               "", None, "Stereo: low notes, the resonant filter swooping once per clock (continuous)"),
    "selfclock": (0, knobs(speed=0.45, pitch=0.7, loopstart=0.6, loopsize=T.size_for(11), density=0.2,
                           window=0.4, overlap=0.7, blend=0.6),
                  "gkreset = gkeol\n", None,
                  "Classic, the gate out patched into Reset: the sound moves on about every 2 s"),
    "bloops": (0, knobs(window=0.38, overlap=0.86, blend=0.4, **PING), "", None,
               "Classic left, band-pass: OSC1 at the bottom, each pulse edge pings a low resonant filter"),
    "bleeps": (0, knobs(window=0.75, overlap=0.88, blend=0.7, **PING), "", None,
               "as bloops with a high cutoff: short bleeps with silence between"),
    "sparse": (0, knobs(window=0.65, overlap=0.88, blend=0.7, **dict(PING, pitch=-0.3)), "", None,
               "as bleeps with Pitch pulled down 1.5 octaves by CV: occasional bleeps"),
}


def envelope(s, win=0.02):
    n = int(win * SR)
    m = len(s) // n
    e = np.sqrt(np.mean(s[:m * n].reshape(m, n) ** 2, axis=1))
    return 20 * np.log10(e + 1e-9)


def harmonicity(s):
    s = s * np.hanning(len(s))
    sp = np.abs(np.fft.rfft(s))
    f = np.fft.rfftfreq(len(s), 1 / SR)
    keep = (f > 30) & (f < 8000)
    sp, f = sp[keep], f[keep]
    # local maxima, strongest 12
    pk = np.where((sp[1:-1] > sp[:-2]) & (sp[1:-1] > sp[2:]))[0] + 1
    pk = pk[np.argsort(sp[pk])[::-1][:12]]
    fs = np.sort(f[pk])
    top = f[pk[0]]
    base = fs[0]
    r = fs / base
    ok = np.abs(r - np.round(r)) < 0.08
    return top, float(np.mean(ok))


def measure(name, x, gate, t0, t1):
    a, b = int(t0 * SR), int(t1 * SR)
    out = []
    for ch, nm in ((0, "L"), (1, "R")):
        s = x[a:b, ch]
        lvl = 20 * np.log10(np.sqrt(np.mean(s ** 2)) + 1e-9)
        e = envelope(s)
        thr = e.max() - 20
        on = float(np.mean(e > thr))
        ev = int(np.sum((e[1:] > thr) & (e[:-1] <= thr))) / (t1 - t0)
        mid = s[len(s) // 2 - SR // 2: len(s) // 2 + SR // 2]
        top, harm = harmonicity(mid)
        out.append("%s %.1f dB, on %.2f, events %.1f/s, peak %.0f Hz, harmonic %.2f" % (nm, lvl, on, ev, top, harm))
    rises = sum(1 for (t, v) in gate if v == 1 and t0 <= t < t1) / (t1 - t0)
    print("  %-10s %s | %s | gate %.1f/s" % (name, out[0], out[1], rises))


def main():
    T.make_inputs()
    want = sys.argv[1:] or list(RECIPES)
    for name in want:
        presses, ks, extra, wav, what = RECIPES[name]
        print("%s: %s" % (name, what))
        secs = 14
        x, pre, gate, _ = T.run("recipe_" + name, secs, T.mode(presses) + ks + extra,
                                wav=wav or "in_silence.wav")
        if name == "metal":  # before and after Freeze
            measure("unlocked", x, gate, 2, 6)
            measure("locked", x, gate, 8, 13.5)
        else:
            measure(name, x, gate, 2, 13.5)
        assert np.all(np.isfinite(x)) and np.max(np.abs(x)) <= 1.0


if __name__ == "__main__":
    main()
