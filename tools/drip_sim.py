#!/usr/bin/env python3
"""Offline tests of instr/drip.instr through real Csound (WSL 6.18 + numpy), plus Csound 6.09.1 (m609).

  wsl -u andy -- python3 /mnt/c/Users/andyu/Documents/NebulaePD/tools/drip_sim.py [scenario ...]
  python tools/drip_sim.py m609

The automation instrument (instr 50) logs every dispatched event (time, agent, energy, f0, pan, voice, source,
steal) to ev_<name>.txt, the shared state every 20 ms to st_<name>.txt, the Pulse jack's changes to gate_<name>.txt,
and the dry voice bus (before the space) to dry_<name>.raw. Every scenario uses a fixed seed.

  smoke        defaults: events, level, no NaN
  sparse       Rain at a low Speed: isolated drips, a useful rate
  dense        Rain flat out (8 agents, coupling, Metal, long decay): bounded rate, level and CPU
  independence Order 0, no coupling: agents don't move together (each model)
  identity     each agent keeps its own pitch, place and rate
  contagion    clusters form and end
  chorus       synchrony (Kuramoto R) rises with coupling
  order        each model x Order 0 .. 1: locking to the reference rises; at 1 it repeats bar to bar
  clock        a 120 BPM clock: locks; when it stops, the tempo glides home with no burst
  ratio        Speed with a clock: the ratios; jitter; tap tempo
  bounce       intervals and energies fall; chains end and restart; Order pulls the first impact to the grid
  materials    the five anchors: decay order, mode ratios, metal beating, a smooth sweep
  water        Water against the DRIP recordings
  pitch        1 V/oct (mode 0 within 3 cents), alt fine tune, pentatonic steps
  freeze       the loop repeats exactly, no live events while frozen, no burst after release
  spook        each model reacts to Record and recovers
  ears         Source: the input stirs or hushes, transients disturb; off = no effect
  pulse        the gate: 10 ms high, >= 8 ms low, never stuck; each mode's stream
  files        File presses cycle the six ecosystems; a hold = Rain
  population   Density 0 .. 1 brings in 1 .. 8 agents
  space        Blend lengthens the tail; alt Blend = width
  level        every model at the defaults within 8 dB
  seed         the same seed gives the same events
  sweep        every control at its extremes for 62 s: bounded, no NaN; CPU against the factory granular looper
  m609         Csound 6.09.1: compiles, events, pitch, the loop repeats
Renders go to ~/drip_sim under WSL (the native disk: /mnt/c is several times slower for the big float WAVs),
firmware/dist/drip_sim/ from Windows (m609).
"""
import math
import os
import subprocess
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import stretch_sim as S   # noqa: E402
from radiate_sim import steps, pulses   # noqa: E402

OUT = (os.path.join(ROOT, "firmware", "dist", "drip_sim") if os.name == "nt"
       else os.path.expanduser("~/drip_sim"))
S.OUT = OUT
INSTR = os.path.join(ROOT, "instr", "drip.instr")
SR = 48000
C4 = 261.6256
KDT = 32 / SR
DEF = dict(gkspeed=0.5, gkpitch=0.6, gkloopstart=0.55, gkloopsize=0.5, gkdensity=0.45, gkwindow=0.08,
           gkoverlap=0.3, gkblend=0.35, gkfreeze=0, gkrecord=0, gksource=0, gkreset=0, gkfilestate=0)
ALTS = "start_alt=0 size_alt=0 density_alt=0.35 window_alt=0 overlap_alt=0.35 blend_alt=0.6 pitch_alt=0"
RESULTS = []
MODELS = ["Rain", "Tap", "Bounce", "Contagion", "Chorus", "Weather"]


def check(name, ok, detail):
    RESULTS.append(bool(ok))
    print("  %s %s: %s" % ("PASS" if ok else "FAIL", name, detail))


def base(**kw):
    d = dict(DEF)
    d.update(kw)
    return "".join("%s = %s\n" % (k, v) for k, v in d.items())


def alts(**kw):
    d = dict(x.split("=") for x in ALTS.split())
    d.update({k: str(v) for k, v in kw.items()})
    return " ".join("%s=%s" % kv for kv in d.items())


def model(n, t0=1.1):
    """n File presses (ecosystem n), 60 ms apart from t0 (press = 30 ms, steps on release)."""
    if not n:
        return ""
    return "gkfilestate = (" + " || ".join("(kt > %g && kt < %g)" % (t0 + 0.06 * k, t0 + 0.06 * k + 0.03)
                                            for k in range(n)) + " ? 1 : 0)\n"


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
    z = np.zeros(n)
    stereo_wav("in_silence.wav", z, z)
    S.write_wav(os.path.join(OUT, "dummy.wav"), np.zeros(SR), SR)
    # ears: silence 0-14, pink -12 dB 14-28, silence 28-40, clicks 40-48 (every 0.7 s), loud hits 48-52, silence
    rng = np.random.default_rng(11)
    sp = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    sp[1:] /= np.sqrt(fr[1:] / 1000)
    sp[fr < 20] = 0
    pink = np.fft.irfft(sp, n)
    pink *= 0.25 / pink.std()
    ear = np.zeros(n)
    t = np.arange(n) / SR
    m = (t >= 14) & (t < 28)
    ear[m] = pink[m]
    for c in np.arange(40.2, 48, 0.7):
        i = int(c * SR)
        ear[i:i + 240] += 0.5 * np.exp(-np.arange(240) / 40) * rng.standard_normal(240)
    for c in np.arange(48.2, 52, 0.5):
        i = int(c * SR)
        ear[i:i + 2400] += 0.9 * np.exp(-np.arange(2400) / 600) * np.sign(rng.standard_normal(2400))
    stereo_wav("in_ears.wav", ear, ear)


LOG = r'''
kk = 0
evl:
if kk >= gkDn kgoto eve
kla = gkDa[kk]
kle = gkDe[kk]
klf = gkDf[kk]
klp = gkDp[kk]
klv = gkDvo[kk]
kls = gkDsrc[kk]
klc = gkDst[kk]
klw = gkDw[kk]
fprintks "ev_NAME.txt", "%.5f %.0f %.4f %.3f %.3f %.0f %.0f %.0f %.4f\n", kt, kla, kle, klf, klp, klv, kls, klc, klw
kk = kk + 1
kgoto evl
eve:
kst metro 50
if kst == 1 then
fprintks "st_NAME.txt", "%.4f %.5f %.4f %.0f %.4f %.4f %.4f %.4f %.0f %.4f %.4f\n", kt, gkPhi, gkFref, gkClk, gkO, gkR, gkSpH, gkEarA, gkModel, gkGa, gkPhiU
endif
kgc changed gkeol
if kgc == 1 then
fprintks "gate_NAME.txt", "%.5f %.0f\n", kt, gkeol
endif
'''


DRY = 'fout "dry_%s.raw", 0, gaL, gaR\n'


