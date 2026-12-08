#!/usr/bin/env python3
"""Live test of 11_sc_radio's sclang side (SC 3.10.4 on the PC, real time), driven by the firmware's own OSC sender.

  python tools/sc_radio_live_test.py

Run 1, the radio folder (3 station WAVs, one mono, one 44.1 kHz):
  - the patch finds the 3 files and loads them all (8 slots);
  - File: seek to the next station up the dial, twice;
  - Reset: a random station other than the one tuned;
  - Source: the live input on and off;
  - Record on, 1.5 s, off: a recorded station of about 1.5 s in slot 4;
  - Speed off centre for 1 s: the scan moves the dial; Speed back, Start turned: the knob takes over again;
  - the CPU (scsynth's average on the PC, for the record).
Run 2, the fallback: an empty radio folder, and a root with radio_b.wav and other.wav: only radio_b.wav is a station.
"""
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.dont_write_bytecode = True              # no .pyc in firmware/src (it would be packaged)
sys.path.insert(0, os.path.join(ROOT, "firmware", "src", "QB_Nebulae_V2", "Code", "nebulae"))
import sc_nrt_tests as N   # noqa: E402
import sctest              # noqa: E402
import scsender            # noqa: E402

PATCH = os.path.join(ROOT, "sc", "11_sc_radio.scd").replace("\\", "/")
BASE = os.path.join(N.OUT, "radio_live").replace("\\", "/")
WRAP = """(
Server.local.options.numInputBusChannels = 2;
Server.local.options.numOutputBusChannels = 2;
s = Server.default;
("NEBTEST port " ++ thisProcess.openUDPPort(3000)).postln;
~radioDir = "%s";
~radioAudioDir = "%s";
OSCdef(\\nebtest_cpu, { ("NEBTEST cpu " ++ s.avgCPU.round(0.1) ++ " peak " ++ s.peakCPU.round(0.1)).postln },
    '/nebtest/cpu', recvPort: 3000);
OSCdef(\\nebtest_off, { ("NEBTEST offset " ++ ~offset.round(0.0001)).postln }, '/nebtest/off', recvPort: 3000);
"%s".load;
)
"""
FAILS = []


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def tone(f, sec, sr, ch):
    t = np.arange(int(sec * sr)) / sr
    x = (0.3 * np.sin(2 * np.pi * f * t)).astype(np.float32)
    return [x] * ch


def write(path, chans, sr):
    import wave
    data = np.stack(chans, axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(len(chans))
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(data, -1, 1) * 32767).astype("<i2").tobytes())


def setup():
    for d in ("radio", "root", "empty", "root2"):
        os.makedirs(BASE + "/" + d, exist_ok=True)
        for f in os.listdir(BASE + "/" + d):
            os.remove(BASE + "/" + d + "/" + f)
    write(BASE + "/radio/a_440.wav", tone(440, 8, 48000, 2), 48000)
    write(BASE + "/radio/b_660_mono.wav", tone(660, 8, 48000, 1), 48000)
    write(BASE + "/radio/c_990_44k.wav", tone(990, 8, 44100, 2), 44100)
    write(BASE + "/root2/radio_b.wav", tone(500, 5, 48000, 2), 48000)
    write(BASE + "/root2/other.wav", tone(700, 5, 48000, 2), 48000)


