#!/usr/bin/env python3
"""Offline tests of sc/13_sc_west.scd: NRT renders in SuperCollider 3.10.4 + sc3-plugins.

  python tools/sc_west_tests.py [scenario ...]

  silent   no strike, no Freeze: silence
  pitch    held open (Freeze), sine, no folds or FM: C3 within 3 cents; V/oct +12 = C4; -7 = F2
  ping     a strike: an onset, then it dies away; a longer Overlap = a longer decay
  bright   right after a strike the gate is bright, later dark (the filter closes with the level)
  peak     Blend low = a darker strike than Blend high
  fold     Density up = more harmonics (odd ones: the sine folder)
  sym      alt Size (symmetry) = even harmonics appear
  fm       ratio 3/2 with index: partials off the harmonic series of the note (f/2 multiples)
  glide    Speed right: a pitch jump glides (still on the way 0.3 s later); centre: it jumps
  auto     Record: strikes by themselves at the alt Start rate
  input    Source: the input (220 Hz) through the folder and gate, struck
  level    everything moving: bounded, no NaN
Renders go to firmware/dist/sc_tests/.
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sc_nrt_tests as N   # noqa: E402
import sctest              # noqa: E402

SR = 48000
FAILS = []
PATCH = os.path.join(ROOT, "sc", "13_sc_west.scd").replace("\\", "/")
C3 = 130.8127826503


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def make_inputs():
    os.makedirs(N.OUT, exist_ok=True)
    t = np.arange(20 * SR) / SR
    x = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    N.write_wav(N.OUT + "/west_in.wav", [x, x])


def render(name, init, events, dur):
    wav = "%s/%s.wav" % (N.OUT, name)
    if os.path.exists(wav):
        os.remove(wav)
    args = "".join(", \\%s, %r" % (k, float(v)) for k, v in init.items())
    rows = ["[0.0, ['/d_recv', ~neb.def.asBytes]]", "[0.001, [\\s_new, ~neb.name, 1000, 0, 0%s]]" % args]
    for t, sets in events:
        a = "".join(", \\%s, %r" % (k, float(v)) for k, v in sets.items())
        rows.append("[%r, [\\n_set, 1000%s]]" % (float(t), a))
    rows.append("[%r, [\\c_set, 0, 0]]" % float(dur))
    scd = """~nrtTest = true;
thisProcess.interpreter.executeFile("%s");
~score = Score([
%s
]);
~opts = ServerOptions.new.numOutputBusChannels_(2).numInputBusChannels_(2).memSize_(65536);
~score.recordNRT(outputFilePath: "%s", inputFilePath: "%s", sampleRate: 48000, headerFormat: "WAV",
    sampleFormat: "float", options: ~opts, duration: %r, action: { "SCNRT done".postln; 0.exit });
