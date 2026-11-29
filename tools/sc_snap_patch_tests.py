#!/usr/bin/env python3
"""Tests of sc/10_sc_snap.scd, the SpecSnap instrument.

  python tools/sc_snap_patch_tests.py [workdir]

1. logic, in the PC's sclang (no server): the patch loaded with ~nrtTest; its pure functions and ~snapHandle (a
   control value in -> the synth settings that change) checked one by one.
2. a performance through the module's own scsynth under qemu (as tools/sc_snap_tests.py): a score built by the
   patch's own ~snapHandle from control moves, on 470 Hz that turns into 600 Hz: C major, root by V/oct, hold,
   let go, the FFT swap (Source), bypass (File). Needs firmware/dist/specsnap/SpecSnap.so (tools/specsnap_build.sh).
"""
import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sc_snap_tests as st  # noqa: E402

PATCH = os.path.join(st.REPO, "sc", "10_sc_snap.scd")
SR = st.SR
results = []


def check(ok, what, value=""):
    results.append(bool(ok))
    print("%s %-66s %s" % ("ok  " if ok else "FAIL", what, value))


LOGIC = r"""(
~nrtTest = true;
"%(patch)s".load;
~bad = 0;
~t = { |cond, what, val|
	if(cond, { ("SNAPT ok   " ++ what ++ " | " ++ val).postln }, { ~bad = ~bad + 1; ("SNAPT FAIL " ++ what ++ " | " ++ val).postln })
};
~has = { |changes, key, val| var i = changes.indexOf(key); i.notNil and: { val.isNil or: { changes[i + 1] == val } } };

~t.(~snapScales.size == 13, "13 scales on Start", ~snapScales.size);
~t.(~snapScales[3][0] == "harmonic minor" and: { ~snapMaskOf.(~snapScales[3][1]) == 2477 }, "harmonic minor = 0 2 3 5 7 8 11 (2477)", ~snapMaskOf.(~snapScales[3][1]));
~t.(~snapMaskOf.(~snapScales[1][1]) == 2741, "major = mask 2741", ~snapMaskOf.(~snapScales[1][1]));
~t.(~snapMaskOf.(~snapScales[8][1]) == 145, "major chord = 145", ~snapMaskOf.(~snapScales[8][1]));
~t.(~snapRotate.(~snapScales[1][1], 1) == 1709, "major, mode 2 = C dorian (1709)", ~snapRotate.(~snapScales[1][1], 1));
~t.(~snapRotate.(~snapScales[1][1], 7) == 2741, "major, mode 8 = major again", ~snapRotate.(~snapScales[1][1], 7));
~t.(~snapRotate.(~snapScales[1][1], -1) == ~snapMaskOf.([0, 1, 3, 5, 6, 8, 10]), "major, mode -1 = C locrian", ~snapRotate.(~snapScales[1][1], -1));
~t.(~snapRotate.(~snapScales[8][1], 1) == ~snapMaskOf.([0, 3, 8]), "major chord, mode 2 = 0 3 8", ~snapRotate.(~snapScales[8][1], 1));
~t.([0, 0.5, 0.999, 1].collect { |v| ~snapZone.(v, 3) } == [0, 6, 12, 12], "Start zones 0 / noon / CW", [0, 0.5, 0.999, 1].collect { |v| ~snapZone.(v, 3) });
~t.(~snapZone.(6.05 / 13, 5) == 5 and: { ~snapZone.(6.3 / 13, 5) == 6 }, "Start hysteresis at a zone edge", [~snapZone.(6.05 / 13, 5), ~snapZone.(6.3 / 13, 5)]);
~t.([0.625, 0.65, 0.6, 0.375, 0.4, 1.0, 0.0].collect(~snapModeOf) == [0, 1, -1, 0, 1, 15, -15], "Speed modes: each click = 0, 0.025 a step", [0.625, 0.65, 0.6, 0.375, 0.4, 1.0, 0.0].collect(~snapModeOf));
~t.([0.6, 0.6 + (1/60), 0.6 - (1/60), 0.8, 0.6 + (7/60)].collect(~snapRootOf) == [0, 1, 11, 0, 7], "root from V/oct (click = C)", [0.6, 0.6 + (1/60), 0.6 - (1/60), 0.8, 0.6 + (7/60)].collect(~snapRootOf));
~t.(~snapGlideOf.(0) == 0 and: { (~snapGlideOf.(1) - 2).abs < 1e-6 } and: { ~snapGlideOf.(0.5) > 0.05 }, "glide: CCW at once, CW 2 s", [~snapGlideOf.(0), ~snapGlideOf.(0.5), ~snapGlideOf.(1)]);
~t.(~snapSplitOf.(0) == 0 and: { (~snapSplitOf.(0.03) - 30).abs < 1e-3 } and: { (~snapSplitOf.(1) - 2000).abs < 1e-3 }, "split: CCW off, 30 Hz .. 2 kHz", [~snapSplitOf.(0), ~snapSplitOf.(0.5), ~snapSplitOf.(1)]);
~t.(~snapTuneOf.(0.5) == 0 and: { ~snapTuneOf.(0.52) == 0 } and: { (~snapTuneOf.(1) - 50).abs < 1e-6 } and: { (~snapTuneOf.(0) + 50).abs < 1e-6 }, "fine tune: noon dead zone, +-50 cents", [~snapTuneOf.(0), ~snapTuneOf.(0.52), ~snapTuneOf.(1)]);

~snapReset.value;
~c = ~snapHandle.(\pitch, 0.6 + (2/60), 10);
~t.(~has.(~c, \root, 2), "V/oct moves the root at once (no Reset pulses)", ~c);
~snapHandle.(\reset, 1, 20); ~snapHandle.(\reset, 0, 20.01);
~c = ~snapHandle.(\pitch, 0.6 + (5/60), 20.5);
~t.(~c.indexOf(\root).isNil, "after a Reset pulse V/oct waits for the next pulse", ~c);
~c = ~snapHandle.(\sample, 0, 20.512);
~t.(~has.(~c, \root, 5), "the pulse's sample (12 ms later) takes the root", ~c);
~c = ~snapHandle.(\pitch, 0.6 + (9/60), 23);
~t.(~has.(~c, \root, 9), "no pulse for 2 s: V/oct live again", ~c);
~c = ~snapHandle.(\speed, 0.65, 24);
~t.(~has.(~c, \mask, 1709), "Speed one zone right: major -> dorian", ~c);
~snapHandle.(\speed, 0.625, 24);
~c = ~snapHandle.(\start, 3.5 / 13, 24);
~t.(~has.(~c, \mask, 2477), "Start zone 4 = harmonic minor", ~c);
~c = ~snapHandle.(\start, 8.5 / 13, 24);
~t.(~has.(~c, \mask, 145), "Start zone 9 = major chord", ~c);
~c = ~snapHandle.(\record, 1, 25);
~t.(~has.(~c, \harmonic, 0), "Record = raw (harmonic lock off)", ~c);
~c = ~snapHandle.(\freeze, 1, 25);
~t.(~has.(~c, \freeze, 1), "Freeze = hold", ~c);
~c = ~snapHandle.(\filestate, 1, 25);
~t.(~has.(~c, \bypass, 1), "File held = bypass", ~c);
~c = ~snapHandle.(\source, 1, 25);
~t.(~has.(~c, \fft, 2048), "Source = FFT 2048", ~c);
~c = ~snapHandle.(\source, 0, 25);
~t.(~has.(~c, \fft, 4096), "Source off = FFT 4096", ~c);
~c = ~snapHandle.(\source, 0, 25);
~t.(~c.isEmpty, "a repeated value changes nothing (the 1 s resend)", ~c);
~c = ~snapHandle.(\density, 0.3, 25) ++ ~snapHandle.(\size, 1, 25) ++ ~snapHandle.(\window, 1, 25) ++ ~snapHandle.(\overlap, 0.2, 25) ++ ~snapHandle.(\blend, 0.4, 25);
~t.(~has.(~c, \strength, 0.3) and: { ~has.(~c, \glide) } and: { ~has.(~c, \split) } and: { ~has.(~c, \transients, 0.2) } and: { ~has.(~c, \mix, 0.4) }, "Density / Size / Window / Overlap / Blend reach the synth", ~c);
~c = ~snapHandle.(\window_alt, 0.8, 26) ++ ~snapHandle.(\window_alt, 0.81, 26);
~t.(~c.indexOf(\tune).isNil, "alt Window: a stored value does nothing (pickup)", ~c);
~c = ~snapHandle.(\window_alt, 0.9, 26);
~t.(~has.(~c, \tune) and: { (~c[~c.indexOf(\tune) + 1] - ~snapTuneOf.(0.9)).abs < 1e-6 }, "alt Window: once it moves, fine tune", ~c);

// the performance score: what the running patch would send, from its own ~snapHandle
~snapReset.value;
[[\start, 1.5 / 13], [\pitch, 0.6], [\density, 1], [\size, 0], [\window, 0], [\overlap, 0.5], [\blend, 1],
	[\speed, 0.625]].do { |p| ~snapHandle.(p[0], p[1], 0) };
~defs = ~snapDefs.value;
~nset = { |t, node, changes| var set = [];
	changes.pairsDo { |k, v| if(k != \fft, { set = set ++ [k, v] }) };
	[t, [\n_set, node] ++ set] };
~score = [[0.0, [\d_recv, ~defs[0].asBytes], [\d_recv, ~defs[1].asBytes],
	[\s_new, \snap4096, 1000, 0, 0] ++ ~snapArgs.value ++ [\fadein, 0]]];
~score = ~score.add(~nset.(1.5, 1000, ~snapHandle.(\pitch, 0.6 + (1/60), 1.5)));
~score = ~score.add(~nset.(2.5, 1000, ~snapHandle.(\freeze, 1, 2.5)));
~score = ~score.add(~nset.(4.0, 1000, ~snapHandle.(\freeze, 0, 4.0)));
~c = ~snapHandle.(\source, 1, 5.0);
~t.(~has.(~c, \fft, 2048), "score: Source asks for the FFT swap", ~c);
~a = ~snapArgs.value; ~a[~a.indexOf(\freeze) + 1] = 0;
~score = ~score.add([5.0, [\s_new, \snap2048, 1001, 0, 0] ++ ~a ++ [\fadein, 2048 / 48000]]);
~score = ~score.add([5.0 + (2048 / 48000), [\n_set, 1000, \gate, 0]]);
~score = ~score.add(~nset.(6.5, 1001, ~snapHandle.(\filestate, 1, 6.5)));
~score = ~score.add([7.6, [\c_set, 0, 0]]);
Score(~score).writeOSCFile("%(dir)s/score_patch.osc");
("SNAPT DONE " ++ ~bad).postln;
~bad.exit;
)
"""


