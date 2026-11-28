#!/usr/bin/env python3
"""SpecSnap (sc/ugens/specsnap) through the module's own scsynth: NRT renders of the ARM plugin under qemu.

  python tools/sc_snap_tests.py [workdir]

Needs (docs/SC_SNAP.md, "Test bench"):
  - firmware/dist/specsnap/SpecSnap.so from tools/specsnap_build.sh (WSL);
  - WSL: ~/sc_linkcheck (the SC runtime's scsynth, libscsynth and stock plugins) and ~/armroot (tools/armroot.py:
    the module's own libraries from the SD image), qemu-arm-static;
  - the PC's sclang 3.10.4, for the SynthDefs and the score (the class comes from the repo, nothing is installed).
Renders:
  main    4096 (mix 1, then 0 at 2 s) on outs 0-1 and 2048 on outs 2-3: wet = input delayed n, dry bit-exact;
  pitch   a different sine per side through SpecSnap with C major, then root 1 by n_set: their notes (1 cent);
  clicks  sine + clicks vs the sine alone, transients 1 then 0 (n_set): the clicks stay sharp, then smear;
  lowmem  -m 330 KB: the 4096 unit can't get its memory and passes through (no delay), the 2048 unit still runs.
Then sc/10_sc_snapcheck.scd (the hardware check patch) runs live on the PC, driven by OSC as the firmware sends it.
"""
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SC_DIR = r"C:\Program Files\SuperCollider-3.10.4"
SCLANG = os.path.join(SC_DIR, "sclang.exe")
CLASSES = os.path.join(REPO, "sc", "ugens", "specsnap", "classes")
PLUGIN = os.path.join(REPO, "firmware", "dist", "specsnap", "SpecSnap.so")
WSL_HOME = "/home/andy"
SR = 48000
SECONDS = 4.0
results = []


def wsl_path(p):
    p = os.path.abspath(p).replace("\\", "/")
    return "/mnt/" + p[0].lower() + p[2:]


def check(ok, what, value=""):
    results.append(ok)
    print("%s %-62s %s" % ("ok  " if ok else "FAIL", what, value))


def write_wav(path, data):
    """float32 WAV, data shape (frames, channels)."""
    data = np.asarray(data, dtype="<f4")
    frames, ch = data.shape
    body = data.tobytes()
    fmt = struct.pack("<HHIIHH", 3, ch, SR, SR * ch * 4, ch * 4, 32)
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(body)) + b"WAVE")
        f.write(b"fmt " + struct.pack("<I", len(fmt)) + fmt)
        f.write(b"data" + struct.pack("<I", len(body)) + body)


def read_wav(path):
    with open(path, "rb") as f:
        raw = f.read()
    assert raw[:4] == b"RIFF" and raw[8:12] == b"WAVE", path
    i, ch, bits, tag, data = 12, 0, 0, 0, None
    while i + 8 <= len(raw):
        cid, size = raw[i:i + 4], struct.unpack("<I", raw[i + 4:i + 8])[0]
        if cid == b"fmt ":
            tag, ch = struct.unpack("<HH", raw[i + 8:i + 12])
            bits = struct.unpack("<H", raw[i + 22:i + 24])[0]
            if tag == 0xFFFE:
                tag = struct.unpack("<H", raw[i + 32:i + 34])[0]
        elif cid == b"data":
            data = raw[i + 8:i + 8 + size]
        i += 8 + size + (size & 1)
    assert tag == 3 and bits == 32, "expected float32 WAV: %s" % path
    return np.frombuffer(data, dtype="<f4").reshape(-1, ch)