SystemClock.sched(150, { "SCNRT timeout".postln; 1.exit; nil });
""" % (PATCH, ",\n".join(rows), wav, N.OUT + "/west_in.wav", float(dur))
    path = "%s/%s.scd" % (N.OUT, name)
    open(path, "w").write(scd)
    code, out = sctest.sclang(path, 200)
    open("%s/%s.log" % (N.OUT, name), "w").write(out)
    if not os.path.exists(wav):
        print(out[-2000:])
        raise SystemExit("no render for " + name)
    return N.read_wav(wav)[0]


BASE = dict(speed=0.5, pitch=0.6, start=3 / 15 + 0.01, size=0, density=0, overlap=0.4, window=0, blend=0.6,
            freeze=0, source=0, record=0, start_alt=0, size_alt=0, density_alt=0, overlap_alt=0, window_alt=0,
            blend_alt=0)
HELD = dict(BASE, freeze=1, blend=1)


def spec(x, t0, t1):
    m = N.seg(x, t0, t1).mean(axis=1)
    sp = np.abs(np.fft.rfft(m * np.hanning(len(m)), 1 << 18)) ** 2
    return np.fft.rfftfreq(1 << 18, 1 / SR), sp


def f0(x, t0, t1, lo=50, hi=1000):
    f, sp = spec(x, t0, t1)
    m = (f > lo) & (f < hi)
    i = np.argmax(np.where(m, sp, 0))
    a, b, c = np.log(sp[i - 1:i + 2] + 1e-30)                # parabolic peak
    return float(f[i] + (0.5 * (a - c) / (a - 2 * b + c)) * (f[1] - f[0]))


def harm(x, t0, t1, base, n=12):
    f, sp = spec(x, t0, t1)
    return [float(sp[(f > base * k - 4) & (f < base * k + 4)].sum()) for k in range(1, n + 1)]


def cents(a, b):
    return 1200 * np.log2(a / b)


def centroid(x, t0, t1):
    f, sp = spec(x, t0, t1)
    return float((f * sp).sum() / sp.sum())


def env(x, w=0.01):
    m = x.mean(axis=1)
    n = int(w * SR)
    k = len(m) // n
    return np.sqrt((m[:k * n].reshape(k, n) ** 2).mean(axis=1))


def sc_silent():
    print("[silent]")
    x = render("west_silent", BASE, [], 2)
    check(N.rms(N.seg(x, 0.5, 2)) < 1e-4, f"no strike: silence (rms {N.rms(N.seg(x, 0.5, 2)):.2e})")


def sc_pitch():
    print("[pitch]")
    for p, ref, name in ((0.6, C3, "C3"), (0.8, 2 * C3, "C4"), (0.6 - 7 / 60, C3 * 2 ** (-7 / 12), "F2")):
        x = render("west_pitch%s" % name, dict(HELD, pitch=p), [], 2)
        g = f0(x, 0.5, 2)
        check(abs(cents(g, ref)) < 3, f"held open, pitch {p:.3f}: {g:.2f} Hz = {name} ({cents(g, ref):+.1f} cents)")


def sc_ping():
    print("[ping]")
    a = render("west_ping_short", dict(BASE, overlap=0.2), [(0.5, dict(t_reset=1))], 3)
    b = render("west_ping_long", dict(BASE, overlap=0.8), [(0.5, dict(t_reset=1))], 3)
    ea, eb = env(a), env(b)
    check(ea[:45].max() < 1e-4 and ea[50:60].max() > 0.02, f"a strike at 0.5 s: an onset (peak {ea[50:60].max():.3f})")

    def t_down(e, db=-30):
        pk = int(np.argmax(e))
        below = np.flatnonzero(e[pk:] < e[pk] * 10 ** (db / 20))
        return (below[0] if len(below) else len(e) - pk) * 0.01
    ta, tb = t_down(ea), t_down(eb)
    check(ta < 0.5 * tb and ta < 0.6, f"it dies away; Overlap longer = longer (-30 dB after {ta:.2f} vs {tb:.2f} s)")


def sc_bright():
    print("[bright]")
    x = render("west_bright", dict(BASE, overlap=0.7, density=0.4, window=1), [(0.5, dict(t_reset=1))], 3)
    c1, c2 = centroid(x, 0.52, 0.62), centroid(x, 1.4, 1.6)
    check(c1 > 1.8 * c2, f"bright after the strike, dark later (centroid {c1:.0f} -> {c2:.0f} Hz)")


def sc_peak():
    print("[peak]")
    lo = render("west_peak_lo", dict(BASE, blend=0.1, window=1, overlap=0.7), [(0.5, dict(t_reset=1))], 2)
    hi = render("west_peak_hi", dict(BASE, blend=1, window=1, overlap=0.7), [(0.5, dict(t_reset=1))], 2)
    def hf(x):
        f, sp = spec(x, 0.52, 0.7)
        return float(sp[f > 1500].sum() / sp.sum())
    a, b = hf(lo), hf(hi)
    check(b > 10 * a, f"Blend: a brighter strike (energy above 1.5 kHz {a:.1e} vs {b:.1e})")


def sc_fold():
    print("[fold]")
    a = render("west_fold0", dict(HELD, density=0), [], 2)
    b = render("west_fold1", dict(HELD, density=0.6), [], 2)
    ha, hb = harm(a, 0.5, 2, C3), harm(b, 0.5, 2, C3)
    oa, ob = sum(ha[2::2]) / ha[0], sum(hb[2::2]) / hb[0]          # 3rd, 5th, 7th ... against the 1st
    check(ob > 100 * oa and ob > 0.05, f"Density: odd harmonics from the folder (3rd+5th+.. / 1st: {oa:.1e} -> {ob:.2f})")
    c = render("west_sym", dict(HELD, density=0.6, size_alt=0.5), [], 2)
    hc = harm(c, 0.5, 2, C3)
    eb, ec = sum(hb[1::2]) / hb[0], sum(hc[1::2]) / hc[0]
    check(ec > 30 * eb and ec > 0.01, f"alt Size (symmetry): even harmonics appear (2nd+4th+.. / 1st: {eb:.1e} -> {ec:.2f})")


def sc_fm():
    print("[fm]")
    a = render("west_fm", dict(HELD, start=5 / 15 + 0.01, size=0.4), [], 2)
    f, sp = spec(a, 0.5, 2)
    off = float(sum(sp[(f > C3 * (k + 0.5) - 4) & (f < C3 * (k + 0.5) + 4)].sum() for k in range(0, 8)))
    on = float(sum(sp[(f > C3 * k - 4) & (f < C3 * k + 4)].sum() for k in range(1, 9)))
    check(off > 0.1 * on, f"ratio 3/2 with index: partials between the harmonics (off/on {off / on:.2f})")
    b = render("west_fm0", dict(HELD, start=5 / 15 + 0.01, size=0), [], 2)
    f, sp = spec(b, 0.5, 2)
    off0 = float(sum(sp[(f > C3 * (k + 0.5) - 4) & (f < C3 * (k + 0.5) + 4)].sum() for k in range(0, 8)))
    on0 = float(sum(sp[(f > C3 * k - 4) & (f < C3 * k + 4)].sum() for k in range(1, 9)))
    check(off0 < 1e-3 * on0, f"index 0: none ({off0 / on0:.1e})")


def sc_glide():
    print("[glide]")
    a = render("west_glide", dict(HELD, speed=1.0), [(1.0, dict(pitch=0.8))], 3)
    b = render("west_noglide", dict(HELD, speed=0.5), [(1.0, dict(pitch=0.8))], 3)
    ga, gb = f0(a, 1.25, 1.35), f0(b, 1.25, 1.35)
    check(ga < 1.8 * C3 and abs(cents(gb, 2 * C3)) < 10,
          f"Speed right: still gliding 0.3 s after the jump ({ga:.1f} Hz); centre: there ({gb:.1f} Hz)")
    check(abs(cents(f0(a, 2.6, 3), 2 * C3)) < 10, f"the glide arrives ({f0(a, 2.6, 3):.1f} Hz)")


def sc_auto():
    print("[auto]")
    x = render("west_auto", dict(BASE, record=1, start_alt=np.log(4) / np.log(16), overlap=0.1), [], 3)
    e = env(x, 0.005)
    on = [i for i in range(1, len(e)) if e[i] > 0.01 and e[i - 1] <= 0.01]
    gaps = np.diff(on) * 0.005
    check(len(on) >= 10 and np.allclose(gaps, 0.25, atol=0.02),
          f"Record: strikes by themselves, 4 a second ({len(on)} in 3 s, {gaps.mean() if len(gaps) else 0:.3f} s apart)")


def sc_input():
    print("[input]")
    h = render("west_input_held", dict(HELD, source=1, density=0.2), [], 2)
    g = f0(h, 0.5, 2, 100, 400)
    check(abs(cents(g, 220)) < 3, f"Source, held open: the input's 220 Hz through the folder ({g:.2f} Hz)")
    x = render("west_input", dict(BASE, source=1, overlap=0.6, density=0.2), [(0.5, dict(t_reset=1))], 2)
    check(N.rms(N.seg(x, 0.55, 0.9)) > 0.01, f"Source, struck: it sounds (rms {N.rms(N.seg(x, 0.55, 0.9)):.3f})")
    y = render("west_input_nostrike", dict(BASE, source=1), [], 2)
    check(N.rms(N.seg(y, 0.5, 2)) < 1e-3, "Source, no strike: the gate stays shut")


def sc_level():
    print("[level]")
    ev = [(0.3 + 0.2 * k, dict(start=(k * 0.137) % 1, size=(k * 0.29) % 1, density=(k * 0.17) % 1,
                               overlap=(k * 0.23) % 1, window=(k * 0.31) % 1, blend=(k * 0.19) % 1,
                               pitch=0.2 + (k * 0.07) % 0.8, speed=(k * 0.13) % 1, freeze=(k // 5) % 2,
                               source=(k // 7) % 2, record=(k // 3) % 2, start_alt=(k * 0.41) % 1,
                               size_alt=(k * 0.37) % 1, density_alt=(k * 0.13) % 1, overlap_alt=(k * 0.11) % 1,
                               window_alt=(k * 0.43) % 1, blend_alt=(k * 0.21) % 1, t_reset=1)) for k in range(40)]
    x = render("west_level", BASE, ev, 9)
    pk = float(np.abs(x).max())
    check(not np.isnan(x).any() and pk <= 0.96 and N.rms(x[SR:]) > 0.01,
          f"everything moving: bounded, no NaN, not silent (peak {pk:.3f}, rms {N.rms(x[SR:]):.3f})")


SCEN = dict(silent=sc_silent, pitch=sc_pitch, ping=sc_ping, bright=sc_bright, peak=sc_peak, fold=sc_fold,
            fm=sc_fm, glide=sc_glide, auto=sc_auto, input=sc_input, level=sc_level)

if __name__ == "__main__":
    make_inputs()
    for n in sys.argv[1:] or list(SCEN):
        SCEN[n]()
    print(f"\n{len(FAILS)} failure(s)" + ("".join("\n  " + f for f in FAILS) if FAILS else ""))
    sys.exit(1 if FAILS else 0)