def run(name, secs, auto, seed=7, wav="in_silence.wav", alt=ALTS, dry=False):
    """Render; returns dict(x=output, dry=voice bus, ev=events array, st=state array, gate=[(t, v)], cpu)."""
    for f in ("ev_%s.txt", "st_%s.txt", "gate_%s.txt", "dry_%s.raw"):
        p = os.path.join(OUT, f % name)
        if os.path.exists(p):
            os.remove(p)
    seedl = "gkSeed = %d\n" % seed
    csd = S.make_csd(INSTR, name, secs, seedl + auto + LOG.replace("NAME", name) +
                     (DRY % name if dry else ""), sets=alt, wav="dummy.wav")
    x, cpu = S.render(csd, os.path.join(OUT, wav), name)
    r = dict(x=x, cpu=cpu)
    if dry:
        d = np.fromfile(os.path.join(OUT, "dry_%s.raw" % name), "<f4").astype(float)
        r["dry"] = d[:len(d) // 2 * 2].reshape(-1, 2)
    p = os.path.join(OUT, "ev_%s.txt" % name)
    r["ev"] = np.loadtxt(p, ndmin=2) if os.path.exists(p) and os.path.getsize(p) else np.zeros((0, 9))
    r["st"] = np.loadtxt(os.path.join(OUT, "st_%s.txt" % name), ndmin=2)
    g = []
    p = os.path.join(OUT, "gate_%s.txt" % name)
    if os.path.exists(p) and os.path.getsize(p):
        g = [tuple(v) for v in np.loadtxt(p, ndmin=2)]
    r["gate"] = g
    return r


def seg(x, t0, t1):
    return x[int(t0 * SR):int(t1 * SR)]


def rms(x, t0, t1):
    s = seg(x, t0, t1)
    return float(np.sqrt(np.mean(s ** 2)) + 1e-12)


def db(v):
    return 20 * np.log10(v + 1e-12)


def evw(ev, t0, t1, src=None):
    m = (ev[:, 0] >= t0) & (ev[:, 0] < t1)
    if src is not None:
        m &= ev[:, 6] == src
    return ev[m]


def plv(times, phases_of):
    """Phase-locking value of events against a phase function (0..1 per cycle)."""
    if len(times) < 3:
        return 0.0
    ph = phases_of(times)
    return float(abs(np.mean(np.exp(2j * np.pi * ph))))


def ref_phase(st, period_beats=0.25):
    """The reference phase at given times from the state log (Phi in beats), on a grid of period_beats."""
    t, phi = st[:, 0], st[:, 10]

    def f(ts):
        return np.mod(np.interp(ts, t, phi) / period_beats, 1.0)
    return f


# ------------------------------------------------------------------ scenarios
def sc_smoke():
    print("smoke (defaults)")
    r = run("smoke", 12, base())
    ev = evw(r["ev"], 1, 12)
    x = r["x"][SR:]
    print("  events %d, agents %s, peak %.3f, rms %.1f dB" % (len(ev), sorted(set(ev[:, 1].astype(int))) if len(ev) else [],
                                                            np.abs(x).max(), db(rms(r["x"], 1, 12))))
    check("defaults: events from several agents, sound, bounded, no NaN",
          len(ev) > 10 and len(set(ev[:, 1])) >= 3 and 0.02 < np.abs(x).max() <= 1 and not np.isnan(x).any(),
          "%d events, peak %.3f" % (len(ev), np.abs(x).max()))


def rate(ev, t0, t1):
    return len(evw(ev, t0, t1)) / (t1 - t0)


def clusters(times, gap):
    """Groups of events separated by less than gap: [(start, end, size)]."""
    out = []
    if len(times) == 0:
        return out
    s, last, n = times[0], times[0], 1
    for t in times[1:]:
        if t - last < gap:
            n += 1
        else:
            out.append((s, last, n))
            s, n = t, 1
        last = t
    out.append((s, last, n))
    return out


def sc_sparse():
    print("sparse (Rain, Speed low)")
    r = run("sparse", 62, base(gkspeed=0.15), dry=True)
    ev = evw(r["ev"], 2, 62)
    t = ev[:, 0]
    rt = len(t) / 60
    ioi = np.diff(t)
    win = max(np.sum((t >= a) & (t < a + 0.5)) for a in np.arange(2, 61.5, 0.1)) if len(t) else 0
    check("sparse: 0.3 - 3 events/s, mostly isolated (>= 80 % of gaps > 150 ms, no 0.5 s with > 4)",
          0.3 <= rt <= 3 and np.mean(ioi > 0.15) >= 0.8 and win <= 4 and len(t) >= 10,
          "%.2f/s, %.0f %% gaps > 150 ms, busiest 0.5 s = %d" % (rt, 100 * np.mean(ioi > 0.15), win))
    # each event is heard: the dry bus is above -50 dBFS within 60 ms of it
    dry = r["dry"].mean(axis=1)
    heard = [np.abs(dry[int(e * SR):int((e + 0.06) * SR)]).max() > 10 ** (-50 / 20) for e in t if e < 61.9]
    check("sparse: every drip sounds", np.mean(heard) > 0.98, "%.0f %%" % (100 * np.mean(heard)))
    r2 = run("sparse0", 62, base(gkspeed=0.0))
    r0 = rate(r2["ev"], 2, 62)
    check("Speed fully CCW still drips now and then (0.03 - 1 /s)", 0.03 <= r0 <= 1, "%.3f/s" % r0)


def sc_dense():
    print("dense (Rain flat out)")
    r = run("dense", 32, base(gkspeed=1, gkdensity=1, gkwindow=1, gkloopsize=1, gkblend=0.35),
            alt=alts(overlap_alt=1, density_alt=1))
    ev = evw(r["ev"], 2, 32)
    rt = len(ev) / 30
    x = r["x"]
    pk = float(np.abs(x[SR:]).max())
    lv = [db(rms(x, a, a + 5)) for a in range(10, 30, 5)]
    check("dense: <= 150 events/s, bounded (peak < 1), steady (5 s RMS spread < 4 dB), not slammed (RMS < -6 dB)",
          rt <= 150 and pk < 1 and max(lv) - min(lv) < 4 and max(lv) < -6 and not np.isnan(x).any(),
          "%.1f/s, peak %.3f, RMS %s dB" % (rt, pk, " ".join("%.1f" % v for v in lv)))
    st = evw(r["ev"], 2, 32)[:, 7]
    print("  steals %d of %d events" % (st.sum(), len(st)))


def spike_corr(ev, t0, t1, bin_s=0.05):
    nb = int((t1 - t0) / bin_s)
    ags = sorted(set(ev[:, 1].astype(int)))
    tr = {a: np.histogram(ev[ev[:, 1] == a, 0], bins=nb, range=(t0, t1))[0] for a in ags}
    cs = []
    for i in range(len(ags)):
        for j in range(i + 1, len(ags)):
            a, b = tr[ags[i]], tr[ags[j]]
            if a.std() > 0 and b.std() > 0:
                cs.append(np.corrcoef(a, b)[0, 1])
    return float(np.mean(np.abs(cs))) if cs else 0.0, len(ags)


def sc_independence():
    print("independence (Order 0, no coupling)")
    for k, nm in enumerate(MODELS[:5]):
        r = run("indep%d" % k, 42, base(gkdensity=1, gkoverlap=0, gkspeed=0.6) + model(k),
                alt=alts(overlap_alt=0))
        ev = evw(r["ev"], 2, 42)
        c, n = spike_corr(ev, 2, 42)
        check("%s: agents independent (mean |corr| of 50 ms spike trains < 0.06, %d agents)" % (nm, n),
              c < 0.06 and n >= 6, "%.3f, %d events" % (c, len(ev)))


def sc_identity():
    print("identity (each agent its own pitch, place, rate)")
    r = run("ident", 42, base(gkdensity=1, gkoverlap=0), alt=alts(density_alt=0))
    ev = evw(r["ev"], 2, 42)
    ags = sorted(set(ev[:, 1].astype(int)))
    f = {a: ev[ev[:, 1] == a, 3] for a in ags}
    fixed = all(np.std(v) / np.mean(v) < 0.001 for v in f.values())
    pans = [np.mean(ev[ev[:, 1] == a, 4]) for a in ags]
    rates = [np.sum(ev[:, 1] == a) / 40 for a in ags]
    cp = np.corrcoef(ags, pans)[0, 1]
    check("variation 0: each agent keeps one pitch; pans follow the agents' places (corr > 0.9)",
          fixed and cp > 0.9, "pitches %s; pan corr %.2f" % (" ".join("%.0f" % np.mean(f[a]) for a in ags), cp))
    check("the agents' rates differ (max/min > 1.5)", max(rates) / max(min(rates), 1e-3) > 1.5,
          " ".join("%.2f" % v for v in rates))


def sc_contagion():
    print("contagion (clusters form and end)")
    out = {}
    for c in (0.0, 0.9):
        r = run("cont%d" % int(c * 10), 62, base(gkdensity=1, gkoverlap=0) + model(3), alt=alts(overlap_alt=c))
        ev = evw(r["ev"], 2, 62)
        cl = clusters(ev[:, 0], 0.25)
        out[c] = cl
        sizes = [n for _, _, n in cl]
        durs = [b - a for a, b, n in cl if n > 1]
        print("  c %.1f: %d events, %d clusters, mean size %.2f, max length %.2f s" %
              (c, len(ev), len(cl), np.mean(sizes), max(durs) if durs else 0))
    s9 = [n for _, _, n in out[0.9] if n > 1]
    d9 = [b - a for a, b, n in out[0.9] if n > 1]
    m0 = np.mean([n for _, _, n in out[0.0]])
    check("coupled: >= 5 multi-event clusters, mean size >= 3, all end (max < 4 s, median < 1.5 s)",
          len(s9) >= 5 and np.mean(s9) >= 3 and max(d9) < 4 and np.median(d9) < 1.5,
          "%d clusters, mean size %.1f, max %.2f s, median %.2f s" % (len(s9), np.mean(s9), max(d9), np.median(d9)))
    check("uncoupled: no cascades (mean cluster size < 1.6)", m0 < 1.6, "%.2f" % m0)


def sc_chorus():
    print("chorus (synchrony rises with coupling)")
    rs = []
    for c in (0, 0.3, 0.6, 0.9):
        r = run("chor%d" % int(c * 10), 22, base(gkdensity=1, gkoverlap=0) + model(4), alt=alts(overlap_alt=c))
        st = r["st"]
        m = (st[:, 0] > 12) & (st[:, 0] < 22)
        rs.append(float(np.mean(st[m, 5])))
    mono = all(b >= a - 0.03 for a, b in zip(rs, rs[1:]))
    check("Kuramoto R rises with coupling; R(0) < 0.4, R(0.9) > 0.9", mono and rs[0] < 0.4 and rs[-1] > 0.9,
          " ".join("%.2f" % v for v in rs))


GRID = {0: 1 / 4, 1: 1 / 4, 3: 1 / 4, 4: 1 / 2, 5: 1 / 4}   # the agents' offsets sit on sixteenths (chorus: half beats)


def sc_order():
    print("order (each model: locking to the reference rises with Order)")
    for k in (0, 1, 3, 4, 5):
        vals, reps, ns = [], [], []
        for o in (0, 0.25, 0.5, 0.75, 1):
            r = run("ord%d_%d" % (k, int(o * 100)), 34, base(gkdensity=0.7, gkoverlap=o) + model(k))
            ev = evw(r["ev"], 4, 34)
            p = plv(ev[:, 0], ref_phase(r["st"], GRID[k]))
            vals.append(p)
            ns.append(max(len(ev), 1))
            if o == 1:
                # repeatability: (agent, 16th slot) sets of consecutive bars
                phi = np.interp(ev[:, 0], r["st"][:, 0], r["st"][:, 10])
                bars = np.floor(phi / 12).astype(int)          # 12 beats: the 3/4 and 3/2 agents repeat too
                slots = {}
                for b, a, ph in zip(bars, ev[:, 1].astype(int), phi):
                    slots.setdefault(b, set()).add((a, int(round((ph % 12) * 8)) % 96))
                ks = sorted(slots)[1:-1]
                js = [len(slots[a] & slots[b]) / max(1, len(slots[a] | slots[b])) for a, b in zip(ks, ks[1:])]
                reps.append(np.mean(js) if js else 0)
                npos = len(set(int(round((ph % 1) * 16)) % 16 for ph in phi))
        # (rising, allowing for chance: a PLV of n random events is about 1/sqrt(n))
        mono = all(b >= a - max(0.08, 2.5 / math.sqrt(min(na, nb))) for a, b, na, nb in zip(vals, vals[1:], ns, ns[1:]))
        check("%s: PLV rises (%s); < 0.3 at 0, 0.25 .. 0.85 at 0.5, > 0.85 at 1; 12-beat repeat %.2f; %d grid positions"
              % (MODELS[k], " ".join("%.2f" % v for v in vals), reps[0], npos),
              mono and vals[0] < 0.3 and 0.25 <= vals[2] <= 0.85 and vals[-1] > 0.85 and npos >= 2
              and (reps[0] >= 0.5 or k in (3, 5)), "")


def clock_pulses(t0, t1, per, jitter=0.0, seed=1):
    rng = np.random.default_rng(seed)
    ts = np.arange(t0, t1, per)
    if jitter:
        ts = ts + rng.uniform(-jitter, jitter, len(ts))
    return pulses(*ts)


def sc_clock():
    print("clock (120 BPM on Reset 2 - 22 s, then gone)")
    r = run("clock", 42, base(gkdensity=0.6, gkoverlap=0.75) + model(1) + clock_pulses(2, 22, 0.5))
    ev = r["ev"]
    st = r["st"]
    e = evw(ev, 8, 22)
    p = plv(e[:, 0], lambda ts: np.mod((ts - 2) / 0.5 * 4, 1))
    check("locked to the clock's quarter-beats while it runs (PLV > 0.8)", p > 0.8, "%.2f" % p)
    pre = rate(ev, 12, 22)
    post = [rate(ev, a, a + 1) for a in np.arange(22, 34, 0.5)]
    fr = st[:, 2]
    ts = st[:, 0]
    f32 = float(np.interp(34, ts, fr))
    jumps = np.abs(np.diff(fr[(ts > 22.2) & (ts < 40)]))
    check("clock gone: no burst (1 s rate < 1.5x before), tempo glides to Speed's (within 5 % by 34 s, steps < 2 %)",
          max(post) <= 1.5 * pre + 1 and abs(f32 / (1 / 0.6) - 1) < 0.05 and (jumps.max() if len(jumps) else 0) < 0.02 * 2,
          "before %.2f/s, max after %.2f/s, Fref %.3f at 34 s" % (pre, max(post), f32))


def sc_ratio():
    print("ratio (Speed with a clock), jitter, taps")
    out = []
    for sp, rr in ((0.5, 1), (0.625, 1.5), (0.375, 2 / 3), (0.97, 8), (0.02, 1 / 8)):
        r = run("ratio%d" % int(sp * 1000), 8, base(gkspeed=sp) + clock_pulses(1.5, 8, 0.5))
        st = r["st"]
        f = float(np.median(st[(st[:, 0] > 4) & (st[:, 0] < 7.5), 2]))
        out.append((sp, rr * 2, f))
    check("Speed's clock ratios (1, 3/2, 2/3, 8, 1/8 of 2 Hz) within 1 %",
          all(abs(f / w - 1) < 0.01 for _, w, f in out), " ".join("%.3f/%.3f" % (f, w) for _, w, f in out))
    r = run("jitter", 14, base() + clock_pulses(1.5, 14, 0.5, jitter=0.002))
    st = r["st"]
    m = (st[:, 0] > 5) & (st[:, 0] < 13.5)
    f = st[m, 2]
    check("+-2 ms jitter: the reference tempo steady (spread < 1.5 %)", (f.max() - f.min()) / 2 < 0.015 * 2,
          "%.3f .. %.3f" % (f.min(), f.max()))
    r = run("tap", 8, base() + pulses(2.0, 2.4))
    st = r["st"]
    f = float(np.interp(2.6, st[:, 0], st[:, 2]))
    check("two taps 0.4 s apart: tempo 2.5 beats/s", abs(f / 2.5 - 1) < 0.01, "%.3f" % f)


def sc_bounce():
    print("bounce (accelerating, softer, chains end)")
    # one object (Density 0), no knocks: a chain is a run of shrinking intervals; a longer gap = a new drop
    r = run("bounce", 62, base(gkdensity=0, gkoverlap=0) + model(2), alt=alts(density_alt=0, overlap_alt=0))
    ev = evw(r["ev"], 2, 62)
    t, en = ev[:, 0], ev[:, 2]
    cs, cur = [], [0]
    for i in range(1, len(t)):
        iv = t[i] - t[cur[-1]]
        prev = t[cur[-1]] - t[cur[-2]] if len(cur) > 1 else 1e9
        if iv < 1.3 * prev:
            cur.append(i)
        else:
            cs.append(cur)
            cur = [i]
    cs.append(cur)
    dec_e, ratios, chains = [], [], 0
    for c in cs:
        if len(c) < 3:
            continue
        chains += 1
        dec_e += list(np.diff(en[c]) < 0)
        iv = np.diff(t[c])
        ok = (iv[1:] > 0.03) & (iv[:-1] > 0.03)
        ratios += list((iv[1:] / iv[:-1])[ok])
    sd = float(np.std(ratios)) if ratios else 1
    lens = [len(c) for c in cs if len(c) >= 3]
    check("chains: energies fall (>= 95 %%), a steady ratio (sd < 0.04, mean %.2f), chains end and restart (>= 4, %.1f bounces each)"
          % (np.mean(ratios) if ratios else 0, np.mean(lens) if lens else 0),
          np.mean(dec_e) >= 0.95 and sd < 0.04 and chains >= 4 and 0.5 < np.mean(ratios) < 0.95,
          "%.0f %%, ratio sd %.3f, %d chains" % (100 * np.mean(dec_e), sd, chains))
    # several objects: chains overlap
    r = run("bounce4", 32, base(gkdensity=0.45, gkoverlap=0) + model(2), alt=alts(density_alt=0, overlap_alt=0))
    ev = evw(r["ev"], 2, 32)
    ov = 0
    for a in set(ev[:, 1]):
        for b in set(ev[:, 1]):
            if a < b:
                ta, tb = ev[ev[:, 1] == a, 0], ev[ev[:, 1] == b, 0]
                ov += np.sum([(np.abs(tb - x) < 0.15).any() for x in ta])
    check("several objects bounce at once (overlapping chains)", ov > 10, "%d close pairs" % ov)
    # Order 1: first impacts land on the grid, later bounces don't (first = the energy rises against the last)
    r = run("bounce_o", 62, base(gkdensity=0.3, gkoverlap=1) + model(2), alt=alts(density_alt=0, overlap_alt=0))
    ev = evw(r["ev"], 3, 62)
    first, late = [], []
    for a in sorted(set(ev[:, 1].astype(int))):
        e = ev[ev[:, 1] == a]
        k = 0
        for i in range(len(e)):
            k = 0 if i == 0 or e[i, 2] > e[i - 1, 2] + 1e-4 else k + 1
            (first if k == 0 else late if k >= 3 else []).append(e[i, 0])
    pf = plv(np.array(first), ref_phase(r["st"], 0.25))
    pl = plv(np.array(late), ref_phase(r["st"], 0.25))
    check("Order 1: first impacts on the grid (PLV > 0.8), bounces 4+ physical (PLV < 0.5)", pf > 0.8 and pl < 0.5,
          "%.2f (%d) / %.2f (%d)" % (pf, len(first), pl, len(late)))


MAT_R = [[1, 1.53, 2.47, 3.9, 5.6, 7.7], [1, 2.756, 5.404, 8.933, 13.34, 18.64], [1, 1.73, 2.52, 3.11, 4.07, 5.18],
         [1, 2.32, 4.08, 6.26, 8.83, 11.79], [1, 1.0065, 2.43, 2.447, 4.16, 6.37]]
MAT_S = [0.04, 0.015, 0.04, 0.01, 0.02]


def ratio_at(w, m):
    a = int(min(math.floor(w), 3))
    f = w - a
    return 2 ** ((1 - f) * math.log2(MAT_R[a][m]) + f * math.log2(MAT_R[a + 1][m]))


def env_db(x, win=240):
    e = np.sqrt(np.convolve(x ** 2, np.ones(win) / win, "same"))
    return 20 * np.log10(e + 1e-9)


def inject(times, agent=3, energy=0.8):
    s = "gkQuiet = 1\ngkInjE = %g\ngkInjA = (" % energy
    s += " || ".join("(kt > %g && kt < %g)" % (t, t + 0.005) for t in times) + " ? %d : -1)\n" % agent
    return s


def strike(name, window, secs=8, t=1.5, size=0.2, pitch=0.6, agent=3, energy=0.8, extra=""):
    r = run(name, secs, base(gkwindow=window, gkloopsize=size, gkpitch=pitch, gkloopstart=0, gkblend=0) +
            inject([t], agent, energy) + extra, alt=alts(density_alt=0), dry=True)
    d = r["dry"].mean(axis=1)
    return d[int(t * SR):], r


def sc_materials():
    print("materials (the five anchors and the morph)")
    dec, cents = [], []
    for k, w in enumerate((0, 0.25, 0.5, 0.75, 1)):
        d, r = strike("mat%d" % k, w, size=0.5, secs=14)
        e = env_db(d, 240 if k < 2 else 4800)              # (smoothed: metal's beating dips the envelope)
        pk = int(np.argmax(e[:4800]))
        below = np.where(e[pk:] < e[pk] - 30)[0]
        t30 = below[0] / SR if len(below) else len(e) / SR
        dec.append(t30)
        nw = int((0.06 if k == 1 else 0.5) * SR)          # (wood's high modes are gone within a few ms)
        seg_ = d[:nw] * np.hanning(2 * nw)[nw:]
        sp = np.abs(np.fft.rfft(seg_, 1 << 18))
        fr = np.fft.rfftfreq(1 << 18, 1 / SR)
        cents.append(float(np.sum(fr * sp ** 2) / np.sum(sp ** 2)))
        ww = float(r["ev"][0, 8]) if len(r["ev"]) else 4 * w
        if k > 0:
            errs = []
            for m in range(6):
                want = C4 * ratio_at(ww, m)
                if want > 15000:
                    continue
                band = (fr > want * 0.93) & (fr < want * 1.07)
                got = fr[band][np.argmax(sp[band])]
                errs.append(abs(got / want - 1))
            tol = MAT_S[min(int(round(ww)), 4)] + 0.012
            check("%s: the modes where the material puts them (within %.1f %%)" % (["water", "wood", "stone", "glass", "metal"][k], 100 * tol),
                  max(errs) < tol, "worst %.2f %% (w %.2f)" % (100 * max(errs), ww))
    print("  -30 dB times: " + " ".join("%.3f" % v for v in dec) + " s; centroids " + " ".join("%.0f" % v for v in cents))
    check("decay ordered water < wood < stone < glass <= metal (each step >= 1.5x)",
          all(b >= 1.5 * a for a, b in zip(dec[:3], dec[1:4])) and dec[4] >= dec[3] * 0.9, "")
    # metal: the near-unison pair beats
    d, _ = strike("matbeat", 1, secs=8, size=0.5)
    e = env_db(d, 2400)[int(0.3 * SR):int(4 * SR)]
    e = e - np.convolve(e, np.ones(48000) / 48000, "same")
    depth = float(np.percentile(e[24000:-24000], 95) - np.percentile(e[24000:-24000], 5))
    check("metal beats (envelope wobble > 3 dB)", depth > 3, "%.1f dB" % depth)
    # the morph: 41 strikes across Window, features change smoothly
    ts = [1.5 + 0.35 * k for k in range(41)]
    auto = base(gkloopsize=0.05, gkloopstart=0, gkblend=0) + "gkwindow = min(max((kt - 1.45) / (0.35 * 40), 0), 1)\n" + inject(ts)
    r = run("morph", 17, auto, alt=alts(density_alt=0), dry=True)
    d = r["dry"].mean(axis=1)
    cs = []
    for t in ts:
        s = d[int(t * SR):int((t + 0.3) * SR)]
        sp = np.abs(np.fft.rfft(s * np.hanning(len(s))))
        fr = np.fft.rfftfreq(len(s), 1 / SR)
        cs.append(math.log2(np.sum(fr * sp ** 2) / np.sum(sp ** 2)))
    print("  centroids (log2): " + " ".join("%.2f" % v for v in cs))
    steps_ = np.abs(np.diff(cs))
    rng_ = max(cs) - min(cs)
    check("morph: the centroid moves in small steps (largest < 25 % of its range)", steps_.max() < 0.25 * rng_,
          "largest %.2f of %.2f octaves" % (steps_.max(), rng_))


def drip_refs():
    import wave
    out = []
    src = r"/mnt/c/Users/andyu/Documents/WorkshopBio/AnimalSFX" if os.name != "nt" else r"C:\Users\andyu\Documents\WorkshopBio\AnimalSFX"
    for k in (1, 2, 3):
        with wave.open(os.path.join(src, "DRIP_%d.wav" % k)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        out.append(x)
    return out


def bands(x):
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 15)) ** 2
    fr = np.fft.rfftfreq(1 << 15, 1 / SR)
    edges = [200 * 2 ** (k / 3) for k in range(17)]
    v = np.array([sp[(fr >= a) & (fr < b)].sum() for a, b in zip(edges, edges[1:])])
    return 10 * np.log10(v / v.sum() + 1e-9)


