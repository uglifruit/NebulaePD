# SpecSnap: a polyphonic spectral pitch quantiser (SuperCollider UGen)

Started 2026-11-28 with the owner. The goal: a real-time polyphonic pitch quantiser (the kind of effect that pulls
every partial of a mix onto a scale or chord), as a custom C++ SuperCollider UGen (`.so`) with a thin `.scd`
wrapper for the Nebulae. Working name **SpecSnap** (patch `sc/10_sc_snap.scd`, later). Not named after any product.

## Agreed (2026-11-28, all the recommended options)
- **FFT 4096, hop 1024** (4x overlap, ~85 ms latency); 2048 selectable at synth start (`fftSize`, init-rate).
- **Stereo-linked:** one analysis drives both channels (the image stays put, half the peak/HPSS work).
- **PFFFT, vendored** (`vendor/pffft`, marton78/pffft at `68a6abe`, 2025-04-12: the last commit before the 2026
  rewrite of its passes; FFTPACK-style BSD licence). Keeps the core testable without SC.
- **Delivery inside `sc_runtime.tgz`** (`tools/scbundle.py --specsnap`): no firmware change. The firmware reinstalls
  the runtime whenever the stick's copy changes (sha256).

## Platform facts (checked 2026-11-28)
| | |
|---|---|
| SC | 3.10.4 + sc3-plugins 3.10.0 (Technobear's Arch armv7h packages), scsynth (not supernova), plugin API **3** |
| Userland | **32-bit armv7 hard-float**, glibc 2.35. Not aarch64 |
| CPU | Cortex-A72 at **1200 MHz** (`arm_freq=1200`); scsynth runs the graph on one core |
| Server | 48 kHz, block 64, 2 in / 2 out, memSize 128 MB, jackd 256 x 2 (10.7 ms) |
| Stock plugins | Tag_CPU_arch v8, NEONv1, VFP args; need libc/libm/libgcc_s, GLIBC_2.4 |
| Toolchain | WSL `arm-linux-gnueabihf-g++` 13.3 (as Pearls), `-mcpu=cortex-a72 -mfpu=neon-fp-armv8 -mfloat-abi=hard` |

## Real-time rules (hard-won, keep)
- **The constructor runs on the audio thread** in scsynth. FFT setups (`pffft_new_setup` mallocs) and the window
  tables are built once in `PluginLoad` (server boot) and shared read-only. A unit only RTAllocs one block.
- **SC 3.10's RTAlloc throws `std::runtime_error` when the pool is full** (later SC returns null; there is no
  `ClearUnitIfMemFailed` in 3.10). Through a frame without unwind info that is `std::terminate`: the server dies.
  Found by the lowmem render. `plugin.cpp` alone is built with `-fexceptions` and catches it; the unit then passes
  its input through and prints why. This needs `libstdc++.so.6` (CXXABI_1.3 only), the copy scsynth already loaded.
- `pffft_transform*` with a null work buffer uses a stack array: always pass the scratch buffer.
- scsynth may give a unit's output the same wire buffer as an input: every sample's inputs are read before its
  outputs are written (tested with swapped aliasing).
- Only `load`, `api_version`, `server_type` are exported (hidden visibility), so the vendored pffft can't collide.
- Every symbol version the plugin needs is checked against the module's own libraries (`~/armroot`).
- The dry path is delayed by the same latency as the wet, so any mix is phase-aligned (no comb at half mix).

