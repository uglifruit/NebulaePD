#!/usr/bin/env python3
"""Offline tests of 14_bounce (Pd batch runs + WAV/log checks). Run from the repo root on Windows:

  python tools/bounce_tests.py [scenario ...]        (no arguments = all)

Test input (both sides): a sine bb_tsf at bb_tsa. Renders go to firmware/dist/bounce_sim/.
Each bounce prints "bounce: ball E k A" (E = ms since the drop).

  geometry  T1 = 300 ms, e = 0.7: bounces at 300, 510, 657 ... ms (the geometric sum), 12 of them (the last over
            5 ms), each one in the audio at its time (a burst at the drop comes back)
  damping   Overlap 0 = every bounce at full level; Overlap 1 = each one e^3 of the last (log and audio)
  pitch     Pitch +12: the slice comes back an octave up (1 kHz -> 2 kHz)
  ping      Source: each bounce pings C4 (the input silent)
  roll      Speed fully clockwise: the bounces roll to the right
  catch     File: no more bounces
  juggle    Record: the ball is dropped again each time it rests (bounces go on)
  freeze    Freeze: the buffer holds; a drop 10 s later replays the held sound (1 kHz), not the new input (2 kHz)
  balls     four drops in a row: four balls bounce at once
  runaway   drops, every knob moving, 20 s: bounded, no NaN
"""
import math
import os
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gen        # noqa: E402
import bounce     # noqa: E402
from chop_tests import read_wav, Log, PD  # noqa: E402

OUT = os.path.join(ROOT, "firmware", "dist", "bounce_sim").replace("\\", "/")
SR = 48000
FAILS = []


def start_for(t1):
    return math.log(t1 / bounce.T1_MIN) / math.log(bounce.T1_MAX / bounce.T1_MIN)


def dens_for(e):
    return (e - bounce.E_MIN) / (bounce.E_MAX - bounce.E_MIN)


def size_for(ms):
    return math.log(ms / bounce.L_MIN) / math.log(bounce.L_MAX / bounce.L_MIN)


def v0(**kw):
    d = dict(blend=1, start=start_for(300), density=dens_for(0.7), size=size_for(20), overlap=0, window=0.5,
             speed=0.5, pitch=0.6, freeze=0, record=0, source=0, filestate=0, reset=0, bb_tsf=1000, bb_tsa=0)
    d.update(kw)
    return " ".join(f"\\; {k} {v:.6g}" for k, v in d.items())


def check(name, ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(f"{name}: {msg}")


def run(name, steps, dur_ms):
    d = f"{OUT}/{name}"
    os.makedirs(d, exist_ok=True)
    test = dict(steps=steps + [(dur_ms, "\\; pd quit")], wav=f"{d}/out.wav")
    gen.write(f"{d}/t.pd", bounce.bounce_patch(gen.Canvas, gen.controls_canvas, test=test))
    p = subprocess.run([PD, "-nogui", "-batch", "-r", "48000", "-stderr", "-open", f"{d}/t.pd"],
                       capture_output=True, text=True, timeout=900)
    log = p.stdout + p.stderr
    open(f"{d}/log.txt", "w").write(log)
    sr, w = read_wav(f"{d}/out.wav")
    e = [ln for ln in log.splitlines() if "error" in ln.lower() or "couldn't" in ln.lower()
         or "bad arguments" in ln.lower() or "no such" in ln.lower()]
    check(name, not e, f"no Pd errors ({e[:3]})")
    return Log(log), w


def bounces(log):
    return [tuple(float(x) for x in vals) for lab, vals in log.rows if lab == "bounce"]


def seg(w, t0, t1, ch=None):
    """logical seconds (WAV time + 0.3)."""
    x = w[int((t0 - 0.3) * SR):int((t1 - 0.3) * SR)]
    return x.mean(axis=1) if ch is None else x[:, ch]


def rms(x):
    return float(np.sqrt(np.mean(x ** 2) + 1e-30))


def peak_hz(x, lo=100, hi=5000):
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 16))
    f = np.fft.rfftfreq(1 << 16, 1 / SR)
    m = (f > lo) & (f < hi)
    return float(f[m][np.argmax(X[m])])


DROP = [(1500, "\\; reset 1"), (1520, "\\; reset 0")]
BURST = [(1500, "\\; bb_tsa 0.3"), (1540, "\\; bb_tsa 0")]


