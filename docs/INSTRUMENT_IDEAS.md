# Instrument ideas: Pd, Csound, SuperCollider and the platform

Proposed 2026-11-13. Each idea plays to what its engine, or this module, does best. **★ = on the owner's
shortlist.** **First build: stretch.** SC detail is in `docs/SC_IDEAS.md`, and screen/keyboard ideas are in
`docs/HDMI_KEYBOARD.md`.

Already built (so these don't repeat them):
- Pd: gloop (Echo on the stick), glitch, spectral, topo, shimmer, resonator;
- SC: drift, strike, cloud;
- Csound: Pearls, storyteller.

## What each engine is good at here
| Engine | Strengths | Weaknesses |
|---|---|---|
| **Pd 0.52** (vanilla) | ~5 ms control response, sample-accurate logic and tables: the best engine for clocked, in-time things. `sigmund~` (pitch, partials), `bonk~` (onsets), `bob~` (Moog ladder), `hilbert~`. Our Python builders. uf2 loads `.pd_linux` externals from the stick | a thin DSP library; everything is hand-built |
| **Csound 6.11** | The deepest built-in library: `partikkel`, `paulstretch`, `mincer`/`temposcal`, the `pvs` streaming phase vocoder (`pvscross`, `pvsmorph`, `pvsarp`, `pvsbufread`), `tradsyn`/`sinsyn`, scanned synthesis (`scanu`/`scans`), `prepiano`, `barmodel`, `wgbow`, `reverbsc`, `zdf_ladder`, `diode_ladder`, `vosim`. **Native C++ plugins** through uf2's private plugin folder (proven by Pearls) | control logic is clumsier than Pd's |
| **SC 3.10.4** + sc3-plugins | patterns, polyphony, live code, `FM7`, waveguide/STK/piano models, `JPverb`/`Greyhole`, pitch/beat/key tracking, `Concat` | 32 ms latency, 5–10 s start |
| **The platform** | 4 GB RAM (minutes to hours of audio, where Eurorack MCUs have seconds), 4 cores, a proven Bluetooth stack, the stick, our own firmware, one unused EOL gate out | one engine at a time; no CV out |

Effort: S = a few sessions, M = like topo or resonator, L = bigger. CPU is against one audio core.

## Pure Data
| | Idea | What it is | Effort / CPU |
|---|---|---|---|
| ★ | **chop**: slice sequencer: **built 2026-11-14**, awaiting hardware (`patches/09_chop.pd`, guide `patches/09_chop_README.md`, design `docs/CHOP.md`; our own onset detector instead of `bonk~`, Freeze holds the dice, Source = step 1) | Record a loop or load a stick WAV. It is auto-sliced at its onsets (`bonk~`), and a step sequencer clocked by Reset replays the slices in a new order, with per-step probability, ratchets, reverse and pitch. Freeze locks the pattern, Record re-rolls it, File loads the next WAV. In time, with zero added latency | M / low |
| ★ | **vocoder**: **built 2026-11-14** without a walk-through (the owner was away; decisions to review in `docs/VOCODER.md`), awaiting hardware (`patches/10_vocoder.pd`, guide `patches/10_vocoder_README.md`) | A 20-band channel vocoder. Left in = modulator (voice, drums). The carrier is the right input, or an internal supersaw/noise chord on V/oct. Formant shift, freeze of the spectral envelope, unvoiced-noise detection | S–M / low |
| ★ | **shift**: frequency shifter + barber-pole: **built 2026-11-14** (4 questions, then auto; `patches/12_shift.pd`, design `docs/SHIFT.md`), awaiting hardware | A single-sideband shifter (`hilbert~`) with V/oct-able shift, inside a feedback delay: endlessly rising or falling echoes. Ring-mod mode; opposite shift per side | S / low |
| ★ | **topo kits**: **built 2026-11-14** as a sibling patch without a walk-through (decisions to review in `docs/TOPOKITS.md`), awaiting hardware (`patches/11_topokits.pd`) | topo's patterns playing sample kits from the stick, with kit choice on the alt layer (the Source gate jack stays step-1 reset) | S–M / low |

## Csound
| | Idea | What it is | Effort / CPU |
|---|---|---|---|
| ★ | **stretch**: **built 2026-11-13**, awaiting hardware (`instr/stretch.instr`, guide `docs/manual/15_stretch.md`) | Extreme time-stretch and freeze of stick files or a captured input (`mincer`, phase-locked vocoder): 10×–1000× slower with the pitch unchanged. Start scrubs, Speed = stretch, Pitch = transpose (V/oct), layers, blur and a reverb tail. Measured at 1.2–1.5× the factory looper's CPU | S / medium |
| ★ | **morph**: cross-synthesis: **built 2026-11-14** without a walk-through (decisions in `docs/MORPH.md`), awaiting hardware (`instr/morph.instr`, guide `docs/manual/16_morph.md`) | `pvscross` / `pvsmorph` / `pvsvoc`: one source's spectral envelope on the other (L↔R, or input ↔ stick file). Blend morphs between them, with freeze per side and a spectral arpeggiator (`pvsarp`) on V/oct | M / medium |
| ★ | **scan**: scanned synthesis: **built 2026-11-14** without a walk-through (decisions in `docs/SCAN.md`; `scanu` is missing from the module's Csound, so the string is written out), awaiting hardware (`instr/scan.instr`, guide `docs/manual/17_scan.md`) | A mass-spring string whose shape is the waveform. Knobs = mass, stiffness, damping, centring; Reset strikes it; audio input can excite it | M / low–medium |
| ★ | **pulsar**: a granular oscillator: **built 2026-11-14** without a walk-through (`instr/pulsar.instr`, design `docs/PULSAR.md`), awaiting hardware | `partikkel` as a playable V/oct voice: pulsar/trainlet synthesis, formant grains, per-grain FM, grain masks | M / medium |
| | **plugin ports** | Mutable Instruments' MIT DSP as Csound plugins (the Pearls route), e.g. a Plaits-style macro oscillator or an Elements-style modal voice, renamed | M each |

## SuperCollider (detail in `docs/SC_IDEAS.md`)
| | Idea | What it is | Effort / CPU |
|---|---|---|---|
| ★ | **sc_pattern** (**built 2026-11-14**, `sc/05_sc_pattern.scd`, docs/SC_PATTERN.md) | A generative sequencer with its own 4 voices: Euclidean/probability patterns quantised to a scale; mutate, lock, home | M / low |
| ★ | **sc_follow** (**built 2026-11-14**, auto-designed: docs/SC_FOLLOW.md) | Tracks the input's pitch and beat; adds a harmony in the detected key, a sub-octave, or arpeggios in time | M / medium |
| ★ | **sc_mosaic** (**built 2026-11-14**, auto-designed: docs/SC_MOSAIC.md) | Concatenative resynthesis: the input answered with matching fragments of a stick file | M / medium |
| ★ | **sc_space** (**built 2026-11-14**, auto-designed: `sc/08_sc_space.scd`, docs/SC_SPACE.md) | `Greyhole` diffuse delays into `JPverb`, with freeze and ducking | S / low–medium |

## Drones and listening
Brainstormed 2026-11-14. The owner: "I quite like the idea of drone synths" and "something that detects/interacts
with incoming audio". They picked the first four.

| | Idea | What it is | Engine / effort |
|---|---|---|---|
| ★ | **tanpura**: **built 2026-11-15** (`instr/tanpura.instr`, docs/TANPURA.md) | Four plucked strings with a buzzing (jawari) bridge, cycling by themselves; a clock on Reset takes over | Csound / M |
| ★ | **partials**: **built 2026-11-14** (`patches/13_partials.pd`, docs/PARTIALS.md) | 16 sine partials: masks, stretch, tilt, drift, random deals | Pd / S-M |
| ★ | **chorale**: **built 2026-11-15** (`instr/chorale.instr`, docs/CHORALE.md) | A choir drone singing vowels; chords on Source | Csound / M |
| ★ | **swarm**: **built 2026-11-14** (`sc/09_sc_swarm.scd`, docs/SC_SWARM.md) | 32 drifting detuned oscillators; gathers onto chords | SC / S |
| ★ | **radiate**: **built 2026-11-15** (`instr/radiate.instr`, docs/RADIATE.md; the owner's own idea, after QPAS) | A stereo filter of four resonant peaks: Radiate, shapes, smile, self-oscillation, pings, FM from the right input | Csound / M |
| ★ | **gurdy**: **built 2026-11-15** (`instr/gurdy.instr`, docs/GURDY.md; the owner's idea) | A hurdy-gurdy: bowed drones, crank on Speed, melody on Start, the buzzing dog | Csound / M |
| ★ | **plates**: **built 2026-11-15** (`instr/plates.instr`, docs/PLATES.md; after the Lyra-8) | Eight voices in pairs, touched in on buttons/gates, neighbour FM, hyper LFO, delay, distortion | Csound / M |
| ★ | **veil**: **built 2026-11-15** (`instr/veil.instr`, docs/VEIL.md; after the Vhikk X) | Six drone algorithms on the same overtone/formant/spread/cross-mod knobs, drift, randomise, space, shimmer | Csound / M-L |
| ★ | **register**: **built 2026-11-15** (`instr/register.instr`, docs/REGISTER.md; after the Hikari Monos) | Shift-register noise clocked by Pitch, locked loops, dividers, a Korg 35 filter the register can step | Csound / M |
| ★ | **hex**: **built 2026-11-15** (`instr/hex.instr`; after the Make Noise Strega) | Tones poured into a clocked time/filter experiment, agitated | Csound / M |
| ★ | **cauldron**: **built 2026-11-15** (`instr/cauldron.instr`; after the Make Noise Bruxa) | The same experiment as an input effect, Time on 1V/oct, self-patches | Csound / M |
| ★ | **quartet**: **built 2026-11-15** (`instr/quartet.instr`; after the Neutral Labs Elmyra 2) | Four touch wavetable voices, 11 programs, ladder, runaway delay, bite | Csound / M |
| ★ | **somnus**: **built 2026-11-15** (`instr/somnus.instr`; after the Befaco Oneiroi) | Stereo oscillators + 5 s looper through filter, resonator, echo, ambience; randomise/undo | Csound / M-L |
| ★ | **avalanche**: **built 2026-11-15** (`instr/avalanche.instr`; after the Jolin Lab Tabor) | Four relaxation oscillators kicking each other into rhythms or tones, a shutter, starve, fuzz | Csound / M |
| ★ | **lattice**: **built 2026-11-15** (`instr/lattice.instr`; after the Make Noise Soundhack Plexiphon) | A stereo delay network, modeless from reverb to multi-tap echo, super-infinite | Csound / M |
| ★ | **horizon**: **built 2026-11-15** (`instr/horizon.instr`; after the Bastl Dark Matter) | A feedback loop you play into: drive, boosts, overdrive, dynamics open or duck it | Csound / S-M |
| ★ | **prism**: **built 2026-11-15** (`instr/prism.instr`; after the 4ms SMR) | Six resonant filters on 11 scales, rotating and morphing, odds left / evens right | Csound / M |
| ★ | **tangle**: **built 2026-12-05** (`instr/tangle.instr`, docs/TANGLE.md; the owner's idea, after the Benjolin; four walk-through rounds) | Two triangle oscillators, soft-comparator PWM, a 3-16 step register (XOR, lock, chaos, external clock, input as data), a nonlinear stereo SVF, five output modes, the gate out | Csound / M |
| ★ | **expanse**: **built 2026-12-11** (`instr/expanse.instr`, docs/EXPANSE.md; the owner's request, after the Make Noise Erbe-Verb; engine and panel left to Claude) | An 8-line reverb from coffin to heaven (Size glides with doppler), decay to 120 %, cyclic/ergodic/shimmer modulation to audio rate, reverse, tilt, clock sync, rein, Freeze = infinite | Csound / M |
| ★ | **drip**: **built 2026-12-12** (`instr/drip.instr`, docs/DRIP.md; the owner's brief, adapting their BioMimicry card) | Eight objects in six ecosystems (rain, taps, bounces, contagion, frog chorus, weather) struck as water, wood, stone, glass or metal; Order draws the ecosystem into clock-related rhythm; freeze loop, spook, ears, routable Pulse | Csound / L |
| | **spiral** | An endless rising/falling Shepard–Risset drone | Pd / S |
| | **accrete** | Each note you play is caught as a frozen spectrum and layered in: a drone that builds from your playing (recommended next) | SC or Pd / M |
| | **memory** | Tracks the pitches you play; the most-played become a slowly gathering drone chord | SC / M |
| | **sympathetic** | 24 resonators tuned to the input's key, rung by your sound (sympathetic strings) | Csound or Pd / M |
| | **breathe** | A drone that ducks and darkens while you play and swells in the gaps | Pd / S |
| | **answer** | Call and response: hears a phrase, plays back a variation of its rhythm and contour in the gap | Pd / M-L |

## From norns (2026-11-29)
The owner asked which monome norns scripts (norns.community, monome/we) offer something new here. Ideas only: norns
code is mostly GPL. monome/we (PolyPerc, PolySub, KarplusRings) adds nothing new. Grid/screen/MIDI/crow scripts,
loopers, granular, reverbs and drones are covered already or don't fit a panel without a screen. **★ = picked by the
owner (radio, infinity series, west-coast voice, bounce).**

| | Idea (after) | What it is | Engine / effort |
|---|---|---|---|
| ★ | **radio** (ortf, pirate-radio, uhf): **built 2026-11-29** (`sc/11_sc_radio.scd`, docs/SC_RADIO.md; firmware uf2_4 for the `radio/` folder), awaiting hardware | Stick files as stations on a dial, playing all the time; static and bleed between; AM/FM/shortwave; scan, seek, live input, recorded stations | SC / M |
| ★ | **infinity series** (nørgård): **built 2026-11-29** (`sc/12_sc_series.scd`, docs/SC_SERIES.md, auto-designed), awaiting hardware | Per Nørgård's self-similar melody; layers at ½×, 2×, 4× make canons; interval, offset, scale, voices; clock on Reset | SC / S-M |
| ★ | **west-coast voice** (passersby): **built 2026-11-29** (`sc/13_sc_west.scd`, docs/SC_WEST.md, auto-designed), awaiting hardware | Complex oscillator, wavefolder, FM, a low-pass gate pinged by Reset, glide on V/oct | SC / S-M |
| ★ | **bounce** (boingg, rebound): **built 2026-11-29** (`patches/14_bounce.pd`, docs/BOUNCE.md, auto-designed), awaiting hardware | Balls dropped by a gate bounce faster as they settle (gravity, elasticity); ping a voice or echo the input in accelerating repeats | Pd / S-M |
| | **cellular automaton** (less concepts) | An elementary CA rule on one knob; its cells pick notes for two voices; gate reseeds, Freeze holds | Pd or SC / S |
| | **rungler** (benjolis, blippoo) | Two oscillators, a shift register feeding their pitch, a twin-peak filter | SC / S-M |
| | **turntable** (turntable, rpmate) | Platter inertia, brake/spin-up, scratching from CV on Start | Pd / S-M |
| | **tape wear** (tapedeck) | Saturation, wow and flutter, hiss, dropouts, age | SC or Pd / S-M |
| | **acid line** (acid-test) | A generative bassline with accents and slides into a diode ladder, clocked by Reset | SC / M |
| | **rotary speaker** (leslie) | Doppler and tremolo with rotor inertia | SC or Pd / S |

## The platform (not this round)
| Idea | What it is | Effort |
|---|---|---|
| **BLE-MIDI** | The Nebulae as a Bluetooth MIDI device, on the storyteller's radio stack: knobs/CV/gates out as MIDI, and MIDI in to play any instrument | M–L |
| **time machine** | Always records the last 30–60 min in RAM: scrub back in time, replay what happened 10 minutes ago, save a span to the stick | M |
| **gate out (uf1b)** | Lets Pd/SC drive the EOL jack: gate-out sequencers, drums in / trigger out, clock divide | S–M (firmware) |

## How each one gets built
A design walk-through with the owner comes first (panel, buttons, alt layer), one step at a time. Then:
- **Pd:** a builder in `tools/` called from `tools/gen.py`, with offline batch tests and `wavcheck`;
- **Csound:** an `.instr`, with every opcode checked against the 6.11 source, rendered offline, and CPU measured;
- **SC:** `sc/NN_*.scd` with `tools/sctest.py`, `sc_nrt_tests.py` and `sc_osc_tests.py`.

Each build ends with a manual section in `docs/manual/`, the stick map, and the owner's hardware test.