## Files
```
sc/ugens/specsnap/
  src/core/engine.{h,cpp}  SC-free core (MIT): shared setups, Engine (one caller-provided block, process())
  src/plugin.cpp           SC adapter: PluginLoad, Ctor (RTAlloc, caught), next(), bypass, Dtor
  classes/SpecSnap.sc      SpecSnap.ar(inL, inR, mask, root, strength, transients, mix, fftSize) -> [L, R]
  vendor/pffft/            pinned PFFFT (float: core, NEON/SSE/scalar backends, licence)
  tests/test_core.cpp      core tests (native + qemu-arm)
  CMakeLists.txt, toolchain-armhf.cmake
tools/specsnap_build.sh    WSL: SC 3.10.4 headers (tag commit 95e9507), armhf + native builds, tests, ABI checks
tools/armroot.py           WSL: the module's libraries from the SD image (debugfs, read-only) for qemu
tools/sc_snap_tests.py     NRT renders through the module's own scsynth under qemu; the check patch live on the PC
sc/10_sc_snapcheck.scd     the hardware check patch (step 0)
```
`mask` is a 12-bit pitch-class set **relative to root** (bit 0 = the root, 4095 = chromatic); root 0..11 = C..B.
Class helpers: `SpecSnap.major` (2741), `.minor` (1453), `.majorPent` (661), `.minorPent` (1193), `.chromatic`,
`SpecSnap.maskOf([0, 4, 7])`. Inputs after `fftSize`: `glide` (s), `harmonic` (0/1, default 1).

## Step 2: the pitch mapping (built 2026-11-28 while the owner was away: decisions to review)
Per hop, in `Engine::analyse()` / `synthesise()`:
1. **Peaks** on the stereo power sum |L|^2 + |R|^2 (anti-phase content still counts): local maxima over +-2
   bins, above -70 dB of the frame's loudest and -100 dBFS, 30 Hz and up.
2. **Frequency** from the louder channel's phase advance since the last frame (instantaneous frequency). A local
   maximum whose phase says it is more than a bin away is a sidelobe of a neighbour: not a peak.