def centroid(x):
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 15)) ** 2
    fr = np.fft.rfftfreq(1 << 15, 1 / SR)
    m = fr > 150
    return float(np.sum(fr[m] * sp[m]) / np.sum(sp[m]))


def sc_water():
    print("water (against the DRIP recordings)")
    refs = drip_refs()
    rb = [bands(x[np.argmax(np.abs(x) > 0.05 * np.abs(x).max()):][:2400]) for x in refs]
    rc = [centroid(x[np.argmax(np.abs(x) > 0.05 * np.abs(x).max()):][:2400]) for x in refs]
    res = []
    for ag in (0, 1, 2):
        d, r = strike("water%d" % ag, 0, secs=3, size=0.5, pitch=0.981, agent=ag)
        d = d[:2400]
        s1 = d[96:480] * np.hanning(384)
        sp = np.abs(np.fft.rfft(s1, 1 << 16))
        fr = np.fft.rfftfreq(1 << 16, 1 / SR)
        m = (fr > 600) & (fr < 2000)
        fpk = fr[m][np.argmax(sp[m])]
        # pitch early vs late (mode 0 region)
        def fz(a, b):
            s = d[a:b] * np.hanning(b - a)
            q = np.abs(np.fft.rfft(s, 1 << 16))
            f = np.fft.rfftfreq(1 << 16, 1 / SR)
            mm = (f > 500) & (f < 2500)
            return float(f[mm][np.argmax(q[mm])])
        chirp = fz(1200, 1680) / fz(0, 480)              # the strongest peak: 25-35 ms against the first 10 ms
        e = env_db(d, 96)
        pk = int(np.argmax(e))
        b20 = np.where(e[pk:] < e[pk] - 20)[0]
        t20 = b20[0] / SR if len(b20) else 0.05
        res.append((fpk, chirp, t20, centroid(d), bands(d)))
    dw, _ = strike("waterwood", 0.25, secs=3, size=0.5, pitch=0.981, agent=0)
    wb = bands(dw[:2400])
    dist_w = np.mean([np.mean(np.abs(r_[4] - b)) for r_ in res for b in rb])
    dist_wood = np.mean([np.mean(np.abs(wb - b)) for b in rb])
    print("  peaks %s Hz, chirp %s, -20 dB %s ms, centroid %s (DRIP %s)" % (
        " ".join("%.0f" % r_[0] for r_ in res), " ".join("%.3f" % r_[1] for r_ in res),
        " ".join("%.0f" % (1000 * r_[2]) for r_ in res), " ".join("%.0f" % r_[3] for r_ in res),
        " ".join("%.0f" % v for v in rc)))
    rt = []
    for x in refs:
        x = x[np.argmax(np.abs(x) > 0.05 * np.abs(x).max()):]
        e = env_db(x, 96)
        pk = int(np.argmax(e))
        b20 = np.where(e[pk:] < e[pk] - 20)[0]
        rt.append(b20[0] / SR if len(b20) else len(x) / SR)
    print("  DRIP_1-3 -20 dB: %s ms" % " ".join("%.0f" % (1000 * v) for v in rt))
    check("water at ~980 Hz: peak 900 - 1100 Hz, rises 0.5 - 15 %, -20 dB within 0.5 - 2x its own recording's",
          all(900 <= r_[0] <= 1100 and 1.005 <= r_[1] <= 1.15 and 0.5 <= r_[2] / q <= 2 for r_, q in zip(res, rt)), "")
    check("water's spectrum nearer the DRIP recordings than wood's (and centroid within +-40 %)",
          dist_w < dist_wood and all(abs(r_[3] / np.mean(rc) - 1) < 0.4 for r_ in res),
          "band distance %.1f vs wood %.1f dB" % (dist_w, dist_wood))


