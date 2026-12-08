#!/usr/bin/env python3
"""Offline tests of sc/11_sc_radio.scd: NRT renders in SuperCollider 3.10.4 + sc3-plugins.

  python tools/sc_radio_tests.py [scenario ...]

The score builds what the patch's sclang part builds live: three file stations (slots 1-3: steady tones, so the
station heard can be told by its frequency), the live input (slot 0: a 300 Hz tone as the input file), four empty
recording slots (4-7), and the tuner. 8 slots: slot k sits at (k + 0.5) / 8 on the dial.
  Station 1 = 440 Hz left / 550 Hz right (to see stereo), 2 = 660 Hz, 3 = 990 Hz.
Scenarios:
  tuned     on each station: its tone, far above the others and the static
  between   halfway between two stations: static, the tones far down
  empty     an empty slot: static only
  live      Source (slot 0 occupied): the input's 300 Hz
  pitch     Pitch +12: station 1 an octave up (varispeed)
  blend     Blend 0: silence between stations, the tone on one
  density   weak signal: more static on the station than with a strong one
  bands     AM is mono and narrow, FM keeps the stereo and the highs, shortwave off tune shifts the voice
  fine      Size fully clockwise: half a spacing off = static
  offset    the offset Reset/File leave (one spacing): the next station
  freeze    Freeze holds the stuck loop while the dial moves on; let go = the new station
  speaker   alt Density: the small speaker cuts the highs
  wrap      a scan offset many turns round: the same place on the dial
  level     everything moving: bounded, no NaN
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
PATCH = os.path.join(ROOT, "sc", "11_sc_radio.scd").replace("\\", "/")
NSLOTS = 8
TONES = {1: (440, 550), 2: (660, 660), 3: (990, 990)}
LIVE = 300
STBUS, RECBUS = 4, 4 + 42


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def pos(k, frac=0.0):
    """The dial position of slot k (+ frac of a spacing)."""
    return (k + 0.5 + frac) / NSLOTS


def make_inputs():
    os.makedirs(N.OUT, exist_ok=True)
    t = np.arange(30 * SR) / SR
    for k, (fl, fr) in TONES.items():
        N.write_wav(N.OUT + "/radio_st%d.wav" % k, [(0.3 * np.sin(2 * np.pi * fl * t)).astype(np.float32),
                                                    (0.3 * np.sin(2 * np.pi * fr * t)).astype(np.float32)])
    live = (0.3 * np.sin(2 * np.pi * LIVE * t)).astype(np.float32)
    N.write_wav(N.OUT + "/radio_in.wav", [live, live])


def render(name, init, events, dur, live=False):
    wav = "%s/%s.wav" % (N.OUT, name)
    if os.path.exists(wav):
        os.remove(wav)
    occ = [1 if live else 0, 1, 1, 1, 0, 0, 0, 0] + [0] * 13
    base = dict(stbus=STBUS, recbus=RECBUS, rbus=0, nslots=NSLOTS)
    base.update(init)
    args = "".join(", \\%s, %r" % (k, float(v)) for k, v in base.items())
    rows = ["[0.0, ['/d_load', \"%s/radio_defs/*.scsyndef\"]]" % N.OUT, "[0.0, [\\c_set, 0, 1]]"]
    for k in TONES:
        rows.append("[0.0, [\\b_allocRead, %d, \"%s/radio_st%d.wav\", 0, 0]]" % (k, N.OUT, k))
    for k in TONES:
        rows.append("[0.001, [\\s_new, \\sc_radio_st2, %d, 0, 0, \\out, %d, \\buf, %d, \\rbus, 0, \\startpos, 0]]"
                    % (2000 + k, STBUS + 2 * k, k))
    rows.append("[0.001, [\\s_new, \\sc_radio_live, 2000, 0, 0, \\out, %d, \\on, %d]]" % (STBUS, 1 if live else 0))
    rows.append("[0.002, [\\s_new, ~neb.name, 1000, 1, 0%s]]" % args)
    rows.append("[0.002, [\\n_setn, 1000, \\occ, 21, %s]]" % ", ".join(str(v) for v in occ))
    for t, sets in events:
        a = "".join(", \\%s, %r" % (k, float(v)) for k, v in sets.items())
        rows.append("[%r, [\\n_set, 1000%s]]" % (float(t), a))
    rows.append("[%r, [\\c_set, 1, 0]]" % float(dur))
    scd = """~nrtTest = true;
thisProcess.interpreter.executeFile("%s");
File.mkdir("%s/radio_defs");
~neb.allDefs.do { |d| d.writeDefFile("%s/radio_defs") };
~score = Score([
%s
]);
~opts = ServerOptions.new.numOutputBusChannels_(2).numInputBusChannels_(2).memSize_(262144);
~score.recordNRT(outputFilePath: "%s", inputFilePath: "%s", sampleRate: 48000, headerFormat: "WAV",
    sampleFormat: "float", options: ~opts, duration: %r, action: { "SCNRT done".postln; 0.exit });