SCORE_SCD = r"""
(
var dir = "%(dir)s";
var mk = { |name, n, out|
	SynthDef(name, { |mix = 1|
		var in = SoundIn.ar([0, 1]);
		Out.ar(out, SpecSnap.ar(in[0], in[1], strength: 0, mix: mix, fftSize: n));
	})
};
var d1 = mk.(\snap4096, 4096, 0), d2 = mk.(\snap2048, 2048, 2);
// pitch: the controls as a patch would drive them (n_set), FFT 4096 on outs 0-1
var dp = SynthDef(\snapPitch, { |mask = 2741, root = 0, strength = 1|
	var in = SoundIn.ar([0, 1]);
	Out.ar(0, SpecSnap.ar(in[0], in[1], mask, root, strength));
});
var score = Score([
	[0.0, [\d_recv, d1.asBytes], [\d_recv, d2.asBytes],
		[\s_new, \snap4096, 1000, 0, 0], [\s_new, \snap2048, 1001, 0, 0]],
	[2.0, [\n_set, 1000, \mix, 0]],
	[%(seconds)s, [\c_set, 0, 0]]
]);
// clicks: the same SpecSnap on sine + clicks (in 0-1 -> out 0-1) and on the sine alone (in 2-3 -> out 2-3)
var mkc = { |name, inb, outb|
	SynthDef(name, { |tr = 1|
		var in = In.ar(NumOutputBuses.ir + inb, 2);
		Out.ar(outb, SpecSnap.ar(in[0], in[1], 4095, 0, 1, tr));
	})
};
var dc1 = mkc.(\snapClicks, 0, 0), dc2 = mkc.(\snapClicksRef, 2, 2);
var clicks = Score([
	[0.0, [\d_recv, dc1.asBytes], [\d_recv, dc2.asBytes],
		[\s_new, \snapClicks, 1000, 0, 0], [\s_new, \snapClicksRef, 1001, 0, 0]],
	[2.0, [\n_set, 1000, \tr, 0], [\n_set, 1001, \tr, 0]],
	[%(seconds)s, [\c_set, 0, 0]]
]);
var pitch = Score([
	[0.0, [\d_recv, dp.asBytes], [\s_new, \snapPitch, 1000, 0, 0]],
	[2.0, [\n_set, 1000, \root, 1]],
	[%(seconds)s, [\c_set, 0, 0]]
]);
score.writeOSCFile(dir ++ "/score.osc");
pitch.writeOSCFile(dir ++ "/score_pitch.osc");
clicks.writeOSCFile(dir ++ "/score_clicks.osc");
("SNAP SCORE OK " ++ SpecSnap.latency(4096)).postln;
0.exit;
)
"""

CONF = """includePaths:
    - %s
excludePaths:
    []
postInlineWarnings: false
excludeDefaultPaths: false
"""


def make_score(work):
    scd = os.path.join(work, "score.scd")
    conf = os.path.join(work, "sclang_conf.yaml")
    with open(scd, "w") as f:
        f.write(SCORE_SCD % {"dir": work.replace("\\", "/"), "seconds": SECONDS})
    with open(conf, "w") as f:
        f.write(CONF % CLASSES.replace("\\", "/"))
    env = dict(os.environ, PATH=SC_DIR + os.pathsep + os.environ.get("PATH", ""))
    r = subprocess.run([SCLANG, "-l", conf, scd], cwd=SC_DIR, env=env, capture_output=True, text=True,
                       timeout=120, errors="replace")
    out = r.stdout + r.stderr
    ok = "SNAP SCORE OK 4096" in out and os.path.isfile(os.path.join(work, "score.osc"))
    check(ok, "sclang: SpecSnap class compiles, SynthDefs and score written")
    if not ok:
        print(out[-3000:])
    return ok