def sc_geometry():
    print("[geometry]")
    name = "geometry"
    log, w = run(name, [(100, v0())] + BURST + DROP, 3000)
    b = bounces(log)
    want = np.cumsum([300 * 0.7 ** i for i in range(12)])
    got = np.array([x[1] for x in b])
    check(name, len(b) == 12 and np.allclose(got, want, atol=0.02),
          f"12 bounces at the geometric times ({len(b)}: {np.round(got[:5], 1)} ... vs {np.round(want[:5], 1)} ...)")
    lv = [rms(seg(w, 1.5 + (e + 2) / 1000, 1.5 + (e + 12) / 1000)) for e in want[:6]]
    gaps = [rms(seg(w, 1.5 + (e - 18) / 1000, 1.5 + (e - 2) / 1000)) for e in want[1:5]]
    check(name, min(lv) > 0.05 and max(gaps) < 0.2 * min(lv),
          f"each bounce in the audio at its time (levels {np.round(lv, 3)}, gaps before {np.round(gaps, 4)})")
    late = rms(seg(w, 2.6, 2.95))
    check(name, late < 1e-3, f"then the ball rests (rms {late:.1e} after 2.6 s)")
    f = peak_hz(seg(w, 1.5 + 0.302, 1.5 + 0.318))
    check(name, abs(f - 1000) < 40, f"a bounce replays the drop moment: the 1 kHz burst ({f:.0f} Hz)")


def sc_damping():
    print("[damping]")
    name = "damping"
    log, w = run(name, [(100, v0(overlap=1))] + BURST + DROP, 2600)
    b = bounces(log)
    a = [x[3] for x in b]
    check(name, len(a) > 3 and abs(a[1] / a[0] - 0.7 ** 3) < 1e-3,
          f"Overlap 1: each bounce e^3 = {0.7 ** 3:.3f} of the last ({a[1] / a[0]:.3f})")
    want = np.cumsum([300 * 0.7 ** i for i in range(3)])
    lv = [rms(seg(w, 1.5 + (e + 3) / 1000, 1.5 + (e + 10) / 1000)) for e in want]
    check(name, abs(lv[1] / lv[0] - 0.343) < 0.05, f"in the audio too ({lv[1] / lv[0]:.3f})")


def sc_pitch():
    print("[pitch]")
    name = "pitch"
    st = [(100, v0(pitch=0.8, size=size_for(80)))]
    log, w = run(name, st + [(1500, "\\; bb_tsa 0.3"), (1800, "\\; bb_tsa 0")] + DROP, 2200)
    f = peak_hz(seg(w, 1.5 + 0.305, 1.5 + 0.36))
    check(name, abs(f - 2000) < 40, f"Pitch +12: the 1 kHz slice at {f:.0f} Hz")


def sc_ping():
    print("[ping]")
    name = "ping"
    log, w = run(name, [(100, v0(source=1, size=size_for(100)))] + DROP, 2300)
    x = seg(w, 1.5 + 0.303, 1.5 + 0.38)
    f = peak_hz(x)
    check(name, abs(f / bounce.PING_HZ - 1) < 0.02 and rms(x) > 0.02,
          f"Source: each bounce pings C4 ({f:.1f} Hz, rms {rms(x):.3f}) with the input silent")


def sc_roll():
    print("[roll]")
    name = "roll"
    log, w = run(name, [(100, v0(speed=1, size=size_for(15)))] + BURST + DROP, 2600)
    want = np.cumsum([300 * 0.7 ** i for i in range(4)])
    r = []
    for e in want:
        a, b = seg(w, 1.5 + (e + 2) / 1000, 1.5 + (e + 10) / 1000, 0), seg(w, 1.5 + (e + 2) / 1000,
                                                                          1.5 + (e + 10) / 1000, 1)
        r.append(rms(b) / rms(a))
    # the pan moves ROLL_STEP (0.08) per bounce at full: 0.58, 0.66, 0.74, 0.82 -> right/left 1.29, 1.69, 2.31, 3.43
    want_r = [math.tan((0.5 + bounce.ROLL_STEP * (k + 1)) * math.pi / 2) for k in range(4)]
    check(name, np.allclose(r, want_r, rtol=0.05),
          f"Speed fully clockwise: the bounces roll right (right/left {np.round(r, 2)}, want {np.round(want_r, 2)})")


def sc_catch():
    print("[catch]")
    name = "catch"
    log, w = run(name, [(100, v0())] + BURST + DROP + [(1900, "\\; filestate 1"), (1950, "\\; filestate 0")], 3000)
    b = bounces(log)
    check(name, len(b) == 1 and rms(seg(w, 1.92, 2.9)) < 1e-3,
          f"File after the first bounce (at 300 ms): no more ({len(b)} bounce, rms after {rms(seg(w, 1.92, 2.9)):.1e})")


def sc_juggle():
    print("[juggle]")
    name = "juggle"
    log, w = run(name, [(100, v0())] + BURST + [(1500, "\\; record 1")], 5000)
    b = bounces(log)
    drops = [x for x in b if x[2] == 1]
    # each drop: 12 bounces over 986 ms, rest, 50 ms, again: 1036 ms a cycle -> 4 drops from 1.5 s to 5 s
    # (the fourth cycle is cut off by the end of the run)
    check(name, len(drops) == 4 and all(abs(x[1] - 300) < 0.01 for x in drops) and len(b) >= 3 * 12 + 1,
          f"Record: dropped again each time it rests ({len(drops)} drops in 3.5 s, first bounces at "
          f"{[round(x[1], 1) for x in drops]} ms, {len(b)} bounces)")