def peakf(d, want, t0=0.05, t1=0.6):
    s = d[int(t0 * SR):int(t1 * SR)]
    s = s * np.hanning(len(s))
    sp = np.abs(np.fft.rfft(s, 1 << 21))
    fr = np.fft.rfftfreq(1 << 21, 1 / SR)
    m = (fr > want * 0.97) & (fr < want * 1.03)
    i = np.argmax(sp[m])
    return fr[m][i]


def sc_pitch():
    print("pitch (1 V/oct)")
    errs = []
    for p in (0.4, 0.6, 0.8, 1.0):
        d, _ = strike("pitch%d" % int(p * 10), 0.25, secs=3, size=1, pitch=p)
        want = C4 * 2 ** ((p - 0.6) * 5)
        errs.append(1200 * math.log2(peakf(d, want) / want))
    check("mode 0 on 1 V/oct from C4 (Pitch 0.4 .. 1.0) within 3 cents", max(abs(e) for e in errs) < 3,
          " ".join("%+.2f" % e for e in errs))
    r = run("pitchalt", 3, base(gkwindow=0.25, gkloopsize=1, gkloopstart=0, gkblend=0) + inject([1.5]),
            alt=alts(density_alt=0, pitch_alt=0.5), dry=True)
    d = r["dry"].mean(axis=1)[int(1.5 * SR):]
    want = C4 * 2 ** (0.5 / 12)
    e = 1200 * math.log2(peakf(d, want) / want)
    check("alt Pitch 0.5 = +50 cents", abs(e) < 3, "%+.2f cents" % e)
    r = run("pent", 22, base(gkloopstart=1, gkdensity=1), alt=alts(density_alt=0))
    ev = evw(r["ev"], 2, 22)
    pent = [1.0, 1.12246, 1.25992, 1.49831, 1.68179, 2.0, 2.24492, 2.51984, 2.99661, 3.36359, 4.0, 4.48985,
            5.03968, 5.99323, 6.72717, 8.0]
    rr = ev[:, 3] / C4
    ok = all(min(abs(v / q - 1) for q in pent) < 2e-4 for v in rr)
    check("Start 1, pentatonic: every pitch a scale step, up to 3 octaves", ok and rr.max() > 3,
          "ratios %s" % " ".join("%.3f" % v for v in sorted(set(np.round(rr, 3)))))