def render(work, name, extra, score="score.osc", inp="in.wav", inputs=2):
    plugdir = os.path.join(work, "plugins")
    os.makedirs(plugdir, exist_ok=True)
    with open(PLUGIN, "rb") as a, open(os.path.join(plugdir, "SpecSnap.so"), "wb") as b:
        b.write(a.read())
    bundle = WSL_HOME + "/sc_linkcheck/bundle"
    out = os.path.join(work, name + ".wav")
    if os.path.exists(out):
        os.remove(out)
    cmd = ["wsl", "-u", "andy", "--", "qemu-arm-static", "-L", WSL_HOME + "/armroot",
           "-E", "LD_LIBRARY_PATH=" + bundle, bundle + "/scsynth",
           "-N", wsl_path(os.path.join(work, score)), wsl_path(os.path.join(work, inp)), wsl_path(out),
           str(SR), "WAV", "float", "-i", str(inputs), "-o", "4", "-z", "64",
           "-U", WSL_HOME + "/sc_linkcheck/plugins:" + wsl_path(plugdir)] + extra
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    log = (r.stdout + r.stderr).decode("utf-8", "replace").replace("\0", "")
    with open(os.path.join(work, name + ".log"), "w") as f:
        f.write(log)
    ok = r.returncode == 0 and os.path.isfile(out)
    check(ok, "%s: the module's scsynth (qemu) rendered with SpecSnap.so" % name, "rc=%s" % r.returncode)
    if not ok:
        print(log[-3000:])
        return None, log
    return read_wav(out), log


PATCH = os.path.join(REPO, "sc", "10_sc_snapcheck.scd")

PATCH_WRAPPER = r"""(
Server.local.options.numInputBusChannels = 2;
Server.local.options.numOutputBusChannels = 2;
s = Server.default;
("SNAPTEST port " ++ thisProcess.openUDPPort(3000)).postln;
("SNAPTEST compiles " ++ File.readAllString("%(patch)s").compile.notNil).postln;
~snapLog = "%(log)s";
~snapWriteFile = true;
OSCdef(\snaptest_quit, { "SNAPTEST done".postln; s.quit; AppClock.sched(1, { 0.exit }) }, '/snaptest/quit',
	recvPort: 3000);
"%(patch)s".load;
// the stick command the module would run, for a log in WSL's /tmp (cmd_test)
AppClock.sched(0.5, {
	var keep = ~snapLog;
	~snapLog = "/tmp/snapcmd_test/log/snapcheck.txt";
	File.use("%(cmd)s", "w", { |f| f.write(~snapCmd.("it's a \"test\" | 50%% $HOME `x` ; done")) });
	~snapLog = keep;
	nil
});
)
"""

CMD_TEST = r"""#!/bin/sh
# runs the check patch's stick command with stub mount/umount (and grep for the already-mounted case)
T=/tmp/snapcmd_test
chmod -R u+w $T 2>/dev/null; rm -rf $T && mkdir -p $T/bin $T/bin2 $T/log
printf '#!/bin/sh\necho "mount $*" >> %(t)s/calls\n' > $T/bin/mount
printf '#!/bin/sh\necho "umount $*" >> %(t)s/calls\n' > $T/bin/umount
cp $T/bin/mount $T/bin/umount $T/bin2/
printf '#!/bin/sh\nexit 0\n' > $T/bin2/grep
chmod +x $T/bin/* $T/bin2/*
CMD="$1"
PATH=$T/bin:$PATH sh "$CMD"; echo "case1 rc=$?"
echo "case1 calls: $(tr '\n' ',' < $T/calls)"; echo "case1 file: $(cat $T/log/snapcheck.txt)"
rm -f $T/calls
PATH=$T/bin2:$PATH sh "$CMD"; echo "case2 rc=$?"
echo "case2 calls: $(tr '\n' ',' < $T/calls 2>/dev/null)"; echo "case2 lines: $(wc -l < $T/log/snapcheck.txt)"
rm -f $T/calls $T/log/snapcheck.txt; chmod 555 $T/log
PATH=$T/bin:$PATH sh "$CMD" 2>/dev/null; echo "case3 rc=$?"
echo "case3 calls: $(tr '\n' ',' < $T/calls)"
chmod 755 $T/log
"""


