#!/usr/bin/env python3
"""Tests of sc/12_sc_series.scd in SuperCollider 3.10.4 (the module's version) on the PC.

  python tools/sc_series_tests.py [syntax logic nrt live liveq]

  syntax  sclang compiles the file
  logic   the series functions in sclang (no server): the first terms, self-similarity, the canon (voice v plays the
          melody 2^v times slower, inverted on odd voices), notes in the scale, root on V/oct, the voice count and
          rhythm, the interval, the loop, endless, Freeze, retrograde, inversion, File home, Start
  nrt     a 16 s render (the same functions -> a Score): bounded, not silent, timbre 0 vs 1 differ
  live    the clock, as sc_pattern's test (the same PLL): every note on its pulse, none doubled or skipped, it
          carries on when the clock stops, a restart is the loop's start
Renders and logs go to firmware/dist/sc_series/.
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sctest               # noqa: E402
import sc_nrt_tests as N    # noqa: E402
import sc_pattern_tests as T   # noqa: E402

PATCH = os.path.join(ROOT, "sc", "12_sc_series.scd").replace("\\", "/")
OUT = os.path.join(ROOT, "firmware", "dist", "sc_series").replace("\\", "/")
FAILS = T.FAILS
check = T.check

LOGIC = r"""
~nrtTest = true;
thisProcess.interpreter.executeFile("%(patch)s");
~say = { |ok, msg| ((if(ok, { "SERTEST ok   " }, { "SERTEST FAIL " })) ++ msg).postln };
~first = (0..15).collect { |n| ~norgard.(n) };
~say.(~first == [0, 1, -1, 2, 1, 0, -2, 3, -1, 2, 0, 1, 2, -1, -3, 4], "the first 16 terms: " ++ ~first);
~say.((1..2000).every { |n| (~norgard.(2 * n) == ~norgard.(n).neg) and: { ~norgard.(4 * n) == ~norgard.(n) } },
	"self-similar: a(2n) = -a(n), a(4n) = a(n) (n to 2000)");
// the canon: voice v at loop positions m * 2^v = the melody, slower, inverted on odd voices, 'spacing' lower each
~ctl[\start] = 0; ~ctl[\overlap] = 0; ~ctl[\size] = 1; ~ctl[\density] = 1; ~ctl[\source] = 0; ~ctl[\window_alt] = 0;
~sz = ~scale.().size;
~canon = (1..3).every { |v|
	(0..15).every { |m|
		var dv = ~degree.(v, m * (2 ** v)) + (v * ~sz) - ~sz, d0 = ~degree.(0, m) - ~sz;
		dv == (d0 * ((-1) ** v))
	}
};
~say.(~canon, "the canon: voice v = the melody 2^v times slower, inverted on odd voices, an octave lower each");
// notes in the scale, root on V/oct
[[0.0, [0, 2, 4, 5, 7, 9, 11]], [0.85, [0, 3, 5, 7, 10]]].do { |p|
	var bad = 0, root;
	~ctl[\start_alt] = p[0];
	root = ~root.();
	~k = 0; ~pos = 0;
	64.do { ~sersTick.(0.25).do { |e| var m = (e[1][1].cpsmidi - root).round % 12;
		if(p[1].includes(m.asInteger).not, { bad = bad + 1 }) } };
	~say.(bad == 0, "alt Start " ++ p[0] ++ ": every note in the scale (" ++ bad ++ " outside)");
};
~ctl[\start_alt] = 0;
~notes = { |n| ~k = 0; ~pos = 0; Array.fill(n, { ~sersTick.(0.25).collect { |e| e[1][1].round(0.001) } }) };
~a = ~notes.(32).flat;
~ctl[\pitch] = 0.7; ~b = ~notes.(32).flat; ~ctl[\pitch] = 0.6;
~say.(~a.every { |f, i| ((~b[i] / f).ratiomidi - 6).abs < 0.01 }, "Pitch 0.7 = every note +6 semitones");
// voices and their rhythm
~ctl[\density] = 0; ~k = 0; ~pos = 0;
~say.((0..15).every { ~sersTick.(0.25).size == 1 }, "Density 0: one voice, a note every tick");
~ctl[\density] = 1; ~k = 0; ~pos = 0;
~counts = Array.fill(16, { ~sersTick.(0.25).size });
~say.(~counts == [4, 1, 2, 1, 3, 1, 2, 1, 4, 1, 2, 1, 3, 1, 2, 1], "Density 1: four voices, every 1, 2, 4, 8 ticks: " ++ ~counts);
// the interval
~ctl[\density] = 0; ~ctl[\overlap] = 0;
~d1 = (0..15).collect { |p| ~degree.(0, p) - ~sz };
~ctl[\overlap] = 1;
~d4 = (0..15).collect { |p| ~degree.(0, p) - ~sz };
~say.(~d4 == (~d1 * 4).collect { |d| d.fold(-2 * ~sz, 2 * ~sz) }, "Overlap 1: four scale steps per series step");
~ctl[\overlap] = 0;
// the loop
~ctl[\size] = 14 / 62; ~say.(~len.() == 16, "Size 14/62 = a 16-note loop (" ++ ~len.() ++ ")");
~n = ~notes.(48).collect(_.first);
~say.((~n.copyRange(0, 15) == ~n.copyRange(16, 31)) and: { ~n.copyRange(0, 15) == ~n.copyRange(32, 47) },
	"the loop repeats every 16 notes");