SystemClock.sched(150, { "SCNRT timeout".postln; 1.exit; nil });
""" % (PATCH, N.OUT, N.OUT, ",\n".join(rows), wav, N.OUT + "/radio_in.wav", float(dur))
    path = "%s/%s.scd" % (N.OUT, name)
    open(path, "w").write(scd)
    code, out = sctest.sclang(path, 200)
    open("%s/%s.log" % (N.OUT, name), "w").write(out)
    if not os.path.exists(wav):
        print(out[-2000:])
        raise SystemExit("no render for " + name)
    return N.read_wav(wav)[0]


BASE = dict(start=pos(1), size=0.5, speed=0.5, pitch=0.6, density=1, overlap=0, window=0.5, blend=0.4,
            freeze=0, start_alt=0, size_alt=0, density_alt=0, overlap_alt=0, window_alt=0, blend_alt=0)


def spectrum(x, t0, t1, ch=None):
    m = N.seg(x, t0, t1)
    m = m.mean(axis=1) if ch is None else m[:, ch]
    sp = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
    return np.fft.rfftfreq(len(m), 1 / SR), sp


def band(f, sp, f0, w=8):
    return float(sp[(f > f0 - w) & (f < f0 + w)].sum())


def db(a, b):
    return 10 * np.log10((a + 1e-20) / (b + 1e-20))


def tone_vs_rest(x, t0, t1, f0, ch=None):
    """dB of the tone at f0 against everything else 100 Hz - 8 kHz."""
    f, sp = spectrum(x, t0, t1, ch)
    on = band(f, sp, f0)
    rest = float(sp[(f > 100) & (f < 8000)].sum()) - on
    return db(on, rest)


def flat(x, t0, t1):
    f, sp = spectrum(x, t0, t1)
    s = sp[(f > 300) & (f < 3000)] + 1e-20
    return float(np.exp(np.mean(np.log(s))) / np.mean(s))


def peak_f(x, t0, t1, lo=100, hi=3000):
    f, sp = spectrum(x, t0, t1)
    m = (f > lo) & (f < hi)
    return float(f[m][np.argmax(sp[m])])


def sc_tuned():
    print("[tuned]")
    for k, (fl, fr) in TONES.items():
        x = render("radio_tuned%d" % k, dict(BASE, start=pos(k)), [], 4)
        r = tone_vs_rest(x, 1.5, 4, fl, ch=0)
        others = [TONES[j][0] for j in TONES if j != k]
        f, sp = spectrum(x, 1.5, 4, 0)
        worst = max(db(band(f, sp, o), band(f, sp, fl)) for o in others)
        check(r > 10 and worst < -40, f"station {k}: {fl} Hz {r:.1f} dB over the rest, the others {worst:.0f} dB")


def sc_between():
    print("[between]")
    x0 = render("radio_tuned1", dict(BASE, start=pos(1)), [], 4)
    x = render("radio_between", dict(BASE, start=pos(1, 0.5)), [], 4)
    f0, sp0 = spectrum(x0, 1.5, 4)
    f, sp = spectrum(x, 1.5, 4)
    drop = db(band(f, sp, 440), band(f0, sp0, 440))
    check(drop < -20, f"halfway: station 1's tone {drop:.0f} dB down")
    check(flat(x, 1.5, 4) > 5 * flat(x0, 1.5, 4) and N.rms(N.seg(x, 1.5, 4)) > 0.01,
          f"halfway: static (flatness {flat(x, 1.5, 4):.3f} vs {flat(x0, 1.5, 4):.4f} tuned, "
          f"rms {N.rms(N.seg(x, 1.5, 4)):.3f})")
    near = render("radio_near", dict(BASE, start=pos(1, 0.3)), [], 4)
    fn, spn = spectrum(near, 1.5, 4)
    d1 = db(band(fn, spn, 440), band(f0, sp0, 440))
    check(-30 < d1 < -3, f"a third of the way off: the station faint in the static ({d1:.0f} dB)")


def sc_empty():
    print("[empty]")
    x = render("radio_empty", dict(BASE, start=pos(5)), [], 4)
    f, sp = spectrum(x, 1.5, 4)
    tones = max(band(f, sp, fz) for fz in (440, 550, 660, 990, LIVE))
    check(db(tones, float(sp[(f > 100) & (f < 8000)].sum())) < -25 and N.rms(N.seg(x, 1.5, 4)) > 0.01,
          "an empty slot: static only")


def sc_live():
    print("[live]")
    x = render("radio_live", dict(BASE, start=pos(0)), [], 4, live=True)
    r = tone_vs_rest(x, 1.5, 4, LIVE)
    check(r > 10, f"Source: the input's {LIVE} Hz on slot 0 ({r:.1f} dB over the rest)")
    y = render("radio_nolive", dict(BASE, start=pos(0)), [], 4)
    f, sp = spectrum(y, 1.5, 4)
    check(db(band(f, sp, LIVE), float(sp[(f > 100) & (f < 8000)].sum())) < -25, "Source off: slot 0 is static")


def sc_pitch():
    print("[pitch]")
    x = render("radio_pitch", dict(BASE, pitch=0.8), [], 4)
    p = peak_f(x, 1.5, 4, 600, 2000)
    check(abs(p - 880) < 4 or abs(p - 1100) < 4, f"Pitch +12: station 1 at {p:.1f} Hz (880 / 1100)")
    r = tone_vs_rest(x, 1.5, 4, 880, ch=0)
    check(r > 10, f"Pitch +12: 880 Hz {r:.1f} dB over the rest (left)")


def sc_blend():
    print("[blend]")
    x = render("radio_blend0_between", dict(BASE, blend=0, start=pos(1, 0.5)), [], 4)
    y = render("radio_blend0_tuned", dict(BASE, blend=0), [], 4)
    z = render("radio_between", dict(BASE, start=pos(1, 0.5)), [], 4)
    a, b = N.rms(N.seg(x, 1.5, 4)), N.rms(N.seg(y, 1.5, 4))
    check(a < 0.1 * b and b > 0.05, f"Blend 0: quiet between ({a:.4f}: the neighbours' bleed), the station on "
                                    f"one ({b:.3f})")
    check(flat(x, 1.5, 4) < 0.1 * flat(z, 1.5, 4), f"Blend 0: no static between (flatness {flat(x, 1.5, 4):.4f} "
                                                   f"vs {flat(z, 1.5, 4):.3f} with static)")


def sc_density():
    print("[density]")
    hi = render("radio_tuned1", dict(BASE, start=pos(1)), [], 4)
    lo = render("radio_weak", dict(BASE, density=0), [], 4)
    a, b = tone_vs_rest(hi, 1.5, 4, 440, 0), tone_vs_rest(lo, 1.5, 4, 440, 0)
    check(b < a - 8, f"weak signal: the tone {b:.1f} dB over the static (strong: {a:.1f} dB)")


def hf(x, t0, t1):
    f, sp = spectrum(x, t0, t1)
    return db(float(sp[f > 5000].sum()), float(sp[(f > 100) & (f < 5000)].sum()))


def sc_bands():
    print("[bands]")
    am = render("radio_am", dict(BASE, window=0, blend=0.6, start=pos(1, 0.5)), [], 4)
    fm = render("radio_fm", dict(BASE, window=0.5, blend=0.6, start=pos(1, 0.5)), [], 4)
    s = N.seg(am, 1, 4)
    check(np.abs(s[:, 0] - s[:, 1]).max() < 1e-6, "AM: mono")
    check(hf(am, 1, 4) < hf(fm, 1, 4) - 15, f"AM static narrow: highs {hf(am, 1, 4):.0f} dB vs FM's "
                                            f"{hf(fm, 1, 4):.0f} dB")
    st = render("radio_tuned1", dict(BASE, start=pos(1)), [], 4)
    fL, spL = spectrum(st, 1.5, 4, 0)
    sep = db(band(fL, spL, 440), band(fL, spL, 550))
    check(sep > 20, f"FM tuned: the stereo kept (left: 440 Hz {sep:.0f} dB over the right's 550 Hz)")
    sw = render("radio_sw_off", dict(BASE, window=1, blend=0.1, start=pos(2, 0.1)), [], 4)
    p = peak_f(sw, 1.5, 4, 400, 1500)
    check(700 < p < 740, f"shortwave a tenth of a spacing off: 660 Hz shifted to {p:.0f} Hz (~720)")


def sc_fine():
    print("[fine]")
    x0 = render("radio_tuned1", dict(BASE, start=pos(1)), [], 4)
    x = render("radio_fine", dict(BASE, size=1.0), [], 4)
    f0, sp0 = spectrum(x0, 1.5, 4)
    f, sp = spectrum(x, 1.5, 4)
    d = db(band(f, sp, 440), band(f0, sp0, 440))
    check(d < -20, f"Size fully clockwise (half a spacing): station 1 {d:.0f} dB down")


def sc_offset():
    print("[offset]")
    x = render("radio_offset", dict(BASE, offset=1.0 / NSLOTS, olag=0), [], 4)
    r = tone_vs_rest(x, 1.5, 4, 660)
    check(r > 10, f"an offset of one spacing: station 2's 660 Hz ({r:.1f} dB)")


def sc_freeze():
    print("[freeze]")
    ev = [(2.0, dict(freeze=1)), (2.5, dict(start=pos(2))), (5.0, dict(freeze=0))]
    x = render("radio_freeze", BASE, ev, 7)
    a = tone_vs_rest(x, 2.6, 4.9, 440, 0)
    f, sp = spectrum(x, 2.6, 4.9, 0)
    leak = db(band(f, sp, 660), band(f, sp, 440))
    check(a > 3 and leak < -25, f"frozen: still station 1 while the dial is on station 2 ({a:.1f} dB, "
                                f"660 Hz at {leak:.0f} dB)")
    b = tone_vs_rest(x, 5.5, 7, 660)
    check(b > 10, f"let go: station 2 ({b:.1f} dB)")


def sc_speaker():
    print("[speaker]")
    a = render("radio_fm", dict(BASE, window=0.5, blend=0.6, start=pos(1, 0.5)), [], 4)
    b = render("radio_speaker", dict(BASE, window=0.5, blend=0.6, start=pos(1, 0.5), density_alt=1), [], 4)
    check(hf(b, 1, 4) < hf(a, 1, 4) - 12, f"small speaker: highs {hf(b, 1, 4):.0f} dB vs line {hf(a, 1, 4):.0f} dB")


def sc_wrap():
    print("[wrap]")
    x = render("radio_wrap", dict(BASE, offset=37.0, olag=0), [], 4)
    r = tone_vs_rest(x, 1.5, 4, 440, 0)
    check(r > 10, f"a scan offset of 37 turns: still station 1 ({r:.1f} dB)")


def sc_jump():
    print("[jump]")
    # AM, station 1, then a File/Reset jump to station 2 at 2 s: a swell of the band's own (muffled) static, not
    # the old white-noise burst that sounded like a hi-hat (owner, 2026-12-08)
    am = dict(BASE, window=0, blend=0.4)
    x = render("radio_jump", am, [(2.0, dict(offset=1.0 / NSLOTS, olag=0, t_jump=1))], 4)
    def highs(t0, t1):
        f, sp = spectrum(x, t0, t1)
        return float(sp[f > 6000].sum())
    h = db(highs(2.0, 2.3), highs(1.6, 1.9))
    check(h < 10, f"jump on AM: no bright burst (highs above 6 kHz {h:+.0f} dB against just before)")
    pk0, pk = float(np.abs(N.seg(x, 1.5, 1.95)).max()), float(np.abs(N.seg(x, 2.0, 2.3)).max())
    check(pk < 1.5 * pk0, f"jump: no louder than the station ({pk:.3f} vs {pk0:.3f})")
    r = tone_vs_rest(x, 2.6, 4, 660)
    check(r > 10, f"after the jump: station 2 ({r:.1f} dB)")


def sc_level():
    print("[level]")
    ev = [(0.5 + 0.25 * k, dict(start=(k * 0.137) % 1, size=(k * 0.29) % 1, density=(k * 0.17) % 1,
                                overlap=(k * 0.23) % 1, window=(k * 0.31) % 1, blend=(k * 0.19) % 1,
                                pitch=0.3 + (k * 0.07) % 0.6, freeze=(k // 5) % 2, start_alt=(k * 0.41) % 1,
                                size_alt=(k * 0.37) % 1, density_alt=(k * 0.13) % 1, overlap_alt=(k * 0.11) % 1,
                                window_alt=(k * 0.43) % 1, blend_alt=(k * 0.21) % 1, offset=(k * 0.3) % 2,
                                olag=0.06, t_jump=k % 3 == 0)) for k in range(40)]
    x = render("radio_level", BASE, ev, 11, live=True)
    pk = float(np.abs(x).max())
    check(not np.isnan(x).any() and pk <= 0.96 and N.rms(x[SR:]) > 0.01,
          f"everything moving: bounded, no NaN, not silent (peak {pk:.3f}, rms {N.rms(x[SR:]):.3f})")


SCEN = dict(tuned=sc_tuned, between=sc_between, empty=sc_empty, live=sc_live, pitch=sc_pitch, blend=sc_blend,
            density=sc_density, bands=sc_bands, fine=sc_fine, offset=sc_offset, freeze=sc_freeze,
            speaker=sc_speaker, wrap=sc_wrap, jump=sc_jump, level=sc_level)

if __name__ == "__main__":
    make_inputs()
    for n in sys.argv[1:] or list(SCEN):
        SCEN[n]()
    print(f"\n{len(FAILS)} failure(s)" + ("".join("\n  " + f for f in FAILS) if FAILS else ""))
    sys.exit(1 if FAILS else 0)