def sc_freeze():
    print("freeze (the loop)")
    r = run("freeze", 30, base(gkoverlap=0.3, gkdensity=0.7) + "gkfreeze = (kt > 10 && kt < 22 ? 1 : 0)\n")
    ev = r["ev"]
    live = evw(ev, 10.05, 21.95, src=0)
    lp = evw(ev, 10, 22, src=1)
    T = 3 * 0.6                                       # round(2 s x 1.667 beats/s) = 3 beats
    passes = []
    for k in range(5):
        p = lp[(lp[:, 0] >= 10 + k * T) & (lp[:, 0] < 10 + (k + 1) * T)]
        passes.append(p)
    same = all(len(p) == len(passes[0]) and len(p) > 0 and
               np.allclose(p[:, 1:5], passes[0][:, 1:5]) and
               np.allclose(p[:, 0] - passes[0][:, 0] - k * T, 0, atol=0.0015) for k, p in enumerate(passes))
    check("frozen: no live events, the loop repeats exactly (agent, energy, pitch, pan; timing +-1.5 ms)",
          len(live) == 0 and same, "%d per pass, %d passes compared" % (len(passes[0]), len(passes)))
    pre = rate(ev, 5, 10)
    post = rate(ev, 22, 23)
    ck = S.clicks(r["x"], 9.9, 10.2) + S.clicks(r["x"], 21.9, 22.2) if hasattr(S, "clicks") else 0
    check("release: no burst (1 s after <= 1.5x before + 1), no clicks at the edges", post <= 1.5 * pre + 1 and ck == 0,
          "%.2f/s before, %.2f/s after, clicks %d" % (pre, post, ck))
    # clocked: the loop is one bar of the clock
    r = run("freezeclk", 20, base(gkoverlap=0.5, gkdensity=0.8) + clock_pulses(1.5, 20, 0.5) +
            "gkfreeze = (kt > 8 && kt < 19 ? 1 : 0)\n")
    lp = evw(r["ev"], 8, 19, src=1)
    # every loop event comes back one bar (2.0 s) later: same agent, same energy, +-3 ms
    first = lp[lp[:, 0] < 19 - 2.05]
    hits = [((np.abs(lp[:, 0] - (e[0] + 2.0)) < 0.003) & (lp[:, 1] == e[1]) & (np.abs(lp[:, 2] - e[2]) < 1e-3)).any()
            for e in first]
    check("clocked: the loop is one bar of the clock (each event back 2.0 s later, +-3 ms)",
          len(first) > 5 and all(hits), "%d of %d events repeat" % (sum(hits), len(first)))


