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

Results 2026-11-28 (step 0/1: the STFT identity):
- core, native (SSE) and armhf/NEON under qemu: 18/18. PFFFT round trip 3e-7; wet = input delayed n (1.5e-7);
  random block sizes bit-identical to 64; mix 0 bit-exact; impulse latency exactly n; aliased buffers.
- module scsynth under qemu: 16/16 NRT checks (4096 + 2048 side by side, mix switch, impulse, lowmem fallback).
- check patch on the PC: 11 checks (controls, report lines, missing-plugin path); its stick command in WSL with stub
  mount/umount: 4 checks.
- ABI: NEEDED libstdc++/libm/libgcc_s/libc/ld-linux; versions GLIBC_2.4, GCC_3.5, CXXABI_1.3, all on the module.

## Hardware check (step 0, staged in `firmware/dist/stage_snapcheck/`)
Copy `sc_runtime.tgz` (replaces the old one; the first load after it reinstalls the runtime, a few seconds longer)
and `10_sc_snapcheck.scd` to the stick root. SC bank (right Speed light blue), orange page, **Reset**.
1. Audio in: the output sounds exactly like the input, ~85 ms late. Turning Blend changes nothing (no phasing).
2. Record: a high blip = a line written to `snapcheck.txt` (a low tone = the write failed; a low tone every 2 s =
   the SpecSnap class is missing, i.e. the old runtime).
3. Press Record at: Density CCW (1 unit); noon (5); CW (8); Freeze on (2048) at CCW and CW; Source on (baseline).
   Wait ~10 s after each change before pressing (the CPU window). Listen for crackles at 8 units.
4. Bring back `snapcheck.txt`.
Revert: copy back `firmware/dist/stage_uf2/2_install/sc_runtime.tgz` (sha256 3ae3a8a8…, the runtime without SpecSnap).

## Plan (from the 2026-11-28 walk-through)
0. Pipeline + hardware check. **Built and tested offline; awaiting the hardware check.**
1. STFT engine: identity, latency, NEON = scalar. **Done with step 0.** Still open: spreading a hop's work over
   the blocks inside it (a hop's FFTs all land in one 64-sample block); decide from the hardware CPU figures.
2. Peak-locked shifting: phase-delta instantaneous frequency, peaks + regions (Laroche-Dolson), phase propagation
   with peaks tracked across frames; tests: a 450 Hz sine snaps to 440 within cents, chords to a mask, strength
   0.5 = halfway, no phasiness in a held tone. Goes in `Engine::frame()` (stereo-linked: analysis of the sum).
3. HPSS: causal median soft masks on the sum, the percussive part bypasses the shifter (`transients`).
4. CPU on the device, then formant preservation if there is headroom.
5. Panel walk-through with the owner, step by step (NEXT_BUILDS §2), then `sc/10_sc_snap.scd`, docs, manual, stick.

Licence: the core and the class are MIT (this repo). `plugin.cpp` includes SuperCollider's GPL headers, so the
built `.so` should be treated as GPL when distributed.
