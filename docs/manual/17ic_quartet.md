# quartet: four wavetable voices, eleven programs, a delay that runs away

A Csound drone of four wavetable voices. Three buttons play voices like touch pads, and the fourth voice drones
on Source. Each voice is reshaped by one of eleven programs on File. Then the mix is saturated, filtered by a
ladder filter, sent through a delay whose feedback goes past 100 %, and bitten by a destructive distortion.

**Inspired by:** Neutral Labs **Elmyra 2**. Our own design and name, not a copy.

**Bank:** Csound user (the page and button are in `nebulae_banks.txt` on the stick).

## Panel map
```
            [ speed ]            speed   = LFO on CUTOFF  none between
 start                  size               the clicks
                                 start   = TUNING  voices apart (micro)
 density    [ pitch ]  overlap   size    = WAVE  the wavetable position
                                 density = MOD  the program's amount
       blend     window          overlap = FEEDBACK  100% at noon
                                 window  = CUTOFF
                                 blend   = BITE
                                 pitch   = NOTE, 1V/oct (click = C2)

 [record]  [file]    [source]  [reset]   [freeze]
  VOICE 1   PROGRAM   VOICE 4   VOICE 2   VOICE 3
  (hold)              (drone)   (hold)    (hold)
```

## Controls
| Control | Does |
|---|---|
| **Pitch** + 1 V/oct | The lowest voice (the click = C2) |
| **Start** | Tuning: how far apart the four voices sit (voice *n* is *n* × Start × 12 semitones up), unquantised, so microtonal. alt Start past noon rounds to semitones |
| **Size** | Wave: the position in the wavetable (sine → triangle → saw → square → pulse → formant → bell → buzz) |
| **Density** | Mod: the amount of the program on File |
| **Window** | Cutoff of the ladder low-pass (alt Pitch = resonance) |
| **Overlap** | Delay feedback: 100 % at noon, more beyond (it runs away, held by a soft limiter) |
| **Speed** | LFO on the cutoff. Between the clicks: none. Clockwise a sine, anticlockwise sample & hold, faster towards the ends |
| **Blend** | Bite: drive that grows over the whole turn, a fold joining past 2 o'clock, and a filter that closes as it bites harder. The loudness stays put and the deep bass stays clean (fully anticlockwise = clean) |

| Button / jack | Does | LED |
|---|---|---|
| **Record** (button or gate) | Touch voice 1: it sounds while held or while a gate is high | on while touched |
| **Reset** (button or gate) | Touch voice 2 | on while touched |
| **Freeze** (button or gate) | Touch voice 3 | on while touched |
| **Source** (button or gate) | Voice 4 drones | on = droning |
| **File** | The program: a press steps on to the next (eleven go round, see below); **hold 1 s** = back to the first (unison) | — |

## The programs (File) and what Density does in each
Size (the wave) and Start (the tuning) work the same in every program. Density is the program's amount:

| # | Program | Density, anticlockwise → clockwise |
|---|---|---|
| 1 | Unison (at load) | two detuned copies, in tune → ±30 cents apart |
| 2 | Sub-oscillators | sine subs an octave and two octaves down: none → full |
| 3 | Chord | seven zones: the note alone, octaves, fifth + octave, major, minor, sus4, seventh |
| 4 | Waveshaper | folding: gentle → heavy |
| 5 | Saturation | drive: clean → square-ish |
| 6 | Bitmangler | bit depth: 12 bits → 1.5 bits |
| 7 | Sample-rate reduction | none → harsh (slow at first, fast towards the end) |
| 8 | Noise | the wave → mostly noise tuned round the note |
| 9 | DJ filter | low-pass closing anticlockwise of noon (nearly silent at the end), **open at noon**, high-pass opening clockwise |
| 10 | Dual wave | a second wave mixed in, one step further along the table → six steps further |
| 11 | Hard sync | sync ratio 1 → 8: brighter, vocal sweeps as you turn |

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Past noon: the tuning rounds to semitones | off (microtonal) |
| alt **Size** | Delay mix | about a third |
| alt **Density** | Envelope: attack and release, short → long | short |
| alt **Overlap** | Delay time (10 ms to 1.6 s) | ~0.25 s |
| alt **Pitch** | Filter resonance | a little |
| alt **Window** | Reverb size | medium |
| alt **Blend** | Reverb amount (a stereo reverb after) | a little |
| alt **Speed** | The Nebulae's input gain | — |

Your input joins after the delay, into the bite.

## Quick start
1. Load `quartet` and press **Source**: voice 4 drones.
2. Hold **Record**, **Reset** or **Freeze** to bring in voices 1–3 (or patch gates into them).
3. Turn **Size** through the waves, press **File** for a program and turn **Density** for its amount (hold
   **File** for a second to get back to the first program).
4. **Overlap** past noon for runaway echoes; **Blend** to bite; **Speed** past a click for the LFO.

## Notes
- The mix is saturated before the filter, as on the original, so even sine voices carry a little grit.
- A limiter at the output keeps chords and a runaway delay in range without clipping them.
- CPU, measured offline: about half the factory granular looper, reverb included (less with all four voices on).