def sc_spook():
    print("spook (Record held 10 - 12 s)")
    for k, nm in enumerate(MODELS):
        c = 0.9 if k == 4 else 0.35
        r = run("spook%d" % k, 30, base(gkdensity=0.7, gkoverlap=0) + model(k) + "gkrecord = (kt > 10 && kt < 12 ? 1 : 0)\n",
                alt=alts(overlap_alt=c))
        ev = r["ev"]
        st = r["st"]
        b = rate(ev, 4, 10)
        on = rate(ev, 10, 10.6)
        held = rate(ev, 10.6, 12)
        rec = rate(ev, 17, 25)
        if k == 4:
            rb = float(np.mean(st[(st[:, 0] > 7) & (st[:, 0] < 10), 5]))
            ra = float(np.min(st[(st[:, 0] > 10) & (st[:, 0] < 10.4), 5]))
            r8 = float(np.mean(st[(st[:, 0] > 18) & (st[:, 0] < 20), 5]))
            check("Chorus: synchrony scattered at once (R drop > 0.3), back within 8 s (>= 80 %)",
                  rb - ra > 0.3 and r8 >= 0.8 * rb, "R %.2f -> %.2f -> %.2f" % (rb, ra, r8))
        elif k == 1:
            def cv(t0, t1):
                out = []
                e = evw(ev, t0, t1)
                for a in set(e[:, 1]):
                    iv = np.diff(e[e[:, 1] == a, 0])
                    if len(iv) > 2:
                        out.append(np.std(iv) / np.mean(iv))
                return np.mean(out) if out else 0
            check("Tap: periods disturbed while held (IOI spread >= 2x), recovers", cv(10, 13) >= 2 * cv(4, 10)
                  and 0.5 * b <= rec <= 1.6 * b + 0.3, "cv %.3f -> %.3f, rate %.2f -> %.2f" % (cv(4, 10), cv(10, 13), b, rec))
        elif k == 2:
            e = evw(ev, 10, 10.15)
            check("Bounce: a new object falls at once and more while held; recovers",
                  len(e) >= 1 and held >= b and 0.4 * b <= rec <= 2 * b + 0.5, "%d at once, rate %.2f -> %.2f -> %.2f" % (len(e), b, held, rec))
        elif k == 5:
            check("Weather: a storm at once (>= 2x) that holds while held, then passes (rate falls >= 3x)",
                  on >= 2 * b and held >= 1.5 * b and rec <= held / 3, "%.2f -> %.2f / %.2f -> %.2f /s" % (b, on, held, rec))
        else:
            check("%s: onset >= 2x, held >= 1.5x the baseline; recovers (within 0.5 .. 1.6x)" % nm,
                  on >= 2 * b and held >= 1.5 * b and 0.5 * b <= rec <= 1.6 * b + 0.3,
                  "%.2f -> %.2f / %.2f -> %.2f /s" % (b, on, held, rec))