~ctl[\size] = 1; ~n = ~notes.(64).collect(_.first);
~say.((1..32).every { |q| ~n.copyRange(0, q - 1) != ~n.copyRange(q, (2 * q) - 1) }, "Size fully clockwise: endless (no repeat up to 32)");
// Freeze
~ctl[\size] = 14 / 62; ~k = 0; ~pos = 0; 5.do { ~sersTick.(0.25) };
~ctl[\freeze] = 1; ~h = Array.fill(8, { ~sersTick.(0.25).first[1][1] }); ~ctl[\freeze] = 0;
~say.(~h.every { |f| f == ~h[0] }, "Freeze: the voice repeats its note");
// retrograde
~fw = ~notes.(16).collect(_.first);
~k = 0; ~pos = 0; ~sersTick.(0.25); ~ctl[\record] = 1;
~bw = Array.fill(16, { ~sersTick.(0.25).first[1][1].round(0.001) }); ~ctl[\record] = 0;
~say.(~bw == ~fw.reverse.rotate(2), "Record: retrograde, the loop backwards (from where it was)");
// inversion
~up = (0..15).collect { |p| ~degree.(0, p) - ~sz };
~ctl[\source] = 1; ~dn = (0..15).collect { |p| ~degree.(0, p) - ~sz }; ~ctl[\source] = 0;
~say.(~dn == ~up.neg, "Source: inversion, the melody upside down");
// Start
~ctl[\start] = 0; ~s0 = ~notes.(16).collect(_.first);
~ctl[\start] = 0.3; ~s1 = ~notes.(16).collect(_.first); ~ctl[\start] = 0;
~say.(~s0 != ~s1, "Start: another part of the series (offset " ++ (0.3 * 4095).round ++ ")");
// voice spacing (alt Window): fifths = 4 scale steps, unison = 0
~ctl[\density] = 1; ~ctl[\window_alt] = 0.5;
~say.((~degree.(1, 0) - ~degree.(0, 0)) == -4, "alt Window: fifths between voices");
~ctl[\window_alt] = 1;
~say.(~degree.(3, 0) == ~degree.(0, 0), "alt Window fully clockwise: unison");
"SERTEST done".postln;
0.exit;
"""


def sc_syntax():
    print("[syntax]")
    check(sctest.check([PATCH]) == 0, "sclang compiles 12_sc_series.scd")


def sc_logic():
    print("[logic]")
    os.makedirs(OUT, exist_ok=True)
    path = OUT + "/logic.scd"
    open(path, "w").write(LOGIC.replace("%(patch)s", PATCH))
    code, out = sctest.sclang(path, 120)
    open(OUT + "/logic.log", "w").write(out)
    for ln in out.splitlines():
        if ln.startswith("SERTEST ok") or ln.startswith("SERTEST FAIL"):
            check(ln.startswith("SERTEST ok"), ln[13:])
    errs = [ln for ln in out.splitlines() if "ERROR" in ln]
    check("SERTEST done" in out and not errs, f"logic script ran to the end ({errs[:2]})")


NRT = r"""
~nrtTest = true;
thisProcess.interpreter.executeFile("%(patch)s");
~ctl[\density] = 1; ~ctl[\window] = %(timbre)s; ~ctl[\blend] = 0.3; ~ctl[\size] = 1; ~k = 0; ~pos = 0;
~rows = ~neb.defs.collect { |d| [0.0, ['/d_recv', d.asBytes]] };
~rows = ~rows ++ [[0.0, [\g_new, 1000, 0, 0]], [0.0, [\s_new, \sers_master, 1001, 3, 1000, \in, 16, \blend, 0.3]]];
64.do { |i|
	var t = 0.3 + (i * 0.25);
	~sersTick.(0.25).do { |e| ~rows = ~rows.add([t, [\s_new, e[0], -1, 0, 1000, \out, 16] ++ e[1]]) };
};
~rows = ~rows.add([16.5, [\c_set, 0, 0]]);
~score = Score(~rows);
~opts = ServerOptions.new.numOutputBusChannels_(2).numInputBusChannels_(2).memSize_(65536);
~score.recordNRT(outputFilePath: "%(wav)s", sampleRate: 48000, headerFormat: "WAV", sampleFormat: "float",
	options: ~opts, duration: 16.5, action: { "SCNRT done".postln; 0.exit });
