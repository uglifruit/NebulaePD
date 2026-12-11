#!/usr/bin/env python3
"""Offline tests of instr/expanse.instr through real Csound (WSL 6.18 + numpy), plus Csound 6.09.1 (m609).

  wsl -u andy -- python3 /mnt/c/Users/andyu/Documents/NebulaePD/tools/expanse_sim.py [scenario ...]
  python tools/expanse_sim.py m609

  size      a click's first reflection arrives at pre-delay + the shortest line; Size scales it
  loop      the loop is exact: line 0's second pass lands at 2 x its length (no block lag)
  doppler   moving Size re-pitches what's in the space
  decay     Density: the tail lengthens; at 120 % it rings on, bounded
  infinite  Freeze held: the tail holds; let go and it dies away
  absorb    Window: diffusion softens the first reflections; damping darkens and shortens the tail
  cyclic    Overlap CCW: a held tone's tail spreads (chorus), with sidebands at the Speed rate (click = ~6 Hz)
  audio     Speed at the top (256 Hz): sidebands 256 Hz either side of the tone
  ergodic   Overlap CW: the tail spreads, with no clicks
  shimmer   Overlap at the top: an octave up appears (alt Overlap: a fifth instead)
  predelay  Start: 7 ms and 500 ms
  reverse   Record: a decaying tone comes out rising
  tempo     Reset clock (0.5 s): Start at noon = 1 beat, one step CW of it = half a beat
  tilt      Pitch: left = lows up, highs down; right the other way; flat at the click
  mix       Blend 0 = the dry input exactly; Blend 1 = no dry
  level     the wet level sits near the dry level (defaults, a room, a hall)
  clear     File: the space empties
  rein      Source: the reverb's loudness reins in a 120 % bloom
  width     alt Size 0: mono; default: stereo
  pulse     the Pulse jack: high while the reverb sounds
  sweep     every control at its extremes for 60 s: bounded, no NaN; CPU against the factory granular looper
  m609      Csound 6.09.1: compiles, and an internal click's echoes land where 6.18 puts them
Renders go to firmware/dist/expanse_sim/.
"""
import os
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import stretch_sim as S   # noqa: E402
from radiate_sim import psd, steps, pulses, db, seg, rms   # noqa: E402

OUT = os.path.join(ROOT, "firmware", "dist", "expanse_sim")
S.OUT = OUT
INSTR = os.path.join(ROOT, "instr", "expanse.instr")
SR = 48000
# a neutral start: no modulation, no diffusion, no damping, single pass, all wet, flat tilt
BASE = ("gkspeed = 0.625\ngkpitch = 0.6\ngkloopstart = 0\ngkloopsize = 0.5\ngkdensity = 0\ngkwindow = 0\n"
        "gkoverlap = 0.5\ngkblend = 1\ngkfreeze = 0\ngkrecord = 0\ngksource = 0\ngkreset = 0\ngkfilestate = 0\n")
ALTS = "start_alt=0.75 size_alt=0.5 density_alt=0.5 window_alt=0 overlap_alt=0.58 blend_alt=0.6"
RESULTS = []


def check(name, ok, detail):
    RESULTS.append(ok)
    print("  %s %s: %s" % ("PASS" if ok else "FAIL", name, detail))


def ksz(size):
    return 0.0015 * 400 ** size


def make_inputs():
    os.makedirs(OUT, exist_ok=True)
    import wave
    n = 70 * SR
    t = np.arange(n) / SR
    rng = np.random.default_rng(11)

    def click_at(*ts):
        c = np.zeros(n)
        for s in ts:
            c[int(s * SR)] = 0.8
        return c
    burst = 0.4 * rng.standard_normal(n) * ((t > 1.5) & (t < 1.7))
    tone = 0.3 * np.sin(2 * np.pi * 440 * t) * ((t > 1.5) & (t < 2.5))
    decay_tone = 0.5 * np.sin(2 * np.pi * 330 * t) * np.exp(-np.maximum(t - 1.5, 0) / 0.08) * (t > 1.5)
    sigs = {"in_click.wav": (click_at(1.5),) * 2, "in_click3.wav": (click_at(3.0),) * 2,
            "in_burst.wav": (burst, burst), "in_tone.wav": (tone, tone), "in_decay.wav": (decay_tone, decay_tone),
            "in_left.wav": (burst, np.zeros(n)), "in_noise.wav": (0.1 * rng.standard_normal(n),) * 2,
            "in_quiet.wav": (0.003 * rng.standard_normal(n),) * 2, "in_silence.wav": (np.zeros(n),) * 2}
    for name, (l, r) in sigs.items():
        with wave.open(os.path.join(OUT, name), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(np.stack([l, r], 1), -1, 1) * 32767).astype("<i2").tobytes())
    S.write_wav(os.path.join(OUT, "dummy.wav"), np.zeros(SR), SR)