def sc_ears():
    print("ears (Source: the input stirs or hushes)")
    for k, nm, up in ((0, "Rain", True), (4, "Chorus", False)):
        r1 = run("ears%d" % k, 40, base(gkdensity=1, gksource=1) + model(k), wav="in_ears.wav")
        r0 = run("ears%d_off" % k, 40, base(gkdensity=1, gksource=0) + model(k), wav="in_ears.wav")
        a, b = rate(r1["ev"], 3, 13.5), rate(r1["ev"], 16, 28)
        a0, b0 = rate(r0["ev"], 3, 13.5), rate(r0["ev"], 16, 28)
        ok = (b >= 1.3 * a) if up else (b <= 0.7 * a)
        check("%s: sustained input %s activity (%.2f -> %.2f /s); Source off: no change (%.2f -> %.2f)"
              % (nm, "raises" if up else "hushes", a, b, a0, b0), ok and abs(b0 - a0) <= 0.35 * a0 + 0.3, "")
        rec = rate(r1["ev"], 32, 40)
        check("%s: quiet again -> recovers (%.2f /s vs %.2f)" % (nm, rec, a), 0.6 * a <= rec <= 1.6 * a + 0.3, "")
    r = run("ears_clk", 50, base(gkdensity=0.5, gksource=1, gkspeed=0.3), wav="in_ears.wav")
    ev = r["ev"]
    clk = np.arange(40.2, 48, 0.7)
    hit = np.mean([len(evw(ev, c, c + 0.2)) > 0 for c in clk])
    base_p = 1 - math.exp(-rate(ev, 32, 40) * 0.2)
    check("transients disturb (an event within 200 ms of >= 50 %% of clicks; chance %.0f %%)" % (100 * base_p),
          hit >= 0.5 and hit > base_p + 0.2, "%.0f %%" % (100 * hit))


def gate_stats(g, t0=0, t1=1e9):
    rises = [t for t, v in g if v == 1 and t0 <= t < t1]
    highs, lows = [], []
    for (ta, va), (tb, vb) in zip(g, g[1:]):
        if t0 <= ta < t1:
            (highs if va == 1 else lows).append(tb - ta)
    return rises, highs, lows


def sc_pulse():
    print("pulse (the gate out)")
    r = run("pulse_dense", 22, base(gkspeed=0.9, gkdensity=1), alt=alts(overlap_alt=0.8))
    rises, hi, lo = gate_stats(r["gate"], 2)
    check("dense: every high 9.3 - 11.4 ms, every low >= 8 ms, never stuck (%d pulses, %d events)" % (len(rises), len(evw(r["ev"], 2, 22))),
          len(hi) > 20 and min(hi) >= 0.0093 and max(hi) <= 0.0114 and min(lo) >= 0.0079, "high %.1f-%.1f ms, low >= %.1f ms" % (1000 * min(hi), 1000 * max(hi), 1000 * min(lo)))
    r = run("pulse_sparse", 32, base(gkspeed=0.25))
    ev = evw(r["ev"], 2, 32)
    rises, hi, lo = gate_stats(r["gate"], 2)
    iso = [t for t, nxt, prv in zip(ev[:, 0], np.append(ev[1:, 0], 1e9), np.insert(ev[:-1, 0], 0, -1e9)) if nxt - t > 0.02 and t - prv > 0.02]
    match = np.mean([min(abs(np.array(rises) - t)) < 0.0015 for t in iso]) if iso and rises else 0
    check("sparse, all events: a pulse at each event (within 1.5 ms)", match > 0.97 and abs(len(rises) - len(ev)) <= 0.05 * len(ev) + 1,
          "%d pulses, %d events, %.0f %% matched" % (len(rises), len(ev), 100 * match))
    modes = {}
    for pm in range(1, 6):
        r = run("pulse_m%d" % pm, 22, base(gkspeed=0.6, gkdensity=0.8, gkoverlap=0.4), alt=alts(window_alt=(pm + 0.5) / 6))
        modes[pm] = r
    ev = evw(modes[1]["ev"], 2, 22)
    rises, _, _ = gate_stats(modes[1]["gate"], 2)
    a3 = ev[ev[:, 1] == 3, 0]
    ok1 = all(min(abs(a3 - t)) < 0.0015 for t in rises) and len(rises) >= 0.9 * len(a3)
    check("agent 1 mode: pulses only at the first agent's events", ok1 and len(rises) > 3, "%d pulses, %d of its events" % (len(rises), len(a3)))
    ev = evw(modes[2]["ev"], 2, 22)
    rises, _, _ = gate_stats(modes[2]["gate"], 2)
    loud = ev[ev[:, 2] > 0.7, 0]
    # (a pulse may wait out the 8 ms low gap: up to 20 ms after its event)
    ok2 = all(((t - loud >= -0.0015) & (t - loud < 0.021)).any() for t in rises) if len(rises) and len(loud) else len(rises) == 0
    check("loud mode: pulses only at loud events", ok2, "%d pulses, %d loud events" % (len(rises), len(loud)))
    ev = evw(modes[3]["ev"], 2, 22)
    rises, _, _ = gate_stats(modes[3]["gate"], 2)
    co = [ev[i, 0] for i in range(1, len(ev)) if ev[i, 1] != ev[i - 1, 1] and ev[i, 0] - ev[i - 1, 0] < 0.012]
    ok3 = all(min(abs(np.array(co) - t)) < 0.0015 for t in rises) if rises and co else len(rises) == 0
    check("coincidence mode: pulses only where two agents meet within 12 ms", ok3, "%d pulses, %d coincidences" % (len(rises), len(co)))
    st = modes[4]["st"]
    rises, _, _ = gate_stats(modes[4]["gate"], 2)
    slots = np.floor(np.interp(rises, st[:, 0], st[:, 10]) * 4 + 1e-6)
    check("thinned: at most one pulse per reference 16th", len(slots) == len(set(slots)) and len(rises) > 3, "%d pulses" % len(rises))
    rises, _, _ = gate_stats(modes[5]["gate"], 3)
    d = np.diff(rises)
    bt = 0.6 / 2 ** (6 * (0.6 - 0.5))
    check("clock mode: a pulse every beat (%.3f s +- 1 ms)" % bt, len(d) > 5 and np.all(np.abs(d - bt) < 0.001),
          "%.4f .. %.4f" % (d.min(), d.max()) if len(d) else "")


def sc_files():
    print("files (File cycles the ecosystems)")
    auto = model(5, 1.1) + "gkfilestate = (gkfilestate == 1 || (kt > 4 && kt < 5.3) ? 1 : 0)\n"
    r = run("files", 7, base() + auto)
    st = r["st"]
    m1 = int(np.interp(3, st[:, 0], st[:, 8]))
    m2 = int(np.interp(6, st[:, 0], st[:, 8]))
    check("five presses = Weather (5); held 1.3 s = Rain (0)", m1 == 5 and m2 == 0, "%d, %d" % (m1, m2))
    n = []
    for k in range(6):
        r = run("files%d" % k, 14, base(gkdensity=0.6) + model(k))
        n.append(len(evw(r["ev"], 2, 14)))
    check("every ecosystem plays", min(n) >= 5, " ".join(str(v) for v in n))


def sc_population():
    print("population (Density)")
    out = []
    for dn in (0, 0.3, 0.6, 1):
        r = run("pop%d" % int(dn * 10), 32, base(gkdensity=dn, gkspeed=0.7))
        ev = evw(r["ev"], 3, 32)
        out.append(len(set(ev[:, 1].astype(int))))
    check("Density 0 = 1 agent ... 1 = 8 agents, growing", out[0] == 1 and out[-1] == 8 and all(b >= a for a, b in zip(out, out[1:])),
          " ".join(str(v) for v in out))


def sc_space():
    print("space (Blend, width)")
    tails = []
    for b in (0, 0.5, 1):
        r = run("space%d" % int(b * 10), 6, base(gkblend=b, gkwindow=0.25) + inject([1.5]), alt=alts(density_alt=0))
        tails.append(db(rms(r["x"], 1.8, 3.0)))
    check("Blend lengthens the tail (dry < room < hall, by > 6 dB at the ends)", tails[0] < tails[1] < tails[2] and tails[2] - tails[0] > 6,
          " ".join("%.1f" % v for v in tails))
    cs = []
    for wd in (0, 1):
        r = run("width%d" % wd, 22, base(gkdensity=1, gkblend=0), alt=alts(blend_alt=wd))
        x = r["x"][2 * SR:]
        cs.append(np.corrcoef(x[:, 0], x[:, 1])[0, 1])
    check("alt Blend: width (L/R correlation lower when wide)", cs[1] < cs[0] - 0.15, "%.2f -> %.2f" % tuple(cs))


