# sc_series (SuperCollider): design and decisions

Built 2026-11-29 while the owner was away ("make decisions for me", "carry on to the next ones"): the second of
the four norns-round picks. After the norns script nørgård (ideas only, no code). Guide:
`docs/manual/19d_sc_series.md`. Patch: `sc/12_sc_series.scd`.

## Decided without the owner (all to review)
| # | Decision | Alternatives |
|---|---|---|
| 1 | **The canon:** voice v plays every 2^v-th term (at loop positions that are multiples of 2^v), so it plays the melody 2^v times slower, inverted on odd v. Up to 4 voices (Density) | stretto (all voices at one speed, staggered); Nørgård's rhythmic series |
| 2 | **Pitch:** a series value × the interval (Overlap: 1–4 scale steps) is a scale degree, folded into ±2 octaves; the fastest voice an octave above the root (click = C3) | chromatic steps only; no fold (it drifts out of range as the index grows) |
| 3 | **Start** = the offset into the series, 0–4095 | a smaller range (easier to find places again) |
| 4 | **Size** = loop length 2–64 notes; fully clockwise (> 0.97) = endless (wraps at 65536) | power-of-two lengths only (which keep the canon's alignment exact) |
| 5 | **Window** = timbre, a crossfade mallet → FM bell → reed; **Blend** = JPverb space (as sc_pattern) | voice sets on Source (as sc_pattern) |
| 6 | **Source = inversion, Record = retrograde** (both latches, so their LEDs show the state): the classic serial transforms, and inversion is the series' own symmetry | Source = voice set B, Record = mutate (as sc_pattern) |
| 7 | **Freeze = hold:** the position stops and the voices keep repeating their notes in rhythm | Freeze = stop the sound |
| 8 | **File = home** (back to the loop's start) | File = next scale |
| 9 | **Reset = the clock**, sc_pattern's phase-locked loop and scheduling ahead, one pulse = one note of the fastest voice. Free running: a note every 1 s to 1/16 s on Speed (0.25 s at the centre: 8ths at 120 BPM). Clocked: swing on Speed, as sc_pattern | one pulse = one 16th with the fastest voice on 8ths |
| 10 | **Alt layer:** Start = scale (8 modes + chromatic), Size = note length (0.5–4 steps of its voice), Window = voice spacing (octaves / fifths / unison, in scale steps so the notes stay in the scale), Blend = stereo width. 0 = the default on each (the firmware resets alts to 0 at load). alt Density and alt Overlap are unused | velocity from the series, humanise |
| 11 | Each voice's level rises a little as it gets slower (0.20 … 0.28), accents on its every 4th note | flat levels |

## Found on the way
- **The clock lost a pulse at the start when the clock was much faster than the free tempo.** The second pulse fell
  inside the PLL's window for the step sent at the old tempo, so it waited for two agreeing intervals and the pulse
  got no note. Now the second pulse (the first interval measured) sets the tempo at once and fires if no step was
  sent for it. **The same fix went into `sc/05_sc_pattern.scd`** (its free tempo happens to match the test clock,
  so its tests never showed it); its tests pass.
- sclang: an argument named with a capital (`|L|`) is a class name; the script hung instead of failing.

## Tests
`python tools/sc_series_tests.py`: syntax; 19 logic checks in sclang (the first terms, self-similarity to n = 2000,
the canon, the scale, V/oct, voice rhythm, interval, loop, endless, Freeze, retrograde, inversion, Start, spacing);
an NRT render (bounded, not silent, timbre); and sc_pattern's live clock test (`live`; `liveq` is often skipped on
the PC because the Windows sender's timing wobbles too much to judge, as for sc_pattern).