def run(name, secs, auto, alts=ALTS, wav="in_click.wav"):
    csd = S.make_csd(INSTR, name, secs, BASE + auto, sets=alts, wav="dummy.wav")
    return S.render(csd, os.path.join(OUT, wav), name)


def onset(x, t0, ch=0, frac=0.3, span=2.0):
    s = np.abs(seg(x, t0, t0 + span, ch))
    return float(np.argmax(s > frac * s.max())) / SR


def t30(x, t0, t1):
    s = seg(x, t0, t1)
    w = int(0.02 * SR)
    r = np.array([np.sqrt(np.mean(s[i:i + w] ** 2)) for i in range(0, len(s) - w, w)])
    ip = int(np.argmax(r))
    below = np.flatnonzero(r[ip:] < r[ip] * 0.0316)
    return below[0] * 0.02 if len(below) else t1 - t0


def hi_share(x, t0, t1, lo=2000):
    f, p = psd(x, t0, t1)
    m = (f > 30) & (f < 14000)
    return float(10 * np.log10(np.sum(p[m & (f > lo)]) / np.sum(p[m]) + 1e-12))


def bandpow(x, t0, t1, lo, hi, n=8192):
    f, p = psd(x, t0, t1, n=n)
    return float(np.sum(p[(f >= lo) & (f <= hi)]))


def sc_size():
    print("size")
    got = []
    for name, sz in (("size50", 0.5), ("size75", 0.75)):
        (x, _) = run(name, 3, "gkloopsize = %g\n" % sz)
        got.append((onset(x, 1.5), 0.007 + ksz(sz)))
    check("first reflection at pre-delay (7 ms) + the shortest line: 37 ms at noon, 141 ms at 3/4 (within 0.3 ms)",
          all(abs(g - w) < 0.0003 for g, w in got), ", ".join("%.2f ms (want %.2f)" % (g * 1e3, w * 1e3) for g, w in got))


def sc_loop():
    print("loop")
    (x, _) = run("loop", 3, "gkloopsize = 0.75\ngkdensity = 0.5\n")
    want = 0.007 + 2 * ksz(0.75)
    s = np.abs(seg(x, 1.5 + want - 0.005, 1.5 + want + 0.005, 0))
    got = want - 0.005 + float(np.argmax(s)) / SR
    check("line 0's second pass lands at pre-delay + 2 x its length (within 4 samples: no block lag)",
          abs(got - want) < 4 / SR, "%.3f ms (want %.3f)" % (got * 1e3, want * 1e3))


def strongest(x, t0, t1, lo=100, hi=2000):
    f, p = psd(x, t0, t1, n=16384)
    m = (f > lo) & (f < hi)
    return float(f[m][np.argmax(p[m])])


def sc_doppler():
    print("doppler")
    auto = "gkdensity = 0.95\ngkfreeze = (kt > 1.5 ? 1 : 0)\n" + steps("gkloopsize", (0, 0.5), (3.0, 0.62))
    (x, _) = run("doppler", 4.5, auto, wav="in_tone.wav")
    a, b = strongest(x, 2.6, 2.95), strongest(x, 3.02, 3.3)
    check("moving Size up re-pitches the tail down while it glides (> 3 %)", b < a * 0.97, "%.1f -> %.1f Hz" % (a, b))


def sc_decay():
    print("decay")
    (x, _) = run("dec0", 6, "gkdensity = 0.4\ngkwindow = 0.3\n", wav="in_burst.wav")
    (y, _) = run("dec1", 6, "gkdensity = 0.8\ngkwindow = 0.3\n", wav="in_burst.wav")
    (z, _) = run("dec2", 20, "gkdensity = 1\ngkwindow = 0.3\n", wav="in_burst.wav")
    a, b = t30(x, 1.5, 5.9), t30(y, 1.5, 5.9)
    ref, c = db(rms(z, 1.7, 2.0)), db(rms(z, 17, 19.5))
    pk = float(np.abs(z).max())
    check("Density: the tail lengthens (-30 dB time x3 from 0.4 to 0.8)", b > 3 * a, "%.2f -> %.2f s" % (a, b))
    check("at 120 % it rings on (17 s later > -6 dB of its start) and stays bounded (peak < 1)",
          c > ref - 6 and pk < 1, "%.1f vs %.1f dB, peak %.2f" % (c, ref, pk))


