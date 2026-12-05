#!/usr/bin/env python3
"""Offline tests of instr/tangle.instr through real Csound (WSL 6.18 + numpy), plus Csound 6.09.1 (m609).

  wsl -u andy -- python3 /mnt/c/Users/andyu/Documents/NebulaePD/tools/tangle_sim.py [scenario ...]
  python tools/tangle_sim.py m609

  pitch     Dual mode: left = OSC1 at 130.81 Hz at the click, 1V/oct
  osc2      Dual mode: right = OSC2 on Speed (57.7 Hz, 480 Hz)
  pwm       Classic right = the PWM: its duty moves with OSC2; less aliasing than a hard comparator
  lock      Freeze: the register's stepped value repeats every N clocks (N = 3, 8, 16)
  xor       Source: OSC1 sampled at a fixed phase -> XOR off fills the register with one value, XOR on keeps it turning
  chaos     alt Overlap: flipped bits break the loop; a locked loop ignores them
  rungler   Start: OSC1 takes the register's 8 levels (+-2.5 octaves, steps of 5/7 octave)
  filter    External mode on noise: Window = cutoff, Overlap = a peak, alt Start = LP/BP/HP, alt Size = spread;
            Classic at full resonance self-oscillates at the cutoff; Stereo mode: left LP, right BP
  extclock  Reset gates step the register (and nothing else does); OSC2 takes over 2 s later
  record    Record: the left input's polarity feeds the register (a 2.5 Hz square = an 8-step pattern)
  external  External mode: the inputs filtered, left and right apart; the oscillators silent
  modes     File: presses cycle the five modes, a 1 s hold = Classic, a change crossfades (~20 ms)
  gate      the gate out (gkeol) = the register's output bit
  level     every mode's level at the defaults (within 10 dB of each other)
  sweep     every control at its extremes for 60 s: bounded, no NaN; CPU against the factory granular looper
  m609      Csound 6.09.1: compiles, OSC1's pitch, a locked loop
Renders go to firmware/dist/tangle_sim/. The automation instrument also writes the engine's output before the DC
blocker (pre_<name>.raw, float32 stereo) and the gate's changes (gate_<name>.txt).
"""
import math
import os
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import stretch_sim as S   # noqa: E402
from radiate_sim import psd, band, steps, pulses, seg, rms, strongest   # noqa: E402

OUT = os.path.join(ROOT, "firmware", "dist", "tangle_sim")
S.OUT = OUT
INSTR = os.path.join(ROOT, "instr", "tangle.instr")
SR = 48000
F1 = 130.8128
BASE = ("gkspeed = 0.5\ngkpitch = 0.6\ngkloopstart = 0\ngkloopsize = %g\ngkdensity = 0\ngkwindow = 0.5\n"
        "gkoverlap = 0.3\ngkblend = 0\ngkfreeze = 0\ngkrecord = 0\ngksource = 1\ngkreset = 0\ngkfilestate = 0\n"
        % ((8 - 3) / 13))
ALTS = "start_alt=0 size_alt=0.5 density_alt=0.2 window_alt=0 overlap_alt=0 blend_alt=0.5 pitch_alt=0"
RESULTS = []


def check(name, ok, detail):
    RESULTS.append(bool(ok))
    print("  %s %s: %s" % ("PASS" if ok else "FAIL", name, detail))


def size_for(n):
    return (n - 3) / 13.0


def speed_for(f):
    return math.log(f / 0.1) / math.log(40000)


def pitch_for(f):
    return 0.6 + math.log2(f / F1) / 5


def mode(n, t0=1.2):
    """n File presses (the mode n after Classic), 50 ms apart from t0."""
    return pulses(*[t0 + 0.05 * k for k in range(n)], name="gkfilestate") if n else ""


