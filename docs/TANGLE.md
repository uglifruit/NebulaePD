# tangle.instr: design notes

Built 2026-12-05. A Csound chaos synth in the spirit of Rob Hordijk's Benjolin (our own design and name). The
owner asked for:
- analogue-style PWM;
- resonant stereo multimode filtering;
- switchable XOR feedback;
- a variable register length;
- loop locking;
- external clocking and audio processing;
- five L/R output modes;
- the gate output.

The design was walked through in four rounds (engine, panel, buttons + alt, name). All the decisions below are the
owner's, except where marked *(mine)*. Instrument `instr/tangle.instr`, tests `tools/tangle_sim.py`, guide
`docs/manual/17ii_tangle.md`. Stick `025_tangle.instr`, in the slot freed by parking `bt_storyteller`.

The reference page the owner pointed to (macumbista.net, page 4690) refuses automated fetches (HTTP 403), so the
design follows the standard Benjolin architecture.

## Decisions
| # | Decided | Alternatives offered |
|---|---|---|
| 1 | **Bank:** park `bt_storyteller` (the stick's `parked/` folder); tangle takes slot 25 | park another; a sixth firmware page |
| 2 | **Oscillators independent:** Pitch = OSC1 (1V/oct, click C3); Speed = OSC2 (the clock, 0.1 Hz .. 4 kHz exponential) | Pitch moves both at a locked ratio; switchable |
| 3 | **Gate out = the register's output bit** (`gkeol`, a level) | a pulse per clock; the stepped value over a threshold |
| 4 | **Length 3 .. 16** (Size, with hysteresis). The 3-bit value always reads the last three bits | 3 .. 32; a fixed musical set |
| 5 | **Output mode on File** (press = next, held 1 s = Classic, Classic at every load; no LED can show it). All six knobs stay sound controls | mode on Blend in 5 zones (visible, CV-switchable) |
| 6 | **Filter: nonlinear state-variable**, per sample: LP/BP/HP at once, `tanh` on the band-pass state, self-oscillates | clean `zdf_2pole_mode`; twin-peak band-passes |
| 7 | **PWM: soft comparator** `tanh(G (tri1 − tri2))`, with G = sr / (3 (f1 + f2)) clamped to 3 .. 200 *(G mine)*, so an edge lasts ~1.5 samples at any pitch. Measured: energy above 16 kHz −31 dB vs −18 dB for a hard comparator | hard comparator, oversampled |
| 8 | **Reset = external clock**, OSC2 takes over 2 s after the last gate (as in register) | hard-sync OSC2; both |
| 9 | **Record = the input feeds the register** (the left input's polarity, ±0.01 hysteresis, replaces OSC1's bit) | scramble; a stereo second register |
| 10 | **Alt layer: the filter set** (response, spread, drive, OSC2 → cutoff, chaos, level, fine tune) | an oscillator-shape set |
| 11 | **Mode order as the owner listed them, Classic at load** | remember the mode on the stick |
| 12 | **Name: tangle** (no other product's name) | rungle; chaosbox |
| 13 | *(mine)* Register → OSC1/OSC2 is centred (±2.5 octaves round the knob's frequency at full), so Pitch's note stays the middle | unipolar (up only), as on the hardware |
| 14 | *(mine)* **Fine tune (alt Pitch) is 0 .. +1 semitone, 0 = in tune.** The plan said ±1 centred, but the Source + Pitch alt reset might set `pitch_alt` to 0 rather than the instrument's default (unconfirmed), and that would leave a centred tune a semitone flat | ±1 semitone centred on 0.5 |
| 15 | *(mine)* Cutoff modulation: register → filter ±3 octaves (Blend); OSC2 → filter ±3 octaves (alt Window); spread ±1 octave on the right | — |
| 16 | *(mine)* The data bit: locked = the output bit (the register just turns: period = length); XOR on = OSC1 bit XOR output bit; off = OSC1 bit. Chaos flips the new bit with probability 0 .. 50 % (never while locked) | — |

## Engine notes
- **One `setksmps 1` opcode (`Tangle`) does everything per sample.** It reads its controls from gk globals set by
  instr 10 (no long argument list) and returns left, right and the output bit:
  - two triangle cores;
  - the comparator;
  - the register (clocked by OSC2's rising edge, or the external step);
  - the 3-bit value (with a 0.3 ms slew, the DAC's capacitor);
  - two filters;
  - the mode mix.
- **The filter** is a TPT state-variable filter (Zavalishin's form), with the damping going slightly negative past
  Overlap ≈ 0.9. The band-pass state passes through `2 tanh(bp / 2)` before the state updates. That bounds the
  self-oscillation (pre-DC peak 0.61) and gives the growl. Self-oscillation sits 4 % under the cutoff (666 Hz for
  693 Hz).
- **CPU:** each filter runs only while a mode that is heard uses it (left: Classic/Stereo/External; right:
  Stereo/External). That brought the sweep from 1.40× to 1.19× the factory looper (worst case 1.68× → 1.42×).
- **The mode weights** are `portk` at 7 ms (≈ 20 ms crossfade). They sum to 1 during a change. The filters' input
  crossfades between the PWM and the inputs with the External weight.
- **Levels:** band-pass × 2 (it loses the PWM's strong low partials); the stepped wave at full scale, the pulses at
  0.45. The four oscillator modes measure within 5.6 dB of each other.
- **The gate:** stock `controlhandler.handleEndOfLoop` holds the jack high while `gkeol > 0` (and `gksizestatus` is
  0). It polls once per pass (about 5 ms), so the gate follows the register up to roughly 50-100 steps a second.
  Above that it blurs. No `eol,engine` config is needed.
- **The test bench** reads the engine directly. The automation instrument writes `gaL`/`gaR` before the DC blocker
  (`fout`, raw float) and logs every `gkeol` change (`fprintks`). So the register's values are read mid-step from
  Digital mode, and the gate is compared with them. Remember that instr 1 starts at 1 s in the module's score, so
  test presses must come after it.

## Tests (2026-12-05)
- `wsl … tools/tangle_sim.py`: 26/26 on Csound 6.18.
- `python tools/tangle_sim.py m609`: 1/1 on 6.09.1 (compiles; OSC1 130.81 Hz; a locked loop repeats with a
  correlation of 1.000; no NaN).

| Scenario | Result |
|---|---|
| pitch | OSC1 130.81 Hz at the click, 261.63 Hz at +0.2 |
| osc2 | 57.71 / 480.45 Hz at Speed 0.6 / 0.8 |
| pwm | duty sd 0.26 over OSC1 cycles; −31.3 dB above 16 kHz vs −18.0 dB for a hard comparator |
| lock | random before; repeats every 3, 8, 16 clocks exactly after Freeze |
| xor | OSC1 sampled at a fixed phase: XOR on keeps an 8-step loop turning, off fills the register with one value |
| chaos | chaos 0: an exact loop; 50 %: none; locked: a loop again despite the chaos |
| rungler | 99 % of OSC1 cycles on the 8 levels (5/7-octave steps), all 8 used |
| filter | cutoff: centroid 146 → 2657 Hz; resonance +17.7 dB at the cutoff; LP/BP/HP: +1/−28, −16/−15, −30/0 dB (lows/highs); spread: R/L centroid 1.00 → 1.94; self-oscillation at 666 Hz, bounded; Stereo mode: BP right 10.5 dB fewer lows |
| extclock | 9 steps at the gates, 0 stray, OSC2 again after 2 s |
| record | a 2.5 Hz square on the input: one value → an 8-step pattern |
| external | right = the 200 Hz sine; left = the noise (flat); silent with no input (5e-14) |
| modes | five presses go round; a 1 s hold = Classic; the crossfade keeps 30 % at 5 ms, < 1 % at 60 ms |
| gate | 38/38 steps: gate = the register's output bit |
| level | Classic −6.8/−7.6, Stereo −6.8/−12.4, Dual −7.7/−7.8, Digital −9.4/−7.5 dB; External, filter open, −4.6 dB of its input |
| sweep | 60 s of extremes: bounded, no NaN (pre-DC peak 1.71); CPU 1.19× the factory looper, worst case 1.42× |

## Status (2026-12-05): done
- On the stick as `025_tangle.instr`: Csound user bank, green group, Reset. `bt_storyteller.instr` is in the
  stick's `parked/` folder.
- The rebuilt manual PDF (122 pages, guide on pp. 86-87) and a fresh `nebulae_banks.txt` are on the stick too.
- After eject and re-plug, `tools/stick_verify.py` found 0 bad files.
- Committed and pushed. The owner called it done.

## Hardware questions (if anything turns up)
- **The gate output:** does it follow the register at slow clocks (Speed anticlockwise), and stay clean with Freeze?
- **CPU on the Pi:** 1.2× the looper offline; the worst case (everything at the top, Classic) is 1.4×.
- **Self-oscillation level** against the rest: is it too loud or too quiet?
- **The modes by ear without an LED:** is counting File presses workable, or should the mode move to Blend after all?
- **Speed's range:** is 0.1 Hz .. 4 kHz right (20 Hz in the middle)?