def sc_infinite():
    print("infinite")
    auto = "gkdensity = 0.3\ngkwindow = 0.6\ngkfreeze = (kt > 1.75 && kt < 12 ? 1 : 0)\n"
    (x, _) = run("infinite", 15, auto, wav="in_burst.wav")
    a, b, c = db(rms(x, 2.5, 3.5)), db(rms(x, 10.5, 11.5)), db(rms(x, 13.5, 14.5))
    m0, m1 = [10 * np.log10(bandpow(x, t, t + 1, 100, 4000)) for t in (2.5, 10.5)]
    h0, h1 = [10 * np.log10(bandpow(x, t, t + 1, 6000, 12000)) for t in (2.5, 10.5)]
    check("Freeze held: the tail holds (100 Hz - 4 kHz within 1 dB over 8 s, despite the damping setting)",
          abs(m1 - m0) < 1, "%+.2f dB (all: %.1f -> %.1f dB; 6-12 kHz %+.1f dB, the interpolation's darkening)" % (
              m1 - m0, a, b, h1 - h0))
    check("let go: it dies away at the Decay setting (> 40 dB down 1.5 s later)", c < b - 40, "%.1f -> %.1f dB" % (b, c))


def sc_absorb():
    print("absorb")
    auto = "gkdensity = 0.5\n"
    (x, _) = run("abs0", 3, auto + "gkwindow = 0\n")
    (y, _) = run("abs3", 3, auto + "gkwindow = 0.3\n")

    def crest(z):
        s = seg(z, 1.5, 1.6)
        return float(db(np.abs(s).max()) - db(np.sqrt(np.mean(s ** 2))))
    a, b = crest(x), crest(y)
    check("Window to a third: diffusion softens the first reflections (crest factor down > 6 dB)", a - b > 6,
          "%.1f -> %.1f dB" % (a, b))
    auto = "gkdensity = 0.7\n"
    (p, _) = run("absd0", 7, auto + "gkwindow = 0.3\n", wav="in_burst.wav")
    (q, _) = run("absd1", 7, auto + "gkwindow = 1\n", wav="in_burst.wav")
    h0, h1 = hi_share(p, 2.0, 3.0), hi_share(q, 2.0, 3.0)
    d0, d1 = t30(p, 1.5, 6.9), t30(q, 1.5, 6.9)
    check("past a third: damping darkens the tail (share above 2 kHz down > 15 dB) and shortens it",
          h0 - h1 > 15 and d1 < d0 * 0.8, "%+.1f -> %+.1f dB, %.2f -> %.2f s" % (h0, h1, d0, d1))


def spread(x, t0, t1, f0=440, w=4):
    f, p = psd(x, t0, t1, n=65536)
    m = (f > 100) & (f < 3000)
    core = m & (np.abs(f - f0) < w)
    return float(10 * np.log10(np.sum(p[m & ~core]) / np.sum(p[core]) + 1e-12))


def sc_cyclic():
    print("cyclic")
    auto = "gkdensity = 0.9\ngkwindow = 0.3\ngkfreeze = (kt > 2.6 ? 1 : 0)\n"
    (x, _) = run("cyc_none", 6, auto, wav="in_tone.wav")
    (y, _) = run("cyc", 6, auto + "gkoverlap = 0.15\n", wav="in_tone.wav")
    a, b = spread(x, 3, 5.9), spread(y, 3, 5.9)
    check("Overlap CCW: a held tone's tail spreads around 440 Hz (energy outside +-4 Hz up > 10 dB)", b - a > 10,
          "%+.1f -> %+.1f dB" % (a, b))
    f, p = psd(y, 3, 5.9, n=131072)

    def at(fr):
        return float(np.max(p[np.abs(f - fr) < 0.5]))
    s6, s3, s9 = at(440 + 6.06) + at(440 - 6.06), at(440 + 3.5) + at(440 - 3.5), at(440 + 9.5) + at(440 - 9.5)
    check("Speed at the right click (~6.06 Hz): sidebands 6 Hz either side, stronger than off-grid (> 10 dB)",
          db(s6) / 2 - max(db(s3), db(s9)) / 2 > 5, "6 Hz %.1f, 3.5 Hz %.1f, 9.5 Hz %.1f dB" % (
              10 * np.log10(s6), 10 * np.log10(s3), 10 * np.log10(s9)))