def sc_freeze():
    print("[freeze]")
    name = "freeze"
    st = [(100, v0(size=size_for(60))), (1000, "\\; bb_tsa 0.3"), (2000, "\\; freeze 1"),
          (2500, "\\; bb_tsf 2000"), (11190, "\\; reset 1"), (11210, "\\; reset 0")]
    log, w = run(name, st, 11800)
    f = peak_hz(seg(w, 11.19 + 0.303, 11.19 + 0.355))
    check(name, abs(f - 1000) < 40, f"Freeze: a drop 10 s later replays the held sound ({f:.0f} Hz, not 2000)")
    log2, w2 = run(name + "_off", [x for x in st if "freeze" not in x[1]], 11800)
    f2 = peak_hz(seg(w2, 11.19 + 0.303, 11.19 + 0.355))
    check(name, abs(f2 - 2000) < 40, f"without Freeze: the new input ({f2:.0f} Hz)")


def sc_balls():
    print("[balls]")
    name = "balls"
    st = [(100, v0())] + BURST
    for i in range(4):
        st += [(1500 + i * 60, "\\; reset 1"), (1520 + i * 60, "\\; reset 0")]
    log, w = run(name, st, 3000)
    b = bounces(log)
    check(name, sorted(set(int(x[0]) for x in b)) == [0, 1, 2, 3] and len(b) == 48,
          f"four drops: four balls, 12 bounces each ({sorted(set(int(x[0]) for x in b))}, {len(b)} bounces)")


def sc_runaway():
    print("[runaway]")
    name = "runaway"
    st = [(100, v0(bb_tsa=0.5, overlap=0, density=1, size=1, start=0.3, record=1))]
    t = 1100
    for k in range(60):
        st.append((t, f"\\; reset {k % 2} \\; start {(k * 0.37) % 1:.3f} \\; density {(k * 0.53) % 1:.3f} "
                      f"\\; size {(k * 0.29) % 1:.3f} \\; overlap {(k * 0.17) % 1:.3f} \\; speed {(k * 0.41) % 1:.3f} "
                      f"\\; pitch {0.3 + (k * 0.11) % 0.6:.3f} \\; window {(k * 0.23) % 1:.3f} "
                      f"\\; source {(k // 7) % 2} \\; freeze {(k // 11) % 2} \\; bb_tsf {200 + (k * 97) % 3000}"))
        t += 310
    log, w = run(name, st, 20000)
    pk = float(np.abs(w).max())
    check(name, not np.isnan(w).any() and pk <= 1.0 and rms(w[SR:]) > 0.01,
          f"bounded, no NaN, not silent (peak {pk:.3f}, rms {rms(w[SR:]):.3f})")


def sc_cpu():
    """Per minute of audio, all four balls bouncing (juggled), against 07_shimmer (as shift_tests does)."""
    import time
    import shimmer
    print("[cpu]")
    name = "cpu"
    d = f"{OUT}/cpu"
    os.makedirs(d, exist_ok=True)
    for dur in (3000, 63000):
        st = [(10, v0(bb_tsa=0.3, record=1, size=1))] + [(1100 + i * 70, f"\\; reset {i % 2}") for i in range(8)]
        st.append((dur, "\\; pd quit"))
        gen.write(f"{d}/x{dur}.pd", bounce.bounce_patch(gen.Canvas, gen.controls_canvas, test=dict(steps=st)))
        sh = gen.shimmer_loop_test()
        sh["steps"] = [s_ for s_ in sh["steps"] if "quit" not in s_[1]] + [(dur, "\\; pd quit")]
        gen.write(f"{d}/s{dur}.pd", shimmer.shimmer_patch(gen.Canvas, gen.controls_canvas, test=sh))

    def tm(path):
        best = 1e9
        for _ in range(3):
            t0 = time.time()
            subprocess.run([PD, "-nogui", "-batch", "-r", "48000", "-stderr", "-open", path], capture_output=True)
            best = min(best, time.time() - t0)
        return best
    r = {(k, dur): tm(f"{d}/{k}{dur}.pd") for k in "xs" for dur in (3000, 63000)}
    px, ps = (r[k, 63000] - r[k, 3000] for k in "xs")
    print(f"  info per minute of audio: bounce {px:.2f} s, 07_shimmer {ps:.2f} s ({px / ps:.2f}x shimmer)")
    check(name, px / ps < 1.0, "below 07_shimmer's CPU")


SCEN = dict(geometry=sc_geometry, damping=sc_damping, pitch=sc_pitch, ping=sc_ping, roll=sc_roll, catch=sc_catch,
            juggle=sc_juggle, freeze=sc_freeze, balls=sc_balls, runaway=sc_runaway, cpu=sc_cpu)

if __name__ == "__main__":
    for n in sys.argv[1:] or list(SCEN):
        SCEN[n]()
    print(f"\n{len(FAILS)} failure(s)" + ("".join("\n  " + f for f in FAILS) if FAILS else ""))
    sys.exit(1 if FAILS else 0)
