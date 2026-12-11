# expanse.instr: design notes

A stereo reverb in the spirit of the **Make Noise Erbe-Verb** (DSP by Tom Erbe). It is our own design and name,
written from the Erbe-Verb manual (v2.4). The algorithm inside the original isn't published, so only the controls and
behaviours it describes are reproduced.

Requested 2026-12-11: "a reverb that is conceptually close to the Erbe Verb". The owner left the engine and the knob
assignments to Claude, and approved the plan before the build.

Guide `docs/manual/17ij_expanse.md`; tests `tools/expanse_sim.py`; stick `026_expanse.instr`.

## What the Erbe-Verb does (from its manual), and where it went
| Erbe-Verb | expanse | Notes |
|---|---|---|
| Size, "coffin" to "heaven"; CV morphs between spaces | **Size** knob (+ its CV jack) | 1.5 ms to 1.2 s base lines (×1 to ×2.05 across the eight), room at noon. Glided, so moving it re-pitches the tail |
| Decay, 0 to 120 % reflection gain, infinity at full CW | **Density** | Reflection gain per pass, not RT60, so decay time follows Size, as on the original |
| Absorb: 0 diffusion / 0 damping at full CCW, full diffusion at 10:00, full damping at full CW | **Window** | Diffusion over the first third, damping after |
| Depth: noon = none, CCW = cyclic (multiphase cascaded chorus), CW = ergodic (random room-dimension shifting, granular at high depth), full CW = shimmer | **Overlap** | Dead zone at noon |
| Speed, 0.5 to 256 cps | **Speed** encoder (+ CV) | 0.01 to 256 Hz |
| Pre-Delay, 7 to 500 ms, independent of Size; sweeping it bends pitch | **Start** | Glided |
| Reverse plays the pre-delay buffer backwards (42 to 500 ms); button toggles, gate is momentary | **Record** (latching) | The Nebulae's Record gate toggles, so there's no momentary version |
| Tilt: lows +12 to −12 dB, highs −24 to +24 dB, unity at noon; the last stage | **Pitch** encoder | Flat at the click |
| Mix | **Blend** | Equal power |
| Tempo input: syncs Pre-Delay/Reverse and Speed to ratios of a clock (1/12 … 12/1, 1/1 at noon) | **Reset** | |
| CV out: an envelope follower of the reverb's energy | the **Pulse** jack (gate) + **Source** (Rein) | The Nebulae has no CV out. The follower drives a gate, and the manual's self-patch (CV out → Decay/Absorb, inverted) is built in as Rein |
| Level (unity at 3:00, drive above) | alt **Start** (unity at 3/4) | |
| Patch idea "Decay Hell": a pad pushes Decay into infinite feedback; on release it wanes | **Freeze** (momentary) | |