def sc_audio():
    print("audio-rate speed")
    auto = "gkdensity = 0.9\ngkwindow = 0.3\ngkfreeze = (kt > 2.6 ? 1 : 0)\ngkoverlap = 0.1\n"
    (x, _) = run("aud_slow", 6, auto + "gkspeed = 0.5\n", wav="in_tone.wav")
    (y, _) = run("aud_fast", 6, auto + "gkspeed = 1\n", wav="in_tone.wav")
    a, b = [bandpow(z, 3, 5.9, 180, 188) + bandpow(z, 3, 5.9, 692, 700) for z in (x, y)]
    check("Speed at the top (256 Hz): sidebands at 440 +- 256 Hz (> 20 dB more than at a slow speed)",
          db(b) / 2 - db(a) / 2 > 10, "%.1f -> %.1f dB" % (10 * np.log10(a + 1e-30), 10 * np.log10(b + 1e-30)))


def sc_ergodic():
    print("ergodic")
    auto = "gkdensity = 0.9\ngkwindow = 0.3\ngkfreeze = (kt > 2.6 ? 1 : 0)\ngkspeed = 0.5\n"
    (x, _) = run("erg_none", 8, auto, wav="in_tone.wav")
    def spike(z):                                     # a click = an isolated spike in the second difference
        d2 = np.abs(np.diff(seg(z, 3, 7.9, 0), 2))
        return float(d2.max() / np.sqrt(np.mean(d2 ** 2)))
    res = []
    for name, ov in (("erg_mid", 0.75), ("erg_top", 0.89)):
        (y, _) = run(name, 8, auto + "gkoverlap = %g\n" % ov, wav="in_tone.wav")
        res.append((spread(y, 3, 7.9), spike(y)))
    a = spread(x, 3, 7.9)
    check("Overlap CW: the tail spreads (> 6 dB) at 3/4 and near the top", all(r[0] - a > 6 for r in res),
          "%+.1f -> %s dB" % (a, ", ".join("%+.1f" % r[0] for r in res)))
    check("no clicks while the heads move and jump (2nd-difference peak < 4x that of no modulation)",
          all(r[1] < 4 * spike(x) for r in res), "none %.1f; %s" % (spike(x), ", ".join("%.1f" % r[1] for r in res)))


def sc_shimmer():
    print("shimmer")
    auto = "gkdensity = 0.85\ngkwindow = 0.35\ngkspeed = 0.5\n"
    (x, _) = run("shim_off", 6, auto + "gkoverlap = 0.89\n", wav="in_tone.wav")
    (y, _) = run("shim_on", 6, auto + "gkoverlap = 1\n", wav="in_tone.wav")
    (z, _) = run("shim_5th", 6, auto + "gkoverlap = 1\n", wav="in_tone.wav",
                 alts=ALTS.replace("overlap_alt=0.58", "overlap_alt=0.42"))
    oc = lambda w: db(bandpow(w, 3, 4.5, 870, 890)) / 2 - db(bandpow(w, 3, 4.5, 430, 450)) / 2
    fi = lambda w: db(bandpow(w, 3, 4.5, 650, 670)) / 2 - db(bandpow(w, 3, 4.5, 430, 450)) / 2
    check("at the top: an octave up appears (880 Hz vs 440 Hz up > 15 dB from just below)", oc(y) - oc(x) > 7.5,
          "%+.1f -> %+.1f dB" % (2 * oc(x), 2 * oc(y)))
    check("alt Overlap = +7: a fifth up (659 Hz) instead", fi(z) - fi(x) > 7.5 and fi(z) > oc(z),
          "fifth %+.1f dB (octave %+.1f)" % (2 * fi(z), 2 * oc(z)))