SystemClock.sched(120, { "SCNRT timeout".postln; 1.exit; nil });
"""


def render(timbre):
    name = "nrt%d" % int(timbre * 10)
    path, wav = f"{OUT}/{name}.scd", f"{OUT}/{name}.wav"
    if os.path.exists(wav):
        os.remove(wav)
    open(path, "w").write(NRT.replace("%(patch)s", PATCH).replace("%(timbre)s", repr(timbre))
                          .replace("%(wav)s", wav))
    code, out = sctest.sclang(path, 150)
    open(f"{OUT}/{name}.log", "w").write(out)
    return N.read_wav(wav)[0], out


def sc_nrt():
    print("[nrt]")
    os.makedirs(OUT, exist_ok=True)
    a, out = render(0.0)
    b, _ = render(1.0)
    seg = a[int(0.3 * 48000):]
    check(not np.isnan(a).any() and float(np.abs(a).max()) <= 0.96, f"bounded, no NaN (peak {np.abs(a).max():.3f})")
    r = float(np.sqrt(np.mean(seg ** 2)))
    check(r > 0.02, f"not silent (rms {r:.3f})")
    errs = [ln for ln in out.splitlines() if "ERROR" in ln or "FAILURE" in ln]
    check(not errs, f"no server errors ({errs[:2]})")

    def centroid(x):
        sp = np.abs(np.fft.rfft(x.mean(axis=1)))
        f = np.fft.rfftfreq(len(x), 1 / 48000)
        return float((sp * f).sum() / sp.sum())
    ca, cb = centroid(seg), centroid(b[int(0.3 * 48000):])
    check(cb > 1.5 * ca, f"Window: the reed is brighter than the mallet (centroid {ca:.0f} vs {cb:.0f} Hz)")


def use_patch():
    T.PATCH, T.OUT, T.RUNNING = PATCH, OUT, "12_sc_series running"
    os.makedirs(OUT, exist_ok=True)


def sc_live():
    use_patch()
    T.sc_live()


def sc_liveq():
    use_patch()
    T.sc_live(quant=True)


if __name__ == "__main__":
    want = sys.argv[1:] or ["syntax", "logic", "nrt", "live", "liveq"]
    for w in want:
        globals()["sc_" + w]()
    print(f"\n{len(FAILS)} failure(s)" + ("".join("\n  " + f for f in FAILS) if FAILS else ""))
    sys.exit(1 if FAILS else 0)