def cmd_test(work):
    """The stick write: mounts only when unmounted, unmounts only what it mounted, keeps the line verbatim, and
    reports a failed write. Run in WSL with stub mount/umount (nothing is mounted)."""
    cmd = os.path.join(work, "snapcmd.txt")
    script = os.path.join(work, "cmd_test.sh")
    if not os.path.isfile(cmd):
        check(False, "stick command: the patch wrote no command")
        return
    with open(script, "w", newline="\n") as f:
        f.write(CMD_TEST % {"t": "/tmp/snapcmd_test"})
    r = subprocess.run(["wsl", "-u", "andy", "--", "sh", wsl_path(script), wsl_path(cmd)], capture_output=True,
                       timeout=60)
    out = r.stdout.decode("utf-8", "replace").replace("\0", "")
    for l in out.splitlines():
        print("     | " + l)
    want_line = "it's a \"test\" | 50% $HOME `x` ; done"
    check("case1 rc=0" in out and "case1 calls: mount /dev/sda1 /mnt/memory,umount /mnt/memory," in out,
          "stick command: unmounted stick = mount, append, unmount")
    check("case1 file: " + want_line in out, "stick command: the line arrives verbatim (quotes, $, `, ;)")
    check("case2 rc=0" in out and "case2 calls: \n" in out + "\n" and "case2 lines: 2" in out,
          "stick command: already mounted = append only, no mount/umount")
    check("case3 rc=0" not in out and "case3 calls: mount /dev/sda1 /mnt/memory,umount /mnt/memory," in out,
          "stick command: a failed write = non-zero, and it still unmounts")