def sc_predelay():
    print("predelay")
    got = []
    for name, st, want in (("pd0", 0, 0.007), ("pd1", 1, 0.5)):
        (x, _) = run(name, 3, "gkloopsize = 0\ngkloopstart = %g\n" % st)
        got.append((onset(x, 1.5), want + ksz(0)))
    check("Start: 7 ms at the bottom, 500 ms at the top (+ the coffin's 1.5 ms; within 0.3 ms)",
          all(abs(g - w) < 0.0003 for g, w in got), ", ".join("%.2f ms" % (g * 1e3) for g, _ in got))


def edges(x, t0, t1):
    """The steepest rise and the steepest fall of the 10 ms dB envelope (floored 40 dB under its peak)."""
    s = seg(x, t0, t1, 0)
    w = int(0.01 * SR)
    r = db(np.array([np.sqrt(np.mean(s[i:i + w] ** 2)) for i in range(0, len(s) - w, w)]))
    r = np.maximum(r, r.max() - 40)
    d = np.diff(r)
    return float(d.max()), float(-d.min())


def sc_reverse():
    print("reverse")
    auto = "gkloopsize = 0\ngkloopstart = 1\n"            # (a 0.5 s reverse window)
    (x, _) = run("rev_off", 4, auto, wav="in_decay.wav")
    (y, _) = run("rev_on", 4, auto + "gkrecord = 1\n", wav="in_decay.wav")
    (ar, af), (br, bf) = edges(x, 1.5, 3.5), edges(y, 1.5, 3.5)
    check("Record: a struck tone comes out backwards (forward: sharp rise, gentle fall; reverse: gentle rise, sharp "
          "fall; each > 2x)", ar > 2 * af and bf > 2 * br,
          "forward rise %.1f / fall %.1f, reverse rise %.1f / fall %.1f dB per 10 ms" % (ar, af, br, bf))


def sc_tempo():
    print("tempo")
    clock = "gkreset = (kt > 1.2 && frac(kt * 2) < 0.012 ? 1 : 0)\n"
    got = []
    for name, st, want in (("tempo1", 0.5, 0.5), ("tempo2", 0.62, 0.25)):
        (x, _) = run(name, 4.5, clock + "gkloopsize = 0\ngkloopstart = %g\n" % st, wav="in_click3.wav")
        got.append((onset(x, 3.0, span=1.4), want + ksz(0)))
    check("Reset clock every 0.5 s: Start at noon = 1 beat, one step CW = half a beat (within 2 ms)",
          all(abs(g - w) < 0.002 for g, w in got), ", ".join("%.1f ms (want %.1f)" % (g * 1e3, w * 1e3) for g, w in got))


def sc_tilt():
    print("tilt")
    auto = "gkdensity = 0.5\ngkwindow = 0.3\n"
    r = {}
    for name, p in (("tl_l", -0.3), ("tl_0", 0.6), ("tl_r", 1.3)):
        (x, _) = run(name, 4, auto + "gkpitch = %g\n" % p, wav="in_quiet.wav")
        r[name] = (db(bandpow(x, 1.5, 3.9, 60, 120)) / 2, db(bandpow(x, 1.5, 3.9, 8000, 12000)) / 2)
    lo_l, hi_l = r["tl_l"][0] - r["tl_0"][0], r["tl_l"][1] - r["tl_0"][1]
    lo_r, hi_r = r["tl_r"][0] - r["tl_0"][0], r["tl_r"][1] - r["tl_0"][1]
    check("Pitch left: lows up ~12 dB, highs down ~24 dB; right the other way",
          lo_l > 9 and hi_l < -18 and lo_r < -9 and hi_r > 18,
          "left %+.1f / %+.1f, right %+.1f / %+.1f dB" % (lo_l, hi_l, lo_r, hi_r))


def sc_mix():
    print("mix")
    (x, _) = run("mix0", 3, "gkblend = 0\ngkdensity = 0.7\n", wav="in_burst.wav")
    inp = S.read_wav(os.path.join(OUT, "in_burst.wav"))[:len(x)]
    d = db(np.sqrt(np.mean((x[:, 0] - np.tanh(inp[:, 0])) ** 2)))
    (y, _) = run("mix1", 3, "gkloopsize = 0.75\ngkloopstart = 0.5\n", wav="in_click.wav")
    pre = float(np.abs(seg(y, 1.49, 1.55, 0)).max())
    check("Blend 0 = the dry input exactly (difference < -80 dB); Blend 1 = no dry (nothing before the pre-delay)",
          d < -80 and pre < 1e-4, "diff %.1f dB, before %.6f" % (d, pre))


