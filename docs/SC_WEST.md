# sc_west (SuperCollider): design and decisions

Built 2026-11-29 while the owner was away: the third of the four norns-round picks. After the norns script
passersby (ideas only, no code). Guide: `docs/manual/19e_sc_west.md`. Patch: `sc/13_sc_west.scd`.

## Decided without the owner (all to review)
| # | Decision | Alternatives |
|---|---|---|
| 1 | **One voice**, mono at heart (stereo only from alt Window's chorus) | polyphony (needs note allocation from one Pitch CV) |
| 2 | **Oscillator:** sine → triangle → saw (Window), linear FM from a sine at a stepped ratio (Start: 15 ratios from 1/4 to 8) with an index (Size) | through-zero FM; a free ratio knob |
| 3 | **Folder:** a smooth sine folder, gain 1–10 on Density; alt Size adds an offset (symmetry → even harmonics) | a hard (triangle) folder; a Buchla 259-style multi-stage folder |
| 4 | **Low-pass gate:** filter and level together (combo mode), a resonant 2-pole low-pass with rq 0.9, cutoff 30 Hz + env² × peak (Blend: 400 Hz–18 kHz), level env^1.2, a vactrol-like curve (-4) | a mode knob (VCA / combo / LPF); a model of the vactrol's slow release |
| 5 | **The strike opens the timbre too:** the folds at 35 %–100 % and the index at 30 %–100 % follow the envelope | fixed timbre |
| 6 | **Speed = drift (left) / glide (right)**, the centre neither | Speed = auto-strike rate |
| 7 | **Buttons:** Reset = strike; Freeze = hold the gate open (a drone); Record = auto-strike (alt Start = rate, 1–16/s); Source = the input instead of the oscillator (levelled, through folder and gate); File unused | File = cycle the strike's routing (to the folds / FM / both); left out because cycling modes are hard to follow without a screen |
| 8 | **Alt:** Start = auto rate, Size = symmetry, Density = modulator detune (up to 3 %), Overlap = attack (1 ms–0.5 s), Window = stereo width, Blend = reverb (FreeVerb2). 0 = the default on each | — |
| 9 | Pitch: the click = C3 | C2 (as the drones) |

## Found on the way
- A closing low-pass gate bends the pitch a little while it closes (the filter's phase sweeps): about −16 cents
  on a 220 Hz input over 0.35 s. It is what a real LPG does, so it stays; the pitch test holds the gate open.
- The folder's harmonics swamp the fundamental fast: at Density 0.6 the odd harmonics carry ~260 × the
  fundamental's energy. That's the sound of folding.

## Tests
`python tools/sc_west_tests.py`: 11 scenarios, 18 checks (silence, pitch C3/C4/F2 within 3 cents, ping and decay,
the gate closing, peak, folds, symmetry, FM, glide, auto-strike, the input, everything moving), and
`python tools/sc_osc_tests.py sc/13_sc_west.scd` (17 controls).