LIVE = r"""(
Server.local.options.numInputBusChannels = 2;
Server.local.options.numOutputBusChannels = 2;
s = Server.default;
("SNAPL port " ++ thisProcess.openUDPPort(3000)).postln;
OSCdef(\snapl_quit, { ("SNAPL state " ++ ~snapArgs.value).postln; "SNAPL done".postln; s.quit;
	AppClock.sched(1, { 0.exit }) }, '/snapl/quit', recvPort: 3000);
"%(patch)s".load;
)
"""


def live_test(work):
    """The patch live in the PC's sclang (Windows scsynth: no SpecSnap plugin there, so the synth itself fails),
    every control sent through the firmware's OSC encoder: the boot, the handlers and the FFT swap run without an
    sclang error, and the state ends where the controls put it."""
    import threading
    import time
    import socket
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.join(st.REPO, "firmware", "src", "QB_Nebulae_V2", "Code", "nebulae"))
    import scsender
    scd = os.path.join(work, "live.scd")
    conf = os.path.join(work, "sclang_conf.yaml")
    with open(scd, "w") as f:
        f.write(LIVE % {"patch": PATCH.replace("\\", "/")})
    env = dict(os.environ, PATH=st.SC_DIR + os.pathsep + os.environ.get("PATH", ""))
    proc = subprocess.Popen([st.SCLANG, "-l", conf, scd], cwd=st.SC_DIR, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = []
    threading.Thread(target=lambda: [lines.append(l.rstrip()) for l in proc.stdout], daemon=True).start()

    def wait_for(text, timeout):
        end = time.time() + timeout
        while time.time() < end:
            if any(text in l for l in lines):
                return True
            time.sleep(0.05)
        return False

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        check(wait_for("10_sc_snap running", 60), "live: the patch boots on the PC")
        for name, v in [("start", 10.5 / 13), ("pitch", 0.6 + 4 / 60.0), ("density", 0.8), ("size", 0.5),
                        ("window", 0.4), ("overlap", 0.6), ("blend", 0.9), ("speed", 0.65), ("record", 1),
                        ("freeze", 1), ("source", 1), ("filestate", 1), ("filestate", 0), ("reset", 1),
                        ("reset", 0)]:
            sock.sendto(scsender.osc_message("/neb/" + name, v), ("127.0.0.1", 3000))
            time.sleep(0.05)
        check(wait_for("SNAP fft 2048", 5), "live: Source swaps to FFT 2048")
        time.sleep(0.5)
        sock.sendto(scsender.osc_message("/snapl/quit", 0), ("127.0.0.1", 3000))
        wait_for("SNAPL done", 10)
    finally:
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
    state = next((l for l in lines if l.startswith("SNAPL state")), "")
    print("     | " + state[:200])
    # (OSC floats are float32: 0.9 arrives as 0.89999997...)
    want = ["mask, 161", "root, 4", "strength, 0.8", "transients, 0.6", "mix, 0.8999", "harmonic, 0", "freeze, 1",
            "bypass, 0"]
    # Start zone 11 = sus4 (161); Speed one zone right rotates it: 0 5 7 -> 0 2 7 (133)
    want[0] = "mask, 133"
    missing = [w for w in want if w not in state]
    check(not missing, "live: the state after the controls (sus4 mode 2, root E, raw, held, ...)", missing)
    bad = [l for l in lines if "ERROR" in l and "not found" not in l and "not installed" not in l]
    check(not bad, "live: no sclang errors (the missing Windows plugin aside)", bad[:3])


def main():
    work = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="sc_snap_patch_")
    os.makedirs(work, exist_ok=True)
    print("work dir:", work)
    scd = os.path.join(work, "logic.scd")
    conf = os.path.join(work, "sclang_conf.yaml")
    with open(scd, "w") as f:
        f.write(LOGIC % {"patch": PATCH.replace("\\", "/"), "dir": work.replace("\\", "/")})
    with open(conf, "w") as f:
        f.write(st.CONF % st.CLASSES.replace("\\", "/"))
    env = dict(os.environ, PATH=st.SC_DIR + os.pathsep + os.environ.get("PATH", ""))
    r = subprocess.run([st.SCLANG, "-l", conf, scd], cwd=st.SC_DIR, env=env, capture_output=True, text=True,
                       timeout=120, errors="replace")
    out = r.stdout + r.stderr
    lines = [l for l in out.splitlines() if l.startswith("SNAPT")]
    for l in lines:
        if l.startswith("SNAPT ok") or l.startswith("SNAPT FAIL"):
            ok = l.startswith("SNAPT ok")
            what, _, val = l[10:].partition(" | ")
            check(ok, "logic: " + what.strip(), val[:60])
    done = any(l.startswith("SNAPT DONE") for l in lines)
    errs = [l for l in out.splitlines() if "ERROR" in l]
    check(done and not errs, "logic: the patch loads in sclang 3.10.4 without errors", errs[:2])
    if not done:
        print(out[-3000:])
        return 1

    # the performance through the module's scsynth: 470 Hz, then 600 Hz from 3 s
    n = int(SR * 7.6)
    t = np.arange(n) / SR
    f = np.where(t < 3.0, 470.0, 600.0)
    ph = np.cumsum(2 * np.pi * f / SR)
    x = (0.4 * np.sin(ph)).astype(np.float32)
    st.write_wav(os.path.join(work, "in_patch.wav"), np.stack([x, x], axis=1))
    out, log = st.render(work, "patch", [], "score_patch.osc", "in_patch.wav")
    st.results.clear()
    if out is None:
        check(False, "performance: rendered")
        return 1
    y = out[:, 0].astype(np.float64)
    check(np.isfinite(y).all(), "performance: rendered, finite")

    def at(a, b, want, what):
        fr = st.zc_freq(y[int(a * SR):int(b * SR)])
        c = 1200 * np.log2(fr / want)
        check(abs(c) < 2, "performance: %s (%.2f Hz, cents)" % (what, want), "%.3f" % c)

    at(0.6, 1.4, 493.883, "C major: 470 -> B4")
    at(1.9, 2.4, 466.164, "V/oct root 1 (Db major) -> Bb4")
    at(3.2, 3.9, 466.164, "Freeze: Bb4 held after the input moved to 600 Hz")
    at(4.4, 4.9, 622.254, "let go: live, 600 in Db major -> Eb5")
    at(5.4, 6.3, 622.254, "Source: FFT 2048, still Eb5")
    at(6.75, 7.5, 600.0, "File held: bypass, the plain 600 Hz")
    steady = np.sqrt(np.mean(y[int(4.4 * SR):int(4.9 * SR)] ** 2))
    win = [np.sqrt(np.mean(y[i:i + 480] ** 2)) for i in range(int(5.0 * SR), int(5.4 * SR), 480)]
    # a single pure tone through two synths with unrelated phases can dip briefly at one unlucky phase (seen: 0.45
    # with linear fades); the bound is "no dropout"
    check(min(win) > 0.25 * steady, "performance: the FFT swap has no dropout (lowest 10 ms vs steady)",
          "%.2f" % (min(win) / steady))
    hold = np.sqrt(np.mean(y[int(3.2 * SR):int(3.9 * SR)] ** 2))
    live = np.sqrt(np.mean(y[int(1.9 * SR):int(2.4 * SR)] ** 2))
    check(abs(20 * np.log10(hold / live)) < 1.5, "performance: the hold keeps the level (dB)",
          "%.2f" % (20 * np.log10(hold / live)))
    check(np.max(np.abs(y)) < 1.0, "performance: below the limiter's ceiling", "%.3f" % np.max(np.abs(y)))
    live_test(work)
    bad = results.count(False)
    print("%s: %d of %d failed" % ("FAILED" if bad else "PASSED", bad, len(results)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