def sc_level():
    print("level")
    res = []
    for name, auto in (("lvl_def", "gkloopsize = 0.55\ngkdensity = 0.55\ngkwindow = 0.45\ngkloopstart = 0.3\n"),
                       ("lvl_room", "gkloopsize = 0.5\ngkdensity = 0.4\ngkwindow = 0.6\n"),
                       ("lvl_hall", "gkloopsize = 0.8\ngkdensity = 0.75\ngkwindow = 0.45\ngkoverlap = 0.6\n")):
        (x, _) = run(name, 6, auto, wav="in_noise.wav")
        res.append(db(rms(x, 3, 5.9)) - db(0.1))
    check("wet level near the dry level at the defaults, a room and a hall (within -6 .. +4 dB)",
          all(-6 < r < 4 for r in res), ", ".join("%+.1f dB" % r for r in res))


def sc_clear():
    print("clear")
    (x, _) = run("clear", 5, "gkdensity = 1\ngkwindow = 0.3\n" + pulses(3.0, name="gkfilestate"), wav="in_burst.wav")
    a, b = db(rms(x, 2.5, 2.95)), db(rms(x, 3.3, 3.8))
    check("File: the space empties (> 60 dB down)", b < a - 60, "%.1f -> %.1f dB" % (a, b))


def sc_rein():
    print("rein")
    auto = "gkdensity = 1\ngkwindow = 0.3\n"
    alts = ALTS.replace("density_alt=0.5", "density_alt=1")
    (x, _) = run("rein_off", 8, auto, alts=alts, wav="in_noise.wav")
    (y, _) = run("rein_on", 8, auto + "gksource = 1\n", alts=alts, wav="in_noise.wav")
    a, b = db(rms(x, 5, 7.9)), db(rms(y, 5, 7.9))
    check("Source (rein): a 120 % bloom is held lower (> 3 dB)", b < a - 3, "%.1f -> %.1f dB" % (a, b))


def sc_width():
    print("width")
    auto = "gkdensity = 0.7\ngkwindow = 0.3\n"
    (x, _) = run("w0", 4, auto, alts=ALTS.replace("size_alt=0.5", "size_alt=0"), wav="in_left.wav")
    (y, _) = run("w1", 4, auto, wav="in_left.wav")
    c0 = np.corrcoef(seg(x, 1.8, 3.5, 0), seg(x, 1.8, 3.5, 1))[0, 1]
    c1 = np.corrcoef(seg(y, 1.8, 3.5, 0), seg(y, 1.8, 3.5, 1))[0, 1]
    check("alt Size 0: mono (L/R correlation > 0.99); default: stereo (< 0.5)", c0 > 0.99 and abs(c1) < 0.5,
          "%.3f -> %.3f" % (c0, c1))


def sc_pulse():
    print("pulse")
    log = os.path.join(OUT, "pulse_log.txt")
    if os.path.exists(log):
        os.remove(log)
    auto = ("gkdensity = 0.5\ngkwindow = 0.3\n" +
            "kge changed gkeol\nif kge == 1 then\n    fprintks \"pulse_log.txt\", \"%f %d\\n\", kt, gkeol\nendif\n")
    run("pulse", 5, auto, wav="in_burst.wav")
    rows = [ln.split() for ln in open(log)] if os.path.exists(log) else []
    on = [float(t) for t, v in rows if v == "1"]
    off = [float(t) for t, v in rows if v == "0"]
    check("the Pulse jack: high from the burst, low as it dies away, no chatter",
          len(on) >= 1 and 1.5 < on[0] < 1.65 and len(on) <= 2 and len(off) >= 1 and off[-1] > on[0] + 0.2,
          "on %s, off %s" % ([round(t, 2) for t in on], [round(t, 2) for t in off]))