3. **Tonality** per peak: a sinusoid's two neighbour bins report the same frequency, and so does the magnitude
   shape (parabolic); noise doesn't. tau = 1 below 0.1 bin of disagreement, 0 above 0.3; smoothed over the track.
   **Only tonal peaks move** (the move is scaled by it). Without this, full-scale noise lost 3.2 dB (shifted noise
   peaks don't persist, so overlapping frames add incoherently) and warbled; with it, -1 to -1.4 dB.
4. **Regions:** each peak owns the bins to the quietest bin between it and its neighbours.
5. **Note:** the nearest allowed note (mask relative to root, A4 = 440). **Hysteresis** 0.3 semitone, but only once a
   track is 4 frames old: onset frames are partly empty and misjudge pitch; a sticky onset decision snapped 470 Hz
   to A instead of B and a whole 225 Hz harmonic tone to A#3 instead of A3 (found by the tests).
6. **Harmonic lock** (`harmonic` = 1, default): a partial within 30 cents of h x a lower tonal peak (h = 2..16)
   takes that peak's correction, so a note's harmonics stay harmonic (lock off: each snaps alone, and the 7th
   harmonic of an in-tune A3 is bent onto G6). Only tonal peaks are fundamentals (in noise nearly every peak sits
   near a harmonic of another).
7. **Glide:** the correction follows a change with a one-pole of `glide` seconds (0 = at once); a new peak starts at
   its target. **Strength** scales the correction in semitones (0.5 = halfway).
8. **Move** (Laroche-Dolson): the region shifts by a whole number of bins and is rotated by a per-track phase that
   advances 2 pi delta hop / n per frame, so the frequency is exact (0.001 cent in the tests). The whole-bin shift
   keeps its value while within 0.6 of the exact one. **When it steps, the rotation is corrected by pi per bin**
   (lines the new frame up with the older ones at its centre). Without it the overlap-add slipped phase by up to
   pi at every step, heard as blips in a glide (27 Hz dips in 20 ms windows; now about 2-3 Hz). The factor was
   measured: 0 / 0.5 / 0.75 / 1.0 / 1.25 pi gave 27 / 13 / 8.5 / 1.8 / 5.0 Hz.
9. L and R get the same moves and rotations: the image and the L/R phase relation stay (anti-phase stays exact).

Known limits:
- The in-frame position is whole bins, so a partial needing a half-bin move carries hop-rate sidebands at **-47 dB**
  (measured, the worst case; a quarter bin: below -50 dB). A fractional relocation of the main lobe would remove
  them; not worth the cost so far.
- **Stereo-linked analysis can't separate different L and R content closer than ~2 bins** (20-25 Hz at 4096): such
  a pair reads as non-tonal and passes unshifted (fail-safe, not garbled). Found when a test put 450 Hz on L and
  470 Hz on R.
- Transients go through the shifter unless `transients` is up (step 3, below).

## Step 3: transients bypass the shifter (HPSS, built 2026-11-28)
`Engine::hpss()`, every hop, on the stereo power sum (Fitzgerald's median filtering, causal):
- **harmonic** H = each bin's median over the last frames: 7 at 4096 (150 ms), 9 at 2048 (96 ms). Vectorised: an
  odd-even transposition network four bins at a time (NEON `vminq/vmaxq` on the module; GCC won't vectorise
  floats on ARMv7 NEON by itself);
- **percussive** P = the median over neighbouring bins in this frame: 17 at 4096 (199 Hz), 9 at 2048 (211 Hz), a
  sliding sorted window (one insert + one remove per bin);
- **bypass share** = `transients` x P / (H + P) (soft mask, p = 2 on magnitudes). The shifted part of each region
  is scaled by 1 - share; the share is added back unshifted and unrotated, through the same STFT (same latency).
  `transients` 0 = step 2 exactly. The history is kept every hop, so turning it up acts at once; the medians run
  only when it is above 0. Masks are shared by L and R.

Measured (core tests; the module's scsynth under qemu gives the same):
- a single-sample click on a snapped sine: energy smeared away from its +-1 ms = **+4.6 dB at transients 0** (more
  smeared than kept: the phase rotations spread it over the frame) -> **-28 dB at 1** (4096; 2048: +1.3 -> -22.6);
  the click keeps its height (0.999);
- a held tone is not bypassed (its bin's share 2e-5) and still snaps to 0.0002 cent; a click frame: share 1;
- a note after silence: the causal median first hears it as percussive. At 4096 it snaps after 70 ms either way
  (the frames filling decide it); at 2048 after 35 ms vs 30 ms without;
- strength 0 + transients 1 = the delayed input; silence = silence; block-size independence; finite on noise.

Memory per unit: 410 KB (4096), 230 KB (2048) of the 128 MB real-time pool.
Cost: HPSS adds ~0.2 ms per hop on the PC (scalar fallback there; NEON on the module). The worst case (noise, 4096,
transients on) is ~0.7 ms per hop on the PC, in one 64-sample block: on the Pi that may approach the 5.3 ms jack
period. The hardware check's silent units run with transients on, to measure exactly this. If it crackles: spread
each hop's work over its 16 blocks (+ one hop of latency), or 2048.

Cost on the PC (native, one unit, both channels): 4096 = 0.13 ms per hop on a harmonic tone, 0.46 ms on full-scale
noise (the most peaks); 2048 = 0.08 / 0.16 ms. That is 0.6-2.1 % of a PC core; the Pi at 1.2 GHz is several times
slower, and a hop's work lands in one 64-sample block (the burst question): the hardware check measures it.
`test_core --bench` prints these.

## Test bench
```
MSYS_NO_PATHCONV=1 wsl -u andy -- sh /mnt/c/Users/andyu/Documents/NebulaePD/tools/specsnap_build.sh
python tools/sc_snap_tests.py [workdir]
python tools/scbundle.py --specsnap        # -> firmware/dist/stage_snapcheck/ (sc_runtime.tgz + the check patch)
```
- First time on a PC: `wsl -u andy -- python3 .../tools/armroot.py` (needs `SDImage/nebulae_stock_pi4.img` and
  `~/sc_linkcheck` from the runtime work). The module's scsynth 3.10.4 then runs under `qemu-arm-static`: the exact
  server binary, ABI and our NEON build. qemu can't time anything: **CPU is measured on the module** (check patch).
- The build is reproducible (same sha256 on rebuild: fixed paths in `~/specsnap/src`, no build id).
- `wsl` re-parses its command line (quotes are lost): run scripts from files, and set `MSYS_NO_PATHCONV=1` from Git
  Bash so `/mnt/c/...` isn't rewritten.

Results 2026-11-28, step 3: `specsnap_build.sh` 108 core checks (native and NEON under qemu), `sc_snap_tests.py`
42 checks (adds the clicks render: transients 1 then 0 by `n_set`, through the module's scsynth).

Results 2026-11-28, step 2 (`specsnap_build.sh`: 84 core checks, native and NEON under qemu; `sc_snap_tests.py`:
38 checks):
- identity at strength 0 and with mask 0 still exact through the peak path; block-size independence while snapping;
- snapping within 1 cent (measured 0.001): chromatic, strength 0.5, C major, Db major, A2 + 40 c, A7 - 30 c;
- chord (450 + 590 Hz to C-E-G): 392 / 659.26 Hz within 0.03 c, the old pitches -125 dB; harmonic tone 225 x 1..8 ->
  220 x 1..8 within 0.08 c (lock off: h7 alone on G6); stereo anti-phase, and different notes per side;
- hysteresis (vibrato on the A/A# midpoint: no flips); glide (between after 100 ms, on B4 after 1 s, smooth);
  purity (-47 dB sidebands at a half-bin move); silence, full-scale noise (level kept), full-scale square + DC;
- through the module's scsynth under qemu: a different sine per side, C major, then `n_set` root 1: all four notes
  within 0.003 cent.

Results 2026-11-28 (step 0/1: the STFT identity):
- core, native (SSE) and armhf/NEON under qemu: 18/18. PFFFT round trip 3e-7; wet = input delayed n (1.5e-7);
  random block sizes bit-identical to 64; mix 0 bit-exact; impulse latency exactly n; aliased buffers.
- module scsynth under qemu: 16/16 NRT checks (4096 + 2048 side by side, mix switch, impulse, lowmem fallback).
- check patch on the PC: 11 checks (controls, report lines, missing-plugin path); its stick command in WSL with stub
  mount/umount: 4 checks.
- ABI: NEEDED libstdc++/libm/libgcc_s/libc/ld-linux; versions GLIBC_2.4, GCC_3.5, CXXABI_1.3, all on the module.

## Hardware check (steps 0-2, staged in `firmware/dist/stage_snapcheck/`, re-staged with step 2)
Copy `sc_runtime.tgz` (replaces the old one; the first load after it reinstalls the runtime, a few seconds longer)
and `10_sc_snapcheck.scd` to the stick root. SC bank (right Speed light blue), orange page, **Reset**.
The check patch's controls (a test panel, not the instrument's): Window = snap strength (CCW none), Overlap =
transients (CW = drum hits bypass the shifter), Start = scale
(chromatic, major, minor, major pent, minor pent), Pitch = root (click = C), Blend = dry/wet, Density = 1..8
units, Freeze = FFT 2048, Source = baseline (no SpecSnap), Record = write a report line.
1. Window CCW: the output sounds exactly like the input, ~85 ms late. Turning Blend changes nothing (no phasing).
2. Record: a high blip = a line written to `snapcheck.txt` (a low tone = the write failed; a low tone every 2 s =
   the SpecSnap class is missing, i.e. the old runtime).
3. Press Record at: Density CCW (1 unit); noon (5); CW (8); Freeze on (2048) at CCW and CW; Source on (baseline).
   Wait ~10 s after each change before pressing (the CPU window). Listen for crackles at 8 units. (The 7 silent
   units always snap chromatic at full strength with transients on: the worst case; the line also records the
   audible unit's settings.)
4. Listening (Density CCW): Window CW, play something melodic or a chord; try the scales and roots. Listen for
   warble, roughness and how bass behaves. Then drums or a mix with drums: Overlap CCW (hits smear) vs CW (hits
   stay sharp; held notes still snap).
5. Bring back `snapcheck.txt`, and say how it sounded.
**Hardware run 1 (2026-11-28, `firmware/device/snapcheck1/`):** the runtime installed ("uf2: SuperCollider runtime
installed (10ce5de09a51)"), the patch ran, no failures. One report line: FFT 2048, 7 units (the 6 silent ones with
transients 1, the audible one at transients 0.91, minor pentatonic, root 6), **avgCPU mean 21.5 % (max 31.9),
peakCPU max 32 %**: about 3 % average, 4.5 % peak per unit. But the output was at -59 dB, so the input was nearly
silent: the FFTs and HPSS medians cost the same on any input, the peak work grows with dense material (on the PC,
noise costs ~1.5x silence). Not yet measured: FFT 4096, a real input, how it sounds.

**Hardware run 2 (2026-11-28, `firmware/device/snapcheck2/`, a percussion loop at -17 dB, minor, strength 0.61,
transients 0.45):**

| FFT | units | avgCPU mean / max | peakCPU | heard |
|---|---|---|---|---|
| 4096 | 1 | 7.6 / 7.7 % | 7.7 % | clean |
| 4096 | 8 | 63.7 / 94.7 % | 98.7 % | **clicky** (overload: the stress test's ceiling) |
| 2048 | 8 | 37.5 / 43.6 % | 43.6 % | clean |

- **One unit at 4096 = 7.6 %** average. The cost scales linearly (8 x 7.6 = 61). 2048 is ~4.7 % per unit.
- **Correction (same day): peakCPU doesn't see the per-hop burst.** It reads the same as the average, yet all of a
  hop's work lands in one block, every 4th jack period at 4096 (about 0.076 x 21.3 ms = 1.6 ms of work in one
  5.3 ms period for one unit). So the reported peak is smoothed, not the worst period. What fits the clicks is the
  burst, not the average: 8 units at 4096 = ~13 ms of work in one period (clicky at a 64 % average), 8 at 2048 = ~5
  ms (clean at 38 %). The check patch also starts all its units in the same block, so their hops line up.
- Run 2b (owner): the sweep "could hear steps clearly" (snapping works on the module); "when swapping back to 4096
  crackle was pronounced" - with **Density CW (8 units)**: the 8-unit burst above. One unit at 4096 was clean (run
  2, line 1). **Decision: no hop-work spreading**; the instrument runs one unit. Revisit only if it shares the
  module with something heavy.
- Real material costs ~1.5x the near-silent run 1 (4.7 vs 3.1 % per unit at 2048), as the PC predicted.
- The owner heard no effect on the drum loop ("sounded like passthru"): as designed, unpitched content is left
  alone (tonality gate) and the percussive share bypasses. Tonal material is needed to hear it.

Revert: copy back `firmware/dist/stage_uf2/2_install/sc_runtime.tgz` (sha256 3ae3a8a8…, the runtime without SpecSnap).

## Step 5: the instrument, `sc/10_sc_snap.scd` (2026-11-28)
**Agreed with the owner** (walk-through, every pick the recommended option): Start = scale list (12), Pitch + V/oct
= root (click = C), Density = snap strength, Size = glide, Overlap = transients, Blend = dry/wet, Window = bass
split, Speed = mode rotation, Freeze = spectral hold, Reset = sample the root, Record = raw (harmonic lock off),
Source = low latency (FFT 2048), File held = bypass. Then "carry on without me".

**Decided while the owner was away:**
| Decision | Why / alternatives |
|---|---|
| The scales (13 since 2026-11-28: the owner added harmonic minor, after minor): chromatic, major, minor, harmonic minor, dorian, major pent, minor pent, whole tone, major / minor chord, sus4, 7th, fifths | as offered in the walk-through |
| Mode rotation keeps the root and rotates the step pattern (C major -> C dorian ...) | "same notes, another home note" (as the question was worded) changes nothing for a quantiser |
| Speed: a mode every 0.025 from the nearer click, both ways; each click = mode 1 | the encoder is accelerated (0.001 x steps^3 per poll, `ui.py`), not detented |
| Start: 12 zones, hysteresis 0.1 zone past the current zone's edges | the first rule stuck at noon (a zone edge); the test caught it |
| Density linear; Size 0 below 0.03, then 10 ms .. 2 s exponential; Window off below 0.03, then 30 Hz .. 2 kHz exponential | |
| Reset: V/oct read 12 ms after each pulse (the CV has settled; two poll passes); no pulse for 2 s = live | 08_resonator's 10 ms catch |
| Bass split: a peak below it isn't moved, and harmonics locked to it stay too | otherwise a bass's harmonics would snap without it |
| Freeze (engine): the live output spectrum is captured with each bin's phase advance, then rotated every hop; 4-hop crossfade in and out; the input is still analysed, so letting go is seamless | a re-snapped held spectrum: more work, little gain |
| Source (FFT swap): the new synth starts, fades in after its own latency, the old one fades out then (30 ms); a hold resumes 0.15 s after the swap | a gap of one latency otherwise |
| File held = bypass via the mix (the dry is delayed the same) | |
| **alt layer: only alt Window = fine tune +-50 cents** (noon dead zone, pickup: a stored value does nothing until it moves) | kept small; the other alt knobs are free for later |
| Limiter 0.98, 5 ms (adds 10 ms) like the other SC patches' safety | no limiter (85 ms instead of 95) |
| Transients load at 0.5 until Overlap is read | |

Engine additions for it (`split`, `tune`, `freeze` inputs): core tests split (100 Hz bass kept, 450 snaps; off: the
bass snaps too), tune (+38.9 c: 450 stays; -50 c), hold (440 rings on after the input moved to 600 Hz, level kept,
0.002 dB drift over 20 s, sidebands -49/-60 dB, no click going in, let go = live 587.33, a held chord, silence).
134 core checks in all (native + NEON/qemu); `sc_snap_tests.py` 42.

`python tools/sc_snap_patch_tests.py`: 45 checks. Logic in sclang (masks, modes, zones, curves, Reset
sample-and-hold, pickup, every control's synth settings); a performance through the module's scsynth (qemu) built by
the patch's own `~snapHandle`: 470 Hz C major -> B4, V/oct root 1 -> Bb4, Freeze holds Bb4 while the input becomes
600 Hz, let go -> Eb5, Source swaps FFT with no gap (lowest 10 ms 0.91 of steady), File -> the plain 600 Hz, all
within 0.01 cent; and the patch live in the PC's sclang, every control through the firmware's OSC encoder.

Stick (2026-11-28): `10_sc_snap.scd` (SC bank, orange page, Reset) + the new `sc_runtime.tgz` (deb3e4db...);
the check patch moved to `parked/`. Staged in `firmware/dist/stage_snap/`.

## Programme material (2026-11-29)
**Hardware, the owner:** "works - kind of - but only on monophonic sound. programme material is far far far less
effective". Measured with `tools/sc_snap_material.py` (new): the share of partial energy (80 Hz - 4 kHz) within
+-10 cents of a target note, input vs output, on synthetic material and the stick's factory samples
(`firmware/dist/stick_audio/`), via `snapfile` (`tests/snapfile.cpp`: the core over a WAV). Tasks that don't depend
on the key: `minor` (in-tune C major material to C minor) and `grid` (chromatic with tune +50 c: every partial must
move a quarter-tone).

Causes found:
1. **The tonality gate was too strict for dense sound.** Neighbouring partials disturb each other's phase readings,
   so real notes looked like noise and passed unshifted (piano 0.53 on-note).
2. **The harmonic lock picked the loudest candidate fundamental**, and accepted 30 c up to h = 16. In a mix almost
   any partial sits near a harmonic of the bass: E4 (E3's 2nd harmonic, 0 c; the bass C2's 5th, -14 c) took the
   bass's zero correction and stayed on E under a change to minor.
3. **Noise lost level through inherited rotation**, not through moves: a peak that matched a track carried that
   track's phase rotation (and whole-bin shift) even when its own move was ~0, so neighbouring frames rotated the
   same bins differently and added out of phase. Mixed with the transient bypass (HPSS reads noise as ~50 %
   percussive) it cost more: white noise -2.6 dB at transients 0.5.

Fixes (new defaults; each one a `Params` field so `snapfile` can vary it):
- the lock takes the **best-matching** fundamental (cents error + 2 c per harmonic number), within **15 c, h <= 8**
  (`lock_cents`, `lock_harm`), and only peaks of tonality >= **0.9** are fundamentals (`fund_tw`; in noise nearly
  every peak sits near a harmonic of another);
- the tonality gate widened to **0.3 / 0.8 bins** (`tonal_lo`, `tonal_hi`);
- a region moved by less than 20 % of its correction passes as an **exact identity** (no shift, no rotation);
- a stability weight (`stab_frames`: a track must hold its frequency for N frames in a row) is in, **off by
  default**: it cut noise loss further but cost piano a lot (0.87 -> 0.72: piano partials beat and wander);
- the patch's FFT-swap fades are equal-power (welch): two synths of the same notes with unrelated phases.

| on-note share | input | 2026-11-28 | now |
|---|---|---|---|
| one harmonic note -> C minor | 0.00 | 0.95 | 0.96 |
| mix (bass, chord, melody, noise) -> C minor | 0.63 | 0.70 | 0.80 |
| mix -> quarter-tone grid | 0.01 | 0.82 | 0.94 |
| piano (stick sample) | 0.01 | 0.52 | 0.88 |
| mbira | 0.00 | 0.66 | 0.75 |
| tape loop | 0.00 | 0.84 | 0.90 |
| drum loops | 0.2 | 0.2 | 0.2 (unpitched: as designed) |
| white noise level | | -0.1 dB | -1.9 dB (the trade-off; core test bound 3 dB) |

The lock-off column scores higher on `minor` (0.89) because the score doesn't count bent harmonics; the lock stays.
Tests: core (native + NEON) all pass with the new defaults; `sc_snap_tests.py` 42; `sc_snap_patch_tests.py` 47.
**Awaiting hardware** (the owner's programme material). On the stick 2026-11-29: `sc_runtime.tgz` 2f4451c2..., `10_sc_snap.scd` 3ce51d78...

## Plan (from the 2026-11-28 walk-through)
0. Pipeline + hardware check. **Built and tested offline; awaiting the hardware check.**
1. STFT engine: identity, latency, NEON = scalar. **Done with step 0.** Still open: spreading a hop's work over
   the blocks inside it (a hop's FFTs all land in one 64-sample block); decide from the hardware CPU figures.
2. Peak-locked shifting. **Built and tested offline 2026-11-28** (above); awaiting the hardware check with it.
3. HPSS: causal median soft masks on the sum, the percussive part bypasses the shifter (`transients`). **Built and
   tested offline 2026-11-28** (above).
4. CPU on the device, then formant preservation if there is headroom.
5. Panel walk-through with the owner, step by step (NEXT_BUILDS §2), then `sc/10_sc_snap.scd`, docs, manual, stick.

Licence: the core and the class are MIT (this repo). `plugin.cpp` includes SuperCollider's GPL headers, so the
built `.so` should be treated as GPL when distributed.