## Decisions for review
| # | Decided | Alternatives |
|---|---|---|
| 1 | **Csound.** Per-sample modulated taps (doppler on Size, cyclic and ergodic modulation, audio-rate Speed), the gate out (only Csound can drive it), no SC latency or start-up time; lattice proved the network style cheap | Pd (shimmer's FDN works there, but per-sample modulation is clumsier); SuperCollider (`JPverb`/`Greyhole` are someone else's algorithms, 32 ms latency) |
| 2 | **An 8-line feedback delay network**, even lines left and odd right, Householder mix (lossless), base ratios 1, 1.137, 1.289, 1.427, 1.571, 1.733, 1.867, 2.053 | 4 lines (cheaper, more metallic); a Dattorro plate-style tank |
| 3 | **No block lag in the loop.** All eight `delayr`s are read before any `delayw` writes: Csound matches interleaved pairs in order. Measured: line 0's second pass lands within 1 sample (6.18) and 2 samples (6.09) of 2 × its length. lattice reads last block's mix (a 0.67 ms lag folded into its lengths) | The lag, folded in (wrong at coffin sizes) |
| 4 | **Size** 1.5 ms × 400^Size (30 ms at noon, 600 ms at the top, longest line × 2.05), half-time glide 0.15 s | Size on Pitch with 1V/oct (lattice's choice). Here Pitch went to Tilt, and the Size knob has its own CV jack |
| 5 | **Decay** = 1.2 × Density reflection gain. Past 100 % a soft limiter (`clip` method 0: exactly linear below 0.5, knee to 0.75) holds the level | `tanh` (lattice): it lost ~1 % energy per pass at normal levels, −9 dB over 8 s of "infinite" |
| 6 | **Absorb**: diffusion = 4 input allpasses per side (lattice's, crossfaded in) + an allpass in every line (`valpass`, 22 % of the line, max 20 ms, coefficient 0 → 0.6); damping = a one-pole low-pass in every line, 18 kHz → 900 Hz, plus 20 % broadband absorption at full | Damping as a high shelf |
| 7 | **Depth, cyclic**: a sine per line at Speed, phases k/8 (multiphase), excursion up to 15 ms (45 % of the line), capped so the read never runs backwards (≤ 0.9/(2π·rate)). It cascades through the loop | A separate chorus stage after the tank |
| 8 | **Depth, ergodic**: up to 3/4 of the CW half, a smooth random wander per line (`randi`, the same caps), so the "room dimensions" drift. From there to the top, two heads per line park at random offsets (up to 50 ms) and crossfade at each tick, the crossfade shrinking to 8 % of the period: grains | Wander only; jumps only (parked heads alone barely move a held tone) |
| 9 | **Shimmer**: over the last tenth of Overlap, lines 0 and 1 go through a two-head pitch shifter (60 ms window) inside the loop, 70 % at the top. Interval on alt Overlap: −12, +5, +7, **+12**, +19, +24 | Shimmer on a button; fixed octave |
| 10 | **Speed** 0.5 × 2^((Speed − 0.375) × 14.4): 0.5 Hz at the left click, 6 Hz at the right, 256 Hz at the top | Linear; the clicks as stop/1× (the stock meaning) |
| 11 | **Pre-delay** 7 × (500/7)^Start ms, glided (half-time 80 ms). **Reverse**: two heads read the same buffer backwards over the window (the delay grows twice as fast as time), Hann windows half a window apart, crossfaded with the forward tap over 30 ms | Reverse of the reverb output (reverse-reverb, gated) instead of its input |
| 12 | **Tempo**: two Reset pulses 40 ms–4 s apart make a clock; a steady clock is averaged (within 4 %). Start then picks 15 ratios of the beat (×12 at the left, ×1 at noon, ÷12 at the right), and Speed picks 15 ratios faster to the right. After 2.5 beats (max 4 s) with no pulse it goes back to free | Clock divisions on the alt layer |
| 13 | **Freeze = Infinite, momentary** (`freeze,momentary`): gain ≥ 1, damping bypassed; input still comes in (as on the original at full Decay); on release it wanes back. Mid bands hold within 0.4 dB over 8 s; the top octave darkens (the cubic interpolation, −11 dB at 6–12 kHz over 8 s) | Latching freeze with the input shut (lattice's Hold); an 8-point sinc tap (`deltapx`) was tried: its gain is slightly over 1 in places, so one band took over the held tail |
| 14 | **Source = Rein (latching)**: the wet level above −24 dB pulls Decay down (up to 60 % less) and damping up, by alt Density (default half) | Source = mono/stereo input; Source = reverse |
| 15 | **File = Clear**: gain 0, taps gated, in-loop allpasses flattened and the low cut raised to 5 kHz until the longest line has emptied (+ 80 ms), wet ducked. A 120 % tank otherwise regrows from any residue | Reset = Clear (Reset is the Tempo input here) |
| 16 | **Pulse jack** = the energy follower over a threshold (alt Blend, −60 to −10 dB, default −30), held 150 ms | Pulse on each clock tick |
| 17 | **Tilt** = `pareq` low shelf at 300 Hz (+12 → −12 dB) and high shelf at 2 kHz (−24 → +24 dB), after the tank, before Mix | One first-order tilt around a single pivot |
| 18 | **Alt**: Start = input level; Size = width (M/S, 0 = mono, ×2 at the top); Density = rein strength; Window = low cut in the loop (2 Hz, inaudible, → 600 Hz); Overlap = shimmer interval; Blend = Pulse threshold | |
| 19 | Wet level matched to the dry within −4 … +1 dB at the defaults, a room and a hall | |

## Tests (2026-12-11)
`tools/expanse_sim.py`: 28/28 on 6.18, and 6.09.1 (`m609`) compiles, runs and puts the echoes where 6.18 does. Checked:
- **Timing:**
  - the first reflection arrives at pre-delay + the shortest line (37.0 / 141.2 ms);
  - line 0's second pass arrives at exactly 2 × its length;
  - the pre-delay covers 7–500 ms;
  - the clock's ratios come out at 1 beat and ½ beat.
- **Size:** a sweep re-pitches the tail.
- **Decay:** the tail lengthens ×9 from Density 0.4 to 0.8; at 120 % it rings on and stays bounded.
- **Infinite:** holds the tail, then dies away on release.
- **Absorb:** diffusion lowers the crest factor 9 dB; damping takes 35 dB off the tail above 2 kHz and shortens it.
- **Cyclic:** spreads a held tone (+17 dB outside ±4 Hz), with sidebands at the Speed rate (6 Hz); 256 Hz makes
  sidebands at ±256 Hz.
- **Ergodic:** spreads the tone with no clicks.
- **Shimmer:** the octave appears, or the fifth via alt Overlap.
- **Reverse:** turns a struck tone backwards.
- **Tilt:** +11.9 / −22.8 dB at the left, −11.2 / +24.0 dB at the right.
- **Mix, level, Clear and Rein:** Mix is exact at 0; the wet level sits near the dry; Clear goes > 60 dB down; Rein
  takes 12 dB off a 120 % bloom.
- **Width and the Pulse jack:** width runs from mono to stereo; the Pulse jack is clean.
- **Stress:** a 60 s sweep of every control (alt layer included) stays bounded with no NaN.
- **CPU:** 0.66–0.79× the factory granular looper.

Found on the way:
- `portk`'s third argument (the start value) is ignored by 6.09, and `i(k)` of a k-rate expression is 0 at init in
  both versions, so the glides are written out (`$GLIDE`) and start from i-rate copies of the knobs. With
  `portk … i(kx)`, Size, pre-delay and speed glide up from zero after a load (lattice's Size does this for its first
  ~0.3 s).
- i-rate `min()`/`max()` don't compile in 6.09 ("Unable to find opcode entry for '='"); use conditionals.
- `tanh` as an in-loop limiter costs energy at every pass even at low levels.

## Hardware questions
- CPU on the module (0.7× the looper offline).
- Does Size's range feel right: is noon a room, is the top "heaven"? Does the doppler on moving it feel right?
- Is 120 % (Density at the top) too loud? Is Rein's strength right?
- Reverse: is the feel right? It's fed from the pre-delay, so Start sets the reverse length.
- Ergodic near the top: grainy enough? Too clicky on some material?
- The clicks on Speed (0.5 Hz / 6 Hz): useful places?