def sc_sweep():
    print("sweep (stability, CPU)")
    auto = ("gkloopsize = frac(kt * 0.13)\ngkdensity = frac(kt * 0.17)\ngkwindow = frac(kt * 0.11)\n"
            "gkoverlap = frac(kt * 0.07)\ngkloopstart = frac(kt * 0.3)\ngkpitch = -0.3 + frac(kt * 0.05) * 1.6\n"
            "gkspeed = frac(kt * 0.09)\ngkblend = frac(kt * 0.04)\n"
            "gkfreeze = (frac(kt * 0.45) > 0.8 ? 1 : 0)\ngksource = (frac(kt / 11) > 0.7 ? 1 : 0)\n"
            "gkrecord = (frac(kt / 7) > 0.6 ? 1 : 0)\n"
            "gkreset = ((kt > 20 && kt < 35 && frac(kt * 3) < 0.02) ? 1 : 0)\ngkfilestate = (frac(kt * 0.1) < 0.02 ? 1 : 0)\n"
            "gkloopstart_alt = frac(kt * 0.05)\ngkloopsize_alt = frac(kt * 0.06)\ngkdensity_alt = frac(kt * 0.08)\n"
            "gkwindow_alt = frac(kt * 0.03)\ngkoverlap_alt = frac(kt * 0.1)\ngkblend_alt = frac(kt * 0.07)\n")
    (x, cpu) = run("sweep", 62, auto, wav="in_noise.wav")
    s = x[SR:]
    nan = int(np.isnan(s).sum())
    check("bounded, no NaN, ran to the end (60 s of extremes)", nan == 0 and float(np.nanmax(np.abs(s))) <= 1.0 and len(x) > 61 * SR,
          "peak %.3f, NaN %d, %.1f s" % (float(np.nanmax(np.abs(s))), nan, len(x) / SR))
    lp = "gkspeed = 0.625\ngkdensity = 0.5\ngkloopsize = 0.6\ngkblend = 0.85\n"
    _, cpul = S.render(S.make_csd(S.LOOPER, "looper", 62, lp, sets="start_alt=0", wav="dummy.wav"),
                       os.path.join(OUT, "in_noise.wav"), "looper")
    print("  CPU for 62 s: expanse %.1f s, factory looper %.1f s (%.2fx)" % (cpu, cpul, cpu / cpul))
    check("CPU within 1.5x the factory looper", cpu < 1.5 * cpul, "%.2fx" % (cpu / cpul))


def sc_m609():
    print("m609 (Csound 6.09.1)")
    # no live input in the wasm build: an internal click stands in for the input, then the echo times are checked
    csd = S.make_csd(INSTR, "m609", 3, BASE + "gkloopsize = 0.75\ngkdensity = 0.5\n", sets=ALTS, wav="dummy.wav")
    s = open(csd).read().replace("ain, ainr inch 1, 2", "ain mpulse 0.8, 0, 0.5\nainr = ain")
    open(csd, "w").write(s)
    out = os.path.join(OUT, "m609.wav")
    env = dict(os.environ, CS609_MEM="512", CS609_FILES=os.path.join(OUT, "dummy.wav"))
    r = subprocess.run(["node", os.path.join(ROOT, "tools", "run_csound609.js"), csd, "3", out], env=env,
                       capture_output=True, text=True, errors="replace")
    info = [ln for ln in r.stdout.splitlines() if ln.startswith("###")]
    print("  " + " / ".join(info))
    x = S.read_wav(out)
    ok = any("compileOrc returned 0" in ln for ln in info)
    t0 = 1.5                                          # (instr 20 starts at 1 s; the click 0.5 s later)
    first = onset(x, t0 - 0.01) - 0.01
    w2 = 0.007 + 2 * ksz(0.75)
    s2 = np.abs(seg(x, t0 + w2 - 0.005, t0 + w2 + 0.005, 0))
    second = w2 - 0.005 + float(np.argmax(s2)) / SR
    check("6.09: compiles, runs, no NaN; first reflection and line 0's second pass where 6.18 puts them (4 samples)",
          ok and not np.isnan(x).any() and abs(first - (0.007 + ksz(0.75))) < 4 / SR and abs(second - w2) < 4 / SR,
          "first %.3f ms (want %.3f), second %.3f ms (want %.3f)" % (first * 1e3, (0.007 + ksz(0.75)) * 1e3,
                                                                    second * 1e3, w2 * 1e3))


def main():
    make_inputs()
    want = sys.argv[1:] or ["size", "loop", "doppler", "decay", "infinite", "absorb", "cyclic", "audio", "ergodic",
                            "shimmer", "predelay", "reverse", "tempo", "tilt", "mix", "level", "clear", "rein", "width", "pulse",
                            "sweep"]
    for w in want:
        globals()["sc_" + w]()
    print("\n%d/%d passed" % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)


if __name__ == "__main__":
    main()