def patch_test(work):
    """10_sc_snapcheck.scd live on the PC (Windows scsynth: the class is there, the plugin is not), driven through
    the firmware's OSC encoder; checks the report lines it writes."""
    import socket
    import threading
    import time
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.join(REPO, "firmware", "src", "QB_Nebulae_V2", "Code", "nebulae"))
    import scsender
    log = os.path.join(work, "snapcheck.txt").replace("\\", "/")
    if os.path.exists(log):
        os.remove(log)
    scd = os.path.join(work, "patch_test.scd")
    conf = os.path.join(work, "sclang_conf.yaml")
    with open(scd, "w") as f:
        f.write(PATCH_WRAPPER % {"patch": PATCH.replace("\\", "/"), "log": log,
                                 "cmd": os.path.join(work, "snapcmd.txt").replace("\\", "/")})
    with open(conf, "w") as f:
        f.write(CONF % CLASSES.replace("\\", "/"))
    env = dict(os.environ, PATH=SC_DIR + os.pathsep + os.environ.get("PATH", ""))
    proc = subprocess.Popen([SCLANG, "-l", conf, scd], cwd=SC_DIR, env=env, stdout=subprocess.PIPE,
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

    def send(name, value):
        sock.sendto(scsender.osc_message("/neb/" + name, value), ("127.0.0.1", 3000))

    try:
        check(wait_for("SNAPCHECK running", 60), "patch: boots on the PC (SC 3.10.4)")
        check(any("SNAPTEST compiles true" in l for l in lines), "patch: compiles with the SpecSnap class")
        time.sleep(2.0)
        send("record", 0)       # the stored latch at load: baseline only
        send("blend", 0.5)
        send("density", 1.0)
        check(wait_for("SNAPCHECK units=8", 5), "patch: Density CW = 8 units")
        send("window", 0.7)
        send("overlap", 0.4)
        send("start", 0.3)
        send("pitch", 0.65)
        check(wait_for("SNAPCHECK scale=major", 5) and wait_for("SNAPCHECK root=3", 5),
              "patch: Start 0.3 = major, Pitch 0.65 = root 3 (Eb)")
        time.sleep(1.5)
        send("record", 1)       # press 1
        check(wait_for("SNAPCHECK report", 5), "patch: Record writes a report")
        send("source", 1)
        check(wait_for("SNAPCHECK build fft=4096 units=0", 5), "patch: Source = baseline (no SpecSnap)")
        time.sleep(2.5)
        send("record", 0)       # press 2
        time.sleep(1.0)
        send("freeze", 1)
        check(wait_for("SNAPCHECK build fft=2048", 5), "patch: Freeze = FFT 2048")
        time.sleep(0.5)
        sock.sendto(scsender.osc_message("/snaptest/quit", 0), ("127.0.0.1", 3000))
        wait_for("SNAPTEST done", 10)
    finally:
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
    with open(os.path.join(work, "patch_test.log"), "w") as f:
        f.write("\n".join(lines))
    rep = open(log).read().splitlines() if os.path.exists(log) else []
    for l in rep:
        print("     | " + l)
    check(len(rep) == 2, "patch: two presses = two report lines (the load value is ignored)", len(rep))
    if len(rep) == 2:
        check("units=8" in rep[0] and "fft=4096" in rep[0] and "class=yes" in rep[0]
              and "snap=0.7 major root 3 trans 0.4" in rep[0],
              "patch: report 1 = fft 4096, 8 units, snap 0.7 major root 3, transients 0.4, class present")
        check("fails=none" not in rep[0] and "alive=NO" in rep[0],
              "patch: report 1 shows the missing plugin (server failure, not alive)")
        check("units=0 (baseline)" in rep[1] and "alive=yes" in rep[1] and "avgCPU mean ?" not in rep[1],
              "patch: report 2 = baseline, alive, CPU figures present")
    bad = [l for l in lines if "ERROR" in l and "SpecSnap" not in l and "not found" not in l]
    check(not bad, "patch: no other sclang errors", bad[:3])


def zc_freq(x):
    """frequency from positive-going zero crossings (linear interpolation)"""
    i = np.nonzero((x[:-1] < 0) & (x[1:] >= 0))[0]
    tc = i + x[i] / (x[i] - x[i + 1])
    return (len(tc) - 1) * SR / (tc[-1] - tc[0])


def delayed(x, d):
    y = np.zeros_like(x)
    y[d:] = x[:len(x) - d]
    return y


def main():
    work = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="sc_snap_")
    os.makedirs(work, exist_ok=True)
    print("work dir:", work)
    if not os.path.isfile(PLUGIN):
        sys.exit("build first: tools/specsnap_build.sh (WSL)")
    n = int(SR * SECONDS)
    rng = np.random.default_rng(3)
    t = np.arange(n) / SR
    inp = np.stack([0.4 * rng.uniform(-1, 1, n),
                    0.4 * np.sin(2 * np.pi * 440 * t) + 0.05 * rng.uniform(-1, 1, n)], axis=1).astype(np.float32)
    inp[1000, :] = 0.9
    write_wav(os.path.join(work, "in.wav"), inp)
    if not make_score(work):
        return 1

    out, log = render(work, "main", [])
    if out is not None:
        check(out.shape[0] >= n - 64, "main: length", out.shape[0])
        check(np.isfinite(out).all(), "main: no NaN/inf")
        check("SpecSnap" not in log, "main: no SpecSnap messages in the server log")
        m = min(out.shape[0], n)
        switch = 2 * SR             # n_set mix 0 lands on this block boundary; the ramp takes one block
        for c in range(2):
            ref = delayed(inp[:m, c], 4096)
            wet = np.abs(out[:switch, c] - ref[:switch]).max()
            dry = np.abs(out[switch + 64:m, c] - ref[switch + 64:m]).max()
            check(0 < wet < 1e-5, "4096 ch%d: wet = input delayed 4096 (resynthesised, not a copy)" % c, "%.2g" % wet)
            check(dry == 0, "4096 ch%d: after mix 0 = input delayed 4096, bit-exact" % c, "%.2g" % dry)
            ref2 = delayed(inp[:m, c], 2048)
            e2 = np.abs(out[:m, 2 + c] - ref2).max()
            check(e2 < 1e-5, "2048 ch%d: wet = input delayed 2048" % c, "%.2g" % e2)
        pk = int(np.argmax(np.abs(out[:, 0])))
        check(pk == 1000 + 4096, "4096: the impulse at 1000 comes out at 1000 + 4096", pk)

    # pitch: L 450 Hz, R 590 Hz (different notes per side, far enough apart to resolve in the shared analysis);
    # C major (mask 2741) -> A4 440 / D5 587.33; at 2 s root 1 (Db major) -> Bb4 466.16 / D#5 622.25
    pin = np.stack([0.5 * np.sin(2 * np.pi * 450 * t), 0.5 * np.sin(2 * np.pi * 590 * t)], axis=1).astype(np.float32)
    write_wav(os.path.join(work, "in_pitch.wav"), pin)
    out, log = render(work, "pitch", [], "score_pitch.osc", "in_pitch.wav")
    if out is not None:
        check(np.isfinite(out).all(), "pitch: no NaN/inf")
        for c, want1, want2 in ((0, 440.0, 466.164), (1, 587.330, 622.254)):
            f1 = zc_freq(out[int(0.6 * SR):int(1.95 * SR), c])
            f2 = zc_freq(out[int(2.0 * SR) + 4096 + 2400:int(3.9 * SR), c])
            c1, c2 = 1200 * np.log2(f1 / want1), 1200 * np.log2(f2 / want2)
            check(abs(c1) < 1, "pitch ch%d: C major: %d -> %.2f Hz (cents)" % (c, 450 + 140 * c, want1), "%.3f" % c1)
            check(abs(c2) < 1, "pitch ch%d: n_set root 1 (Db major) -> %.2f Hz (cents)" % (c, want2), "%.3f" % c2)

    # clicks: transients 1 for the first 2 s, then 0 (n_set): how much of each click is smeared away from it
    sine = 0.3 * np.sin(2 * np.pi * 450 * t)
    cl = sine.copy()
    click_at = [int(SR * x) for x in (0.75, 1.25, 2.75, 3.25)]
    for c in click_at:
        cl[c] += 1.0
    cin = np.stack([cl, cl, sine, sine], axis=1).astype(np.float32)
    write_wav(os.path.join(work, "in_clicks.wav"), cin)
    out, log = render(work, "clicks", [], "score_clicks.osc", "in_clicks.wav", inputs=4)
    if out is not None:
        d = out[:, 0].astype(np.float64) - out[:, 2]
        smear = []
        for c in click_at:
            a = c + 4096
            seg = d[a - 4096:a + 4096]
            inside = np.sum(d[a - 48:a + 49] ** 2)
            smear.append(10 * np.log10((np.sum(seg ** 2) - inside) / inside))
        on, off = max(smear[:2]), min(smear[2:])
        check(on < -20, "clicks: transients 1: each click stays sharp (smear, dB)", "%.1f" % on)
        check(off > on + 10, "clicks: n_set transients 0: the clicks smear again (dB)", "%.1f" % off)
        check(abs(d[click_at[0] + 4096] - 1) < 0.1, "clicks: the click keeps its height", "%.3f" % d[click_at[0] + 4096])

    # 4096 needs 410 KB of real-time memory, 2048 230 KB (test_core prints them): a 330 KB pool fits only 2048
    out, log = render(work, "lowmem", ["-m", "330"])
    if out is not None:
        m = min(out.shape[0], n)
        check("SpecSnap: out of real-time memory" in log, "lowmem: the 4096 unit reports the failed RTAlloc")
        e = max(np.abs(out[:m, c] - inp[:m, c]).max() for c in range(2))
        check(e == 0, "lowmem: the 4096 unit passes its input through (no delay)", "%.2g" % e)
        e2 = max(np.abs(out[:m, 2 + c] - delayed(inp[:m, c], 2048)).max() for c in range(2))
        check(e2 < 1e-5, "lowmem: the 2048 unit (230 KB) still runs", "%.2g" % e2)

    patch_test(work)
    cmd_test(work)

    bad = results.count(False)
    print("%s: %d of %d failed" % ("FAILED" if bad else "PASSED", bad, len(results)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