def run(radio_dir, audio_dir, actions):
    fd, w = tempfile.mkstemp(suffix=".scd")
    with os.fdopen(fd, "w") as f:
        f.write(WRAP % (radio_dir, audio_dir, PATCH))
    env = dict(os.environ, PATH=sctest.SC_DIR + os.pathsep + os.environ.get("PATH", ""))
    p = subprocess.Popen([sctest.SCLANG, w], cwd=sctest.SC_DIR, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace")
    lines = []
    th = threading.Thread(target=lambda: [lines.append(l.rstrip()) for l in p.stdout], daemon=True)
    th.start()
    end = time.time() + 60
    while time.time() < end and not any("all stations loaded" in l for l in lines):
        time.sleep(0.1)
    sock = scsender.ScSend()

    def send(name, v):
        sock.sock.sendto(scsender.osc_message("/neb/" + name, v), (sock.host, sock.sport))

    try:
        time.sleep(1.2)                     # past the patch's 1 s edge guard
        for name, v in [("source", 0), ("record", 0), ("filestate", 0), ("start", 0.1875), ("size", 0.5)]:
            send(name, v)
        time.sleep(0.3)
        actions(send)
        time.sleep(1.0)
    finally:
        sock.close()
        p.kill()
        subprocess.run(["taskkill", "/F", "/IM", "scsynth.exe"], capture_output=True)
        th.join(2)
        os.remove(w)
    return lines


def press(send, name):
    send(name, 1)
    time.sleep(0.15)
    send(name, 0)
    time.sleep(0.5)


def run1(send):
    press(send, "filestate")
    press(send, "filestate")
    send("reset", 1)
    time.sleep(0.1)
    send("reset", 0)
    time.sleep(0.5)
    send("source", 1)
    time.sleep(0.5)
    send("source", 0)
    time.sleep(0.5)
    send("record", 1)
    time.sleep(1.5)
    send("record", 0)
    time.sleep(1.0)
    send("cpu", 0)
    sockless = scsender.osc_message("/nebtest/cpu", 0)
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.sendto(sockless, ("127.0.0.1", 3000))
    s.close()
    time.sleep(0.3)
    q = scsender.osc_message("/nebtest/off", 0)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.sendto(q, ("127.0.0.1", 3000))        # the offset the jumps left
    time.sleep(0.2)
    send("speed", 0.625)                    # on the click (carried over from another instrument): still
    time.sleep(1.0)
    s.sendto(q, ("127.0.0.1", 3000))
    time.sleep(0.2)
    send("speed", 0.75)                     # past the click: kd = 2 -> 0.036 dial widths a second
    time.sleep(1.0)
    send("speed", 0.5)
    time.sleep(0.2)
    s.sendto(q, ("127.0.0.1", 3000))
    time.sleep(0.3)
    send("start", 0.25)                     # the knob turned: it takes over again
    time.sleep(0.5)
    s.sendto(q, ("127.0.0.1", 3000))
    s.close()
    time.sleep(0.3)


def main():
    setup()
    print("[folder]")
    lines = run(BASE + "/radio", BASE + "/root", run1)
    errs = [l for l in lines if "ERROR" in l or "FAILURE" in l]
    check(not errs, "no sclang errors" + ("" if not errs else ": " + errs[0]))
    check(any("running (3 files, 8 slots)" in l for l in lines), "3 files found, 8 slots")
    st = [l for l in lines if l.startswith("sc_radio station ")]
    check(len(st) == 3 and "b_660_mono.wav" in st[1] and "(8.0 s)" in st[2],
          "all 3 loaded (mono and 44.1 kHz too): " + " | ".join(st))
    tuned = [int(m) for m in re.findall(r"sc_radio tuned to slot (\d+)", "\n".join(lines))]
    check(tuned[:2] == [2, 3], "File from slot 1: slot 2, then slot 3 (%s)" % tuned[:2])
    check(len(tuned) == 3 and tuned[2] in (1, 2), "Reset on slot 3: a random other station (%s)" % tuned[2:])
    check(any("live input on" in l for l in lines) and any("live input off" in l for l in lines), "Source on, off")
    rec = [l for l in lines if "recorded station" in l]
    m = re.search(r"slot (\d+) \(([\d.]+) s\)", rec[0]) if rec else None
    check(m is not None and m.group(1) == "4" and 1.2 <= float(m.group(2)) <= 1.9,
          "Record 1.5 s: a station in slot 4 (%s)" % (rec[0] if rec else "none"))
    offs = [float(v) for v in re.findall(r"NEBTEST offset (\S+)", "\n".join(lines))]
    check(len(offs) == 4 and offs[1] == offs[0] and offs[2] != offs[1] and offs[3] == 0,
          "Speed on the click: still (offset %s -> %s); past it the scan moved the dial (%s); turning Start took "
          "over again (%s)" % tuple((offs + [None] * 4)[:4]))
    cpu = [l for l in lines if l.startswith("NEBTEST cpu")]
    print("  info " + (cpu[0] if cpu else "no CPU reading") + " (PC, %)")
    print("[fallback]")
    lines = run(BASE + "/empty", BASE + "/root2", lambda send: None)
    st = [l for l in lines if l.startswith("sc_radio station ")]
    check(any("running (1 files, 6 slots)" in l for l in lines) and len(st) == 1 and "radio_b.wav" in st[0],
          "empty radio folder: only the root's radio_b.wav (%s)" % st)
    print(f"\n{len(FAILS)} failure(s)" + ("".join("\n  " + f for f in FAILS) if FAILS else ""))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