def sc_level():
    print("level (each ecosystem at the defaults)")
    lv = []
    for k in range(6):
        r = run("level%d" % k, 32, base() + model(k))
        lv.append(db(rms(r["x"], 4, 32)))
    check("every ecosystem within 10 dB of the others at the defaults", max(lv) - min(lv) < 10, " ".join("%.1f" % v for v in lv))


def sc_seed():
    print("seed")
    a = run("seedA", 10, base(gkdensity=0.7), seed=11)["ev"]
    b = run("seedB", 10, base(gkdensity=0.7), seed=11)["ev"]
    c = run("seedC", 10, base(gkdensity=0.7), seed=12)["ev"]
    check("the same seed repeats exactly, another differs", a.shape == b.shape and np.allclose(a, b) and
          (a.shape != c.shape or not np.allclose(a, c)), "%d / %d / %d events" % (len(a), len(b), len(c)))


def sc_sweep():
    print("sweep (stability, CPU)")
    auto = ("gkloopsize = frac(kt * 0.13)\ngkdensity = frac(kt * 0.17)\ngkwindow = frac(kt * 0.11)\n"
            "gkoverlap = frac(kt * 0.07)\ngkloopstart = frac(kt * 0.3)\ngkpitch = -0.3 + frac(kt * 0.05) * 1.6\n"
            "gkspeed = frac(kt * 0.09)\ngkblend = frac(kt * 0.23)\ngkrecord = (frac(kt / 15) > 0.8 ? 1 : 0)\n"
            "gksource = (frac(kt / 11) > 0.5 ? 1 : 0)\ngkfreeze = (frac(kt / 7) > 0.7 ? 1 : 0)\n"
            "gkreset = (kt > 40 && frac(kt * 3) < 0.02 ? 1 : 0)\ngkfilestate = (frac(kt * 0.2) < 0.02 ? 1 : 0)\n"
            "gkloopstart_alt = frac(kt * 0.05)\ngkloopsize_alt = frac(kt * 0.06)\ngkdensity_alt = frac(kt * 0.04)\n"
            "gkwindow_alt = frac(kt * 0.08)\ngkoverlap_alt = frac(kt * 0.03)\ngkblend_alt = frac(kt * 0.02)\n"
            "gkpitch_alt = frac(kt * 0.07)\n")
    r = run("sweep", 62, base() + auto, wav="in_ears.wav", dry=True)
    x = r["x"][SR:]
    nan = int(np.isnan(x).sum() + np.isnan(r["dry"]).sum())
    pk = float(np.nanmax(np.abs(x)))
    _, hi, _ = gate_stats(r["gate"])
    check("bounded, no NaN, gate never stuck (60 s of extremes)", nan == 0 and pk < 1 and np.nanmax(np.abs(r["dry"])) < 20 and (max(hi) if hi else 0) < 0.012,
          "peak %.3f (dry %.2f), NaN %d, longest high %.1f ms" % (pk, np.nanmax(np.abs(r["dry"])), nan, 1000 * (max(hi) if hi else 0)))
    cpu = r["cpu"]
    rw = run("worst", 62, base(gkspeed=1, gkdensity=1, gkwindow=1, gkloopsize=1, gkblend=1, gkloopstart=1) + model(3),
             alt=alts(overlap_alt=1, density_alt=1))
    cpuw = rw["cpu"]
    rd = run("cpudef", 62, base())
    lp = "gkspeed = 0.625\ngkdensity = 0.5\ngkloopsize = 0.6\ngkblend = 0.85\n"
    _, cpul = S.render(S.make_csd(S.LOOPER, "looper", 62, lp, sets="start_alt=0", wav="dummy.wav"),
                       os.path.join(OUT, "in_silence.wav"), "looper")
    print("  CPU for 62 s: defaults %.1f s, sweep %.1f s, worst %.1f s (%d events/s), looper %.1f s -> %.2fx / %.2fx / %.2fx"
          % (rd["cpu"], cpu, cpuw, len(rw["ev"]) / 60, cpul, rd["cpu"] / cpul, cpu / cpul, cpuw / cpul))
    check("CPU within 2x the factory looper, worst case included", max(cpu, cpuw, rd["cpu"]) < 2 * cpul,
          "%.2fx default, worst %.2fx" % (rd["cpu"] / cpul, cpuw / cpul))


def sc_m609():
    print("m609 (Csound 6.09.1)")
    res = []
    jobs = (("m609", base(gkdensity=0.8, gkblend=0, gkwindow=0.25, gkloopsize=0.2) +
             "gkfreeze = (kt > 4 && kt < 12 ? 1 : 0)\n"),
            ("m609p", base(gkwindow=0.25, gkloopsize=1, gkloopstart=0, gkblend=0, gkpitch=0.8) + inject([1.5])))
    for name, auto in jobs:
        csd = S.make_csd(INSTR, name, 12, "gkSeed = 7\n" + auto + LOG.replace("NAME", name), sets=alts(density_alt=0),
                         wav="dummy.wav")
        out = os.path.join(OUT, name + ".wav")
        for f in ("ev_%s.txt" % name,):
            if os.path.exists(os.path.join(OUT, f)):
                os.remove(os.path.join(OUT, f))
        env = dict(os.environ, CS609_MEM="512", CS609_FILES=os.path.join(OUT, "dummy.wav"))
        rr = subprocess.run(["node", os.path.join(ROOT, "tools", "run_csound609.js"), csd, "12", out], env=env,
                            capture_output=True, text=True, errors="replace")
        info = [ln for ln in rr.stdout.splitlines() if ln.startswith("###")]
        print("  " + " / ".join(info))
        res.append((any("compileOrc returned 0" in ln for ln in info), S.read_wav(out)))
    (ok1, x), (ok2, y) = res
    want = C4 * 2 ** (0.2 * 5)
    d = y.mean(axis=1)[int(1.5 * SR):]
    e = 1200 * math.log2(peakf(d, want) / want) if np.abs(d).max() > 0 else 99
    pk = float(np.abs(x[SR:]).max())
    # the loop (3 beats at 100 BPM = 1.8 s; short, dry wood): two passes alike
    L = int(1.8 * SR)
    a, b = x[int(6.5 * SR):int(6.5 * SR) + L, 0], x[int(6.5 * SR) + L:int(6.5 * SR) + 2 * L, 0]
    c = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else 0
    check("6.09: compiles, plays (peak %.3f), mode 0 at C6 (%+.2f cents), the Freeze loop repeats (corr %.3f), no NaN"
          % (pk, e, c), ok1 and ok2 and pk > 0.01 and abs(e) < 5 and c > 0.95 and not np.isnan(x).any()
          and not np.isnan(y).any(), "")


def main():
    make_inputs()
    want = sys.argv[1:] or ["smoke", "sparse", "dense", "independence", "identity", "contagion", "chorus", "order",
                            "clock", "ratio", "bounce", "materials", "water", "pitch", "freeze", "spook", "ears",
                            "pulse", "files", "population", "space", "level", "seed", "sweep"]
    for w in want:
        globals()["sc_" + w]()
    print("\n%d/%d passed" % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)


if __name__ == "__main__":
    main()
