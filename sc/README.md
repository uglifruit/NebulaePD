# SuperCollider instruments for the Nebulae (uf2)

These run in the **SC bank**: hold Speed, turn Speed clockwise **past Pd**, so the right Speed light turns **blue**.
Then press a lit button. Expect about 5–10 s of silence while SuperCollider starts.

| File | What it is | Needs |
|---|---|---|
| `01_sctest` | Test patch: a plucked saw for checking the controls | Reset to play |
| `02_sc_drift` | Evolving drone / pad | Nothing, it sounds at once |
| `03_sc_strike` | Plucked string with a resonant body | Reset (button or gate), or Record for auto-pluck |
| `04_sc_cloud` | Granular clouds from the audio input | Audio patched in |
| `05_sc_pattern` | Generative sequencer: lead, bell, bass, hat on Euclidean patterns in a scale | Nothing (its own tempo), or a 16th clock into Reset |
| `06_sc_follow` | Listens to a melody and plays a harmony in its key, held or arpeggiated | A melody patched in |
| `07_sc_mosaic` | Rebuilds the input from matching pieces of a stick file (concatenative) | Audio in, and recordings on the stick |
| `08_sc_space` | Diffuse delays into a long reverb, with freeze, duck and shimmer (guide `docs/manual/19_sc_space.md`, design `docs/SC_SPACE.md`) | Audio patched in |
| `09_sc_swarm` | A drone of 32 drifting oscillators that gather onto a chord (guide `docs/manual/19_sc_swarm.md`, design `docs/SC_SWARM.md`) | Nothing, it sounds at once |
| `10_sc_snap` | Polyphonic pitch quantiser: pulls every pitched partial of the input onto a scale or chord (our SpecSnap UGen; guide `docs/manual/19b_sc_snap.md`, design `docs/SC_SNAP.md`). Needs the runtime with SpecSnap: `python tools/scbundle.py --specsnap` builds that `sc_runtime.tgz` (after `tools/specsnap_build.sh`). Tests: `python tools/sc_snap_patch_tests.py` | Audio patched in |
| `10_sc_snapcheck` | Hardware check of our SpecSnap UGen (not an instrument): the input snapped to a scale (Window = strength, Overlap = transients bypass, Start = scale, Pitch = root), Record writes a CPU report to `snapcheck.txt` (docs/SC_SNAP.md). Needs the SpecSnap runtime, as `10_sc_snap` | Audio patched in |
| `11_sc_radio` | A radio whose stations are your files (the stick's `radio/` folder, firmware uf2_4; or root files named `radio_*`): a dial with static between, three bands, scan, seek, a live-input station, recorded stations (guide `docs/manual/19c_sc_radio.md`, design `docs/SC_RADIO.md`) | Files in `radio/` on the stick |
| `12_sc_series` | Per Nørgård's infinity series as a canon: up to 4 voices at 1, ½, ¼, ⅛ speed that always fit; loop, inversion, retrograde, its own voices (guide `docs/manual/19d_sc_series.md`, design `docs/SC_SERIES.md`). Tests: `python tools/sc_series_tests.py` | Nothing (its own tempo), or a clock into Reset |
| `13_sc_west` | A west-coast voice: FM oscillator, sine wavefolder, low-pass gate struck from Reset (guide `docs/manual/19e_sc_west.md`, design `docs/SC_WEST.md`). Tests: `python tools/sc_west_tests.py` | Reset (button or gate), or Freeze to hold it open |
| `14_display` | Utility, not an instrument: starts (or restarts) the HDMI companion display from the stick's `display/` folder; audio passes through. Firmware uf2_8 starts the display by itself, so this is only for a restart (`docs/manual/00_u_display.md`, `display/README.md`) | The `display/` folder on the stick |
| `31-simple` | Technobear's example: a saw drone. **Loud: turn the output down first** | Nothing |

Each control's CV jack adds to its knob, as on every Nebulae instrument. Pitch follows 1 V/oct, and a Pitch click
returns it to the centre.

## 02_sc_drift: drone / pad
Five detuned voices, a morphing oscillator and a drifting resonant filter.

| Control | Does |
|---|---|
| Pitch + V/oct | Pitch, 1 V/oct (click = C4) |
| Start | Oscillator: saw → pulse → sine |
| Size | Detune spread: unison → wide |
| Density | Filter cutoff (80 Hz – 12 kHz) |
| Window | Filter resonance |
| Overlap | Drift depth: the filter and pulse width move |
| Speed (encoder) | Drift rate (slow ↔ fast) |
| Blend | Level |
| Freeze | Sub-octave on/off |
| Source | Chord: adds a fifth and an octave |
| Reset | Swell: the sound dips and blooms back |

Try: Start fully clockwise (sine), Density low, Freeze on for a deep sine drone. Start at noon (pulse), Window up,
Overlap up and Speed slow for a moving resonant pad.

## 03_sc_strike: plucked string
Karplus-Strong string with a pluck-position comb and a wooden body.

| Control | Does |
|---|---|
| Reset (button or gate) | Pluck. A clock or trigger sequence into Reset plays it |
| Pitch + V/oct | Pitch, 1 V/oct (click = C4). A sequencer into Pitch CV + a gate into Reset = a melody |
| Size | Decay (0.3 – 20 s) |
| Density | Brightness of the pluck |
| Window | Body: dry string → resonant wooden body |
| Start | Pluck position: thin (near the bridge) → round (middle) |
| Overlap | Second string: detune and stereo width |
| Record | Auto-pluck on/off (internal clock) |
| Speed (encoder) | Auto-pluck rate (0.5 – 16 per second) |
| Freeze | Sustain: the string rings on |
| Source | Chord: adds a fifth |
| Blend | Level |

## 04_sc_cloud: granular input
A 4-second buffer records the input all the time, and grains read it back pitched and scattered.

| Control | Does |
|---|---|
| Audio in | The source (stereo summed to mono) |
| Start | How far back the grains read (just recorded → 4 s ago) |
| Size | Grain length (20 – 500 ms) |
| Density | Grains per second (1 – 80). The last tenth gives random (dense) grains instead of regular |
| Window | Position scatter around Start |
| Pitch + V/oct | Grain pitch, 1 V/oct (click = original pitch) |
| Overlap | Stereo spread of the grains |
| Speed (encoder) | Pitch scatter: centre (1×) = none; either way = more random detune |
| Blend | Dry / wet |
| Freeze | Stop recording: the buffer holds what it has |
| Reset | A burst of grains |
| Source | Reverse: grains play backwards |

Try: patch a melody in, Blend fully wet, Density at noon, Size small, then Freeze and play with Start and Pitch.

## 05_sc_pattern: generative sequencer
The full guide is in the manual (`docs/manual/18d_sc_pattern.md`); the design and the clock in `docs/SC_PATTERN.md`.
Pitch = root, Start = scale, Size = length, Density = hits, Overlap = mutation, Window = tone, Blend = space,
Speed = tempo (free) / swing (clocked); Reset = 16th clock (scheduled ahead: on time despite the 32 ms latency),
Freeze = lock, Record = mutate, File = home (held: store), Source = voice set B. Tests:
`python tools/sc_pattern_tests.py` (logic in sclang, an NRT render, and the live clock with real OSC pulses).

## 06_sc_follow: it listens and plays along
The full guide is in the manual (`docs/manual/19_sc_follow.md`), the design in `docs/SC_FOLLOW.md`. Pitch = the
harmony interval in scale steps (click = a third), Start = voice, Density = arpeggio, Overlap = voices, Freeze =
hold, Record = below, Source = chromatic, Reset = arpeggio clock, File = arpeggio order. Tests:
`python tools/sc_follow_tests.py` (NRT) and `python tools/sc_osc_tests.py sc/06_sc_follow.scd`.

## 07_sc_mosaic: concatenative resynthesis
The full guide is in the manual (`docs/manual/19_sc_mosaic.md`), the design in `docs/SC_MOSAIC.md`. File = corpus,
Size = grain, Density = match strictness, Start = look-back, Window = search width, Overlap = match features,
Speed = corpus speed, Pitch = transpose; Source = the input's own past, Freeze = freeze the store. Tests:
`python tools/sc_mosaic_tests.py`, `python tools/sc_mosaic_files_test.py`, `python tools/sc_osc_tests.py sc/07_sc_mosaic.scd`.

## 08_sc_space: diffuse delays into a long reverb
The full guide is in the manual (`docs/manual/19_sc_space.md`), the design in `docs/SC_SPACE.md`. Start = delay
time, Size = room size, Density = diffusion, Overlap = delay feedback, Window = decay 0.3-60 s, Blend = dry/space,
Pitch = tone, Speed = movement; Freeze = hold the space (File held = momentary), Record = duck, Source = shimmer,
Reset = clear. Tests: `python tools/sc_space_tests.py` (NRT), `python tools/sc_osc_tests.py sc/08_sc_space.scd`.

## 09_sc_swarm: a drone of drifting oscillators
The full guide is in the manual (`docs/manual/19_sc_swarm.md`), the design in `docs/SC_SWARM.md`. Pitch = note
(click = C2), Size = spread, Density = voices 1-32, Window = wander, Overlap = wave, Speed = breathing, Start = the
chord the swarm gathers onto, Blend = dry/swarm; Source = gather, Reset = shake, Freeze = hold, Record = hush.
Tests: `python tools/sc_swarm_tests.py` (NRT), `python tools/sc_osc_tests.py sc/09_sc_swarm.scd`.

## 11_sc_radio: a radio of your files
The full guide is in the manual (`docs/manual/19c_sc_radio.md`), the design in `docs/SC_RADIO.md`. Start = dial,
Size = fine tune, Speed = scan, Pitch = varispeed, Density = signal, Overlap = fading, Window = band (AM/FM/SW),
Blend = static; File = seek, Reset = random station, Source = live input on the dial, Freeze = stuck signal, Record =
make a station. Tests: `python tools/sc_radio_tests.py` (NRT), `python tools/sc_radio_live_test.py` (the sclang
side, live), `python tools/sc_osc_tests.py sc/11_sc_radio.scd`.

## 12_sc_series: the infinity series as a canon
The full guide is in the manual (`docs/manual/19d_sc_series.md`), the design in `docs/SC_SERIES.md`. Start = where
in the series, Size = loop (fully clockwise = endless), Density = voices 1-4 (each half as fast), Overlap = interval,
Window = timbre, Blend = space, Speed = tempo (clocked: swing), Pitch = root; Reset = clock, Freeze = hold, Record =
retrograde, Source = inversion, File = home. Tests: `python tools/sc_series_tests.py` (logic in sclang, NRT, the
live clock).

## 13_sc_west: a west-coast voice
The full guide is in the manual (`docs/manual/19e_sc_west.md`), the design in `docs/SC_WEST.md`. Start = FM ratio,
Size = FM index, Density = folds, Overlap = decay, Window = shape, Blend = peak, Speed = drift/glide, Pitch = note;
Reset = strike, Freeze = hold open, Record = auto-strike, Source = the input through the folder and gate. Tests:
`python tools/sc_west_tests.py`, `python tools/sc_osc_tests.py sc/13_sc_west.scd`.

## How they were tested
`python tools/sc_nrt_tests.py` renders each patch in SuperCollider 3.10.4, the module's version, on the PC, with
scripted knob moves, and checks the audio:
- no NaN; peak under the limiter;
- drift: pitch at C4 and one octave up within 1.3 cents; the sub-octave; the swell;
- strike: each pluck in tune within 3 cents (C4, F#4, C3); the decay; auto-pluck rate; sustain;
- cloud: grains follow the input pitch; one octave up; no output once the input stops; Freeze holds the buffer.

`python tools/sc_osc_tests.py` runs each patch live in SC 3.10.4 on the PC. The firmware's own `scsender.py` drives
it, and the test reads every control back from the running synth. (This test found a bug in the first versions of
02–04: they stored the synth as `~neb.synth`, and every control was lost. Fixed 2026-11-11.)

PC and module renders matched exactly in the SC probe, so these results carry over. What only the module can tell:
CPU load, the 5 ms control timing, and how it feels.

## Writing your own
Copy `02_sc_drift.scd`. Every control arrives as OSC `/neb/<name> <value>` on port 3000 (Technobear-compatible).
The patch sends each one to the synth argument of the same name, so you only write the SynthDef and its mapping:
- `pitch` 0–1 with 0.6 = click: `60 + (pitch - 0.6) * 60` semitones = 1 V/oct;
- `speed` 0.625 = 1×, 0.5 = stop;
- the knobs 0–1;
- `freeze`, `record`, `source` are 0/1 latches;
- `reset` is a trigger, which the patch sends as `t_reset`.

`_`-prefixed `.scd` files are hidden from the selector (helpers). Check a new file with
`python tools/sctest.py check sc/x.scd`, then `python tools/sc_osc_tests.py sc/x.scd`.

Watch out with Events (`~neb = ()`): a key with the same name as an Event method calls the method instead. `synth`,
`set`, `play`, `stop`, `free`, `group` and `release` are all methods. Keep the Synth in a plain `~nebSynth`.