def stereo_wav(name, left, right):
    import wave
    data = (np.clip(np.stack([left, right], axis=1), -1, 1) * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def make_inputs():
    os.makedirs(OUT, exist_ok=True)
    n = 70 * SR
    t = np.arange(n) / SR
    rng = np.random.default_rng(5)
    z = np.zeros(n)
    noise = 0.2 * rng.standard_normal(n)
    stereo_wav("in_silence.wav", z, z)
    stereo_wav("in_noise.wav", noise, noise)
    stereo_wav("in_noise_sine.wav", noise, 0.3 * np.sin(2 * np.pi * 200 * t))
    stereo_wav("in_square.wav", 0.5 * np.sign(np.sin(2 * np.pi * 2.5 * t + 0.1)), z)
    S.write_wav(os.path.join(OUT, "dummy.wav"), np.zeros(SR), SR)


def run(name, secs, auto, wav="in_silence.wav", alts=ALTS):
    """Render; returns (output, pre-DC-blocker engine output, gate changes [(t, v)], cpu)."""
    tap = ('fout "pre_%s.raw", 0, gaL, gaR\nkgc changed gkeol\nif kgc == 1 then\n'
           'fprintks "gate_%s.txt", "%%.5f %%d\\n", kt, gkeol\nendif\n') % (name, name)
    csd = S.make_csd(INSTR, name, secs, BASE + auto + tap, sets=alts, wav="dummy.wav")
    for f in ("pre_%s.raw" % name, "gate_%s.txt" % name):
        if os.path.exists(os.path.join(OUT, f)):
            os.remove(os.path.join(OUT, f))
    x, cpu = S.render(csd, os.path.join(OUT, wav), name)
    pre = np.fromfile(os.path.join(OUT, "pre_%s.raw" % name), "<f4").astype(float)
    pre = pre[:len(pre) // 2 * 2].reshape(-1, 2)
    gate = []
    gp = os.path.join(OUT, "gate_%s.txt" % name)
    if os.path.exists(gp):
        for ln in open(gp):
            a, b = ln.split()
            gate.append((float(a), int(b)))
    if len(x) < (secs - 0.05) * SR:
        raise SystemExit("%s: the render is short (%.2f s of %d)" % (name, len(x) / SR, secs))
    return x, pre, gate, cpu


def autocorr(s, lag):
    s = s - s.mean()
    a, b = s[:-lag], s[lag:]
    den = np.sqrt(np.sum(a * a) * np.sum(b * b))
    return float(np.sum(a * b) / den) if den > 0 else 1.0


def levels(pre, t0, t1, f2):
    """The register's stepped value (Digital mode, pre-DC left = 2 dac - 1) sampled mid-step -> 0..7."""
    per = SR / f2
    s = pre[int(t0 * SR):int(t1 * SR), 0]
    idx = (np.arange(int(len(s) / per)) * per + per * 0.5).astype(int)
    idx = idx[idx < len(s)]
    return np.round((s[idx] + 1) / 2 * 7).astype(int)


def periodic(v, n):
    """True when the sequence v repeats every n samples (exactly)."""
    return len(v) > 2 * n and bool(np.all(v[n:] == v[:-n]))


def sc_pitch():
    print("pitch")
    (x, _, _, _) = run("pitch", 7, mode(2) + steps("gkpitch", (0, 0.6), (4, 0.8)))
    a, b = strongest(x, 1.5, 3.9, ch=0, hi=5000), strongest(x, 4.5, 6.9, ch=0, hi=5000)
    check("OSC1 = 130.81 Hz at the click, 261.63 an octave up (within 0.2 %)",
          abs(a / F1 - 1) < 0.002 and abs(b / (2 * F1) - 1) < 0.002, "%.2f, %.2f Hz" % (a, b))


def sc_osc2():
    print("osc2")
    (x, _, _, _) = run("osc2", 7, mode(2) + steps("gkspeed", (0, 0.6), (4, 0.8)))
    fa, fb = 0.1 * 40000 ** 0.6, 0.1 * 40000 ** 0.8
    a, b = strongest(x, 1.5, 3.9, ch=1, hi=5000), strongest(x, 4.5, 6.9, ch=1, hi=5000)
    check("OSC2 = %.1f / %.1f Hz on Speed 0.6 / 0.8 (within 0.3 %%)" % (fa, fb),
          abs(a / fa - 1) < 0.003 and abs(b / fb - 1) < 0.003, "%.2f, %.2f Hz" % (a, b))


def sc_pwm():
    print("pwm")
    fa, fb = 1046.5, 290.0
    auto = "gkpitch = %g\ngkspeed = %g\n" % (pitch_for(fa), speed_for(fb))
    (_, pre, _, _) = run("pwm", 4, auto)
    r = pre[SR:4 * SR, 1] / 0.45
    # the duty per OSC1 cycle moves with OSC2's phase
    per = SR / fa
    duty = [np.mean(r[int(k * per):int((k + 1) * per)] > 0) for k in range(int(len(r) / per) - 1)]
    sd = float(np.std(duty))
    # aliasing: the same two triangles through a hard comparator, energy above 16 kHz
    t = np.arange(len(r)) / SR + 1.0
    n0 = int(SR * 1.0)
    p1 = (fa * (np.arange(len(r)) + n0) / SR) % 1
    p2 = (0.37 + fb * (np.arange(len(r)) + n0) / SR) % 1
    hard = np.sign((1 - 4 * np.abs(p1 - 0.5)) - (1 - 4 * np.abs(p2 - 0.5)))
    del t

    def hi_share(s):
        sp = np.abs(np.fft.rfft(s * np.hanning(len(s)))) ** 2
        f = np.fft.rfftfreq(len(s), 1 / SR)
        return 10 * np.log10(sp[f > 16000].sum() / sp.sum())
    hs, hh = hi_share(r), hi_share(hard)
    check("the duty moves with OSC2 (sd over OSC1 cycles > 0.1)", sd > 0.1, "sd %.2f" % sd)
    check("soft comparator: energy above 16 kHz > 10 dB under a hard comparator's", hs < hh - 10,
          "%.1f vs %.1f dB" % (hs, hh))


def lock_auto(n, f2=20.0):
    # chaos at 50 % fills the register with random bits, Freeze locks it at 4 s (instr 1 starts at 1 s)
    return (mode(3) + "gkloopsize = %g\ngkspeed = %g\ngkoverlap_alt = 1\n" % (size_for(n), speed_for(f2)) +
            "gkfreeze = (kt > 4 ? 1 : 0)\n")


def sc_lock():
    print("lock")
    for n in (3, 8, 16):
        (_, pre, _, _) = run("lock%d" % n, 9, lock_auto(n))
        before, after = levels(pre, 1.5, 3.9, 20), levels(pre, 4.3, 8.9, 20)
        moving = len(set(after.tolist())) > 1
        check("length %d: random before (no %d-step repeat), locked after: repeats every %d clocks exactly%s"
              % (n, n, n, "" if moving else " (constant pattern)"),
              not periodic(before, n) and periodic(after, n) and (moving or n == 3),
              "%s ..." % after[:2 * n].tolist())


def sc_xor():
    print("xor")
    # OSC1 at 160 Hz = 8 x OSC2: each clock samples OSC1 at the same phase, so its bit never changes
    auto = mode(3) + "gkpitch = %g\ngkspeed = %g\ngksource = (kt > 4 ? 0 : 1)\n" % (pitch_for(160), speed_for(20))
    (_, pre, _, _) = run("xor", 8, auto)
    on, off = levels(pre, 1.5, 3.9, 20), levels(pre, 5, 7.9, 20)
    check("XOR on: the register keeps turning (8-step loop, not constant); off: one value",
          periodic(on, 8) and len(set(on.tolist())) > 1 and len(set(off.tolist())) == 1,
          "on %s / off %s" % (on[:8].tolist(), sorted(set(off.tolist()))))


def sc_chaos():
    print("chaos")
    auto = (mode(3) + "gkpitch = %g\ngkspeed = %g\n" % (pitch_for(160), speed_for(20)) +
            "gkoverlap_alt = (kt > 4 ? 1 : 0)\ngkfreeze = (kt > 8 ? 1 : 0)\n")
    (_, pre, _, _) = run("chaos", 12, auto)
    a, b, c = levels(pre, 1.5, 3.9, 20), levels(pre, 4.3, 7.9, 20), levels(pre, 8.3, 11.9, 20)
    check("chaos 0: an exact 8-step loop; 50 %: no loop; locked: a loop again despite the chaos",
          periodic(a, 8) and not periodic(b, 8) and periodic(c, 8), "%s / %s / %s" % (a[:8].tolist(),
                                                                                     b[:8].tolist(), c[:8].tolist()))


def sc_rungler():
    print("rungler")
    auto = mode(2) + "gkloopstart = 1\ngkspeed = %g\ngkoverlap_alt = 0.6\n" % speed_for(5)
    (_, pre, _, _) = run("rungler", 9, auto)
    s = pre[int(1.5 * SR):9 * SR, 0]
    zc = np.flatnonzero((s[:-1] < 0) & (s[1:] >= 0))
    fr = SR / np.diff(zc)
    oc = np.log2(fr / F1)
    grid = (np.arange(8) / 7 - 0.5) * 5
    dist = np.min(np.abs(oc[:, None] - grid[None, :]), axis=1)
    on = dist < 0.05
    used = set(np.argmin(np.abs(oc[on][:, None] - grid[None, :]), axis=1).tolist())
    check("OSC1 sits on the register's levels (90 % of cycles within 0.05 oct of a 5/7-oct step), >= 4 used",
          np.mean(on) > 0.9 and len(used) >= 4, "%.0f %% on the grid, levels %s" % (100 * np.mean(on), sorted(used)))


def centroid(x, t0, t1, ch=None):
    f, p = psd(x, t0, t1, ch=ch)
    m = (f > 20) & (f < 16000)
    return float(np.sum(f[m] * p[m]) / np.sum(p[m]))


def sc_filter():
    print("filter")
    ext = mode(4)
    (x, _, _, _) = run("cutoff", 7, ext + "gkoverlap = 0\n" + steps("gkwindow", (0, 0.3), (3.5, 0.8)),
                       wav="in_noise.wav")
    a, b = centroid(x, 1.5, 3.4, 0), centroid(x, 4.5, 6.9, 0)
    check("Window: cutoff up (centroid x 4)", b > 4 * a, "%.0f -> %.0f Hz" % (a, b))
    fc = 30 * math.exp(6.2785 * 0.5)
    (y, _, _, _) = run("reso", 7, ext + steps("gkoverlap", (0, 0), (3.5, 0.85)), wav="in_noise.wav")

    def peak(z, t0, t1):
        f, p = psd(z, t0, t1, ch=0)
        return 10 * np.log10(band(f, p, fc * 0.9, fc * 1.1) / band(f, p, fc * 0.25, fc * 0.4))
    pa, pb = peak(y, 1.5, 3.4), peak(y, 4.5, 6.9)
    check("Overlap: a resonant peak at the cutoff (%.0f Hz: > 10 dB more, > 8 dB over the passband)" % fc,
          pb - pa > 10 and pb > 8, "%+.1f -> %+.1f dB" % (pa, pb))
    (r, _, _, _) = run("response", 10, ext + "gkoverlap = 0.3\n" + steps("gkloopstart_alt", (0, 0), (3.3, 0.5),
                                                                          (6.6, 1)), wav="in_noise.wav")

    def lohi(t0, t1):
        f, p = psd(r, t0, t1, ch=0)
        return (10 * np.log10(band(f, p, 40, fc / 4) / band(f, p, fc, fc * 1.2)),
                10 * np.log10(band(f, p, fc * 4, fc * 8) / band(f, p, fc, fc * 1.2)))
    (l1, h1), (l2, h2), (l3, h3) = lohi(1.5, 3.2), lohi(4.3, 6.5), lohi(7.6, 9.9)
    check("alt Start: LP (lows kept, highs cut) -> BP (both cut) -> HP (lows cut, highs kept)",
          l1 > -3 and h1 < -15 and l2 < -8 and h2 < -8 and l3 < -15 and h3 > -3,
          "LP %+.0f/%+.0f, BP %+.0f/%+.0f, HP %+.0f/%+.0f dB" % (l1, h1, l2, h2, l3, h3))
    (s, _, _, _) = run("spread", 7, ext + steps("gkloopsize_alt", (0, 0.5), (3.5, 1)), wav="in_noise.wav")
    ra = centroid(s, 1.5, 3.4, 1) / centroid(s, 1.5, 3.4, 0)
    rb = centroid(s, 4.5, 6.9, 1) / centroid(s, 4.5, 6.9, 0)
    check("alt Size: right cutoff spreads up (centroid R/L 1.0 -> > 1.4)", abs(ra - 1) < 0.05 and rb > 1.4,
          "%.2f -> %.2f" % (ra, rb))
    (o, pre, _, _) = run("selfosc", 6, "gkoverlap = 1\ngkspeed = %g\n" % speed_for(3))
    f0 = strongest(o, 2, 5.9, ch=0, lo=200, hi=3000)
    pk = float(np.max(np.abs(pre[SR:, 0])))
    check("Overlap full: self-oscillates near the cutoff (%.0f Hz, within 12 %%), bounded" % fc,
          abs(f0 / fc - 1) < 0.12 and pk < 2.5, "%.0f Hz, pre peak %.2f" % (f0, pk))
    (st, _, _, _) = run("stereomode", 5, mode(1) + "gkoverlap = 0.5\n")
    fq, pq = psd(st, 1.5, 4.9, ch=0)
    _, pr = psd(st, 1.5, 4.9, ch=1)
    lo_l, lo_r = band(fq, pq, 20, fc / 4), band(fq, pr, 20, fc / 4)
    check("Stereo mode: right (BP) has far fewer lows than left (LP) (> 10 dB)",
          10 * np.log10(lo_l / lo_r) > 10, "%+.1f dB" % (10 * np.log10(lo_l / lo_r)))


def step_times(pre, t0, t1, thr=0.08, look=60):
    """Times where the pre-DC left (Digital mode) jumps: the register stepping (0.3 ms slew)."""
    s = pre[int(t0 * SR):int(t1 * SR), 0]
    d = np.abs(s[look:] - s[:-look])
    ev = np.flatnonzero(d > thr)
    out = []
    for e in ev:
        if not out or e - out[-1][1] > 200:
            out.append([e, e])
        else:
            out[-1][1] = e
    return [t0 + a / SR for a, _ in out]


def sc_extclock():
    print("extclock")
    ts = [3.0 + 0.4 * k for k in range(8)]
    auto = mode(3) + "gkspeed = %g\ngkoverlap_alt = 1\n" % speed_for(20) + pulses(*ts)
    (_, pre, _, _) = run("extclock", 10, auto)
    ev = step_times(pre, 1.5, 10)
    clocked = [e for e in ev if 2.95 < e < 7.7]
    stray = [e for e in clocked if min(abs(e - t) for t in ts) > 0.01]
    late = [e for e in ev if 7.9 < e < 9.9]
    check("Reset gates step it (within 10 ms, nothing between), then OSC2 again after 2 s",
          len(clocked) >= 4 and not stray and len(late) >= 20,
          "%d steps at gates, %d stray, %d steps after 7.9 s" % (len(clocked), len(stray), len(late)))


def sc_record():
    print("record")
    auto = (mode(3) + "gkpitch = %g\ngkspeed = %g\ngksource = 0\n" % (pitch_for(160), speed_for(20)) +
            "gkrecord = (kt > 4 ? 1 : 0)\n")
    (_, pre, _, _) = run("record", 9, auto, wav="in_square.wav")
    off, on = levels(pre, 1.5, 3.9, 20), levels(pre, 5, 8.9, 20)
    check("Record: the input's 2.5 Hz square feeds it (one value -> an 8-step pattern)",
          len(set(off.tolist())) == 1 and periodic(on, 8) and len(set(on.tolist())) > 1,
          "%s -> %s" % (sorted(set(off.tolist())), on[:8].tolist()))


def sc_external():
    print("external")
    (x, _, _, _) = run("external", 5, mode(4) + "gkwindow = 0.8\ngkoverlap = 0\n", wav="in_noise_sine.wav")
    f = strongest(x, 1.5, 4.9, ch=1, hi=5000)
    fq, pl = psd(x, 1.5, 4.9, ch=0)
    flat = 10 * np.log10(band(fq, pl, 1000, 2000) / band(fq, pl, 100, 200))
    (y, _, _, _) = run("external0", 4, mode(4))
    q = rms(y, 2.5, 3.9)
    check("External: right = the 200 Hz sine, left = the noise (broadband), silent with no input",
          abs(f / 200 - 1) < 0.005 and abs(flat) < 6 and q < 1e-4, "%.1f Hz, noise tilt %+.1f dB, rms %.1e" %
          (f, flat, q))


def sc_modes():
    print("modes")
    # 1.2 .. 1.4: 5 presses (back to Classic); 3 s: 2 presses (Dual); 5 s: 2 more (External, silent);
    # 7 s: 1 (Classic); 9 s: 2 (Dual); 11 s: hold 1.3 s (Classic)
    ps = [1.2, 1.25, 1.3, 1.35, 1.4, 3.0, 3.05, 5.0, 5.05, 7.0, 9.0, 9.05]
    auto = ("gkfilestate = (" + " || ".join("(kt > %g && kt < %g)" % (t, t + 0.01) for t in ps) +
            " || (kt > 11 && kt < 12.3) ? 1 : 0)\n")
    (x, pre, _, _) = run("modes", 15, auto)
    c0 = (rms(x, 1.6, 2.9, 0), rms(x, 1.6, 2.9, 1))
    fd = strongest(x, 3.5, 4.9, ch=0, hi=5000)
    q = rms(x, 5.5, 6.9)
    c1 = (rms(x, 7.5, 8.9, 0), rms(x, 7.5, 8.9, 1))
    fd2 = strongest(x, 9.5, 10.9, ch=0, hi=5000)
    c2 = (rms(x, 13, 14.9, 0), rms(x, 13, 14.9, 1))
    same = all(abs(a / b - 1) < 0.15 for a, b in zip(c0 + c0, c1 + c2))
    check("5 presses = Classic again; 2 = Dual (OSC1 on the left); 4 = External (silent); 1 more = Classic; "
          "held 1 s = Classic", same and abs(fd / F1 - 1) < 0.002 and q < 1e-4 and abs(fd2 / F1 - 1) < 0.002,
          "Classic rms %.3f/%.3f, %.3f/%.3f, %.3f/%.3f; Dual %.1f Hz; External %.1e" %
          (c0 + c1 + c2 + (fd, q)))
    # the crossfade: Dual -> External at the release of the 5.05 press
    s = pre[:, 0]
    t = 5.06

    def w(a, b):
        return float(np.sqrt(np.mean(s[int((t + a) * SR):int((t + b) * SR)] ** 2)))
    r0, r1, r2 = w(-0.05, -0.005), w(0.002, 0.007), w(0.06, 0.08)
    check("a mode change crossfades (5 ms in: > 30 % left; 60 ms: < 5 %)", r1 > 0.3 * r0 and r2 < 0.05 * r0,
          "%.3f -> %.3f -> %.4f" % (r0, r1, r2))


def sc_gate():
    print("gate")
    (_, pre, gate, _) = run("gate", 9, mode(3) + "gkspeed = %g\ngkoverlap_alt = 1\n" % speed_for(5))
    lv = levels(pre, 0, 9, 5)
    mids = (np.arange(len(lv)) + 0.5) / 5
    gt = np.array([g for g in gate])
    agree, n = 0, 0
    for m, v in zip(mids, lv):
        if m < 1.5:
            continue
        before = gt[gt[:, 0] <= m]
        g = int(before[-1, 1]) if len(before) else 0
        agree += int(g == (v >= 4))
        n += 1
    check("gate out = the register's output bit (the top bit of its value) at every step", agree == n and n > 30,
          "%d/%d steps agree, %d gate changes" % (agree, n, len(gate)))


def sc_level():
    print("level")
    out = []
    for k, nm in enumerate(["Classic", "Stereo", "Dual", "Digital"]):
        (x, _, _, _) = run("level%d" % k, 4, mode(k) + "gkloopstart = 0.3\ngkdensity = 0.2\ngkblend = 0.3\n")
        out.append((nm, 20 * np.log10(rms(x, 1.5, 3.9, 0)), 20 * np.log10(rms(x, 1.5, 3.9, 1))))
    vals = [v for _, a, b in out for v in (a, b)]
    check("the four oscillator modes within 6 dB of each other (L and R)", max(vals) - min(vals) < 6,
          ", ".join("%s %.1f/%.1f" % o for o in out))
    # External with the filter open: the input at about its own level (the drive's tanh trims the peaks)
    (x, _, _, _) = run("level4", 4, mode(4) + "gkwindow = 1\ngkoverlap = 0\n", wav="in_noise.wav")
    g = 20 * np.log10(rms(x, 1.5, 3.9) / 0.2)
    check("External, filter open: the input within 6 dB of its own level", abs(g) < 6, "%+.1f dB" % g)


def sc_sweep():
    print("sweep (stability, CPU)")
    auto = ("gkloopsize = frac(kt * 0.13)\ngkdensity = frac(kt * 0.17)\ngkwindow = frac(kt * 0.11)\n"
            "gkoverlap = frac(kt * 0.07)\ngkloopstart = frac(kt * 0.3)\ngkpitch = -0.3 + frac(kt * 0.05) * 1.6\n"
            "gkspeed = frac(kt * 0.09)\ngkblend = frac(kt * 0.23)\ngkrecord = (frac(kt / 15) > 0.5 ? 1 : 0)\n"
            "gksource = (frac(kt / 11) > 0.5 ? 1 : 0)\ngkfreeze = (frac(kt / 7) > 0.6 ? 1 : 0)\n"
            "gkreset = (kt > 40 && frac(kt * 3) < 0.02 ? 1 : 0)\ngkfilestate = (frac(kt * 0.2) < 0.02 ? 1 : 0)\n"
            "gkloopstart_alt = frac(kt * 0.05)\ngkloopsize_alt = frac(kt * 0.06)\ngkdensity_alt = frac(kt * 0.04)\n"
            "gkwindow_alt = frac(kt * 0.08)\ngkoverlap_alt = frac(kt * 0.03)\ngkblend_alt = frac(kt * 0.02)\n"
            "gkpitch_alt = frac(kt * 0.07)\n")
    (x, pre, _, cpu) = run("sweep", 62, auto, wav="in_noise.wav")
    s = x[SR:]
    nan = int(np.isnan(s).sum() + np.isnan(pre).sum())
    pk = float(np.nanmax(np.abs(s)))
    check("bounded, no NaN (60 s of extremes)", nan == 0 and pk <= 1.0 and float(np.nanmax(np.abs(pre))) < 10,
          "peak %.3f (pre %.2f), NaN %d" % (pk, float(np.nanmax(np.abs(pre))), nan))
    # the worst case for CPU: both oscillators and the filters at the top, chaos, self-oscillation
    (_, _, _, cpuw) = run("worst", 62, "gkpitch = 1.3\ngkspeed = 1\ngkloopstart = 1\ngkdensity = 1\n"
                          "gkblend = 1\ngkwindow = 1\ngkoverlap = 1\ngkoverlap_alt = 1\ngkwindow_alt = 1\n")
    lp = "gkspeed = 0.625\ngkdensity = 0.5\ngkloopsize = 0.6\ngkblend = 0.85\n"
    _, cpul = S.render(S.make_csd(S.LOOPER, "looper", 62, lp, sets="start_alt=0", wav="dummy.wav"),
                       os.path.join(OUT, "in_silence.wav"), "looper")
    print("  CPU for 62 s: tangle %.1f s (worst case %.1f s), factory looper %.1f s (%.2fx, worst %.2fx)"
          % (cpu, cpuw, cpul, cpu / cpul, cpuw / cpul))
    check("CPU within 2x the factory looper, worst case included", max(cpu, cpuw) < 2 * cpul,
          "%.2fx, worst %.2fx" % (cpu / cpul, cpuw / cpul))


def sc_m609():
    print("m609 (Csound 6.09.1)")
    res = []
    for name, auto in (("m609", mode(2)), ("m609lock", lock_auto(8))):
        csd = S.make_csd(INSTR, name, 9, BASE + auto, sets=ALTS, wav="dummy.wav")
        out = os.path.join(OUT, name + ".wav")
        env = dict(os.environ, CS609_MEM="512", CS609_FILES=os.path.join(OUT, "dummy.wav"))
        r = subprocess.run(["node", os.path.join(ROOT, "tools", "run_csound609.js"), csd, "9", out], env=env,
                           capture_output=True, text=True, errors="replace")
        info = [ln for ln in r.stdout.splitlines() if ln.startswith("###")]
        print("  " + " / ".join(info))
        res.append((any("compileOrc returned 0" in ln for ln in info), S.read_wav(out)))
    (ok1, x), (ok2, y) = res
    f = strongest(x, 1.5, 3.9, ch=0, hi=5000)
    # the locked loop in the output (DC-blocked, so compare the waveform a loop apart)
    per = int(8 * SR / 20)
    a = y[int(4.5 * SR):int(8.9 * SR), 0]
    c = autocorr(a, per)
    check("6.09: compiles, OSC1 at 130.81 Hz (within 0.2 %), a locked 8-step loop repeats (corr > 0.99), no NaN",
          ok1 and ok2 and abs(f / F1 - 1) < 0.002 and c > 0.99 and not np.isnan(x).any() and not np.isnan(y).any(),
          "%.2f Hz, loop corr %.3f" % (f, c))


def main():
    make_inputs()
    want = sys.argv[1:] or ["pitch", "osc2", "pwm", "lock", "xor", "chaos", "rungler", "filter", "extclock",
                            "record", "external", "modes", "gate", "level", "sweep"]
    for w in want:
        globals()["sc_" + w]()
    print("\n%d/%d passed" % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)


if __name__ == "__main__":
    main()
