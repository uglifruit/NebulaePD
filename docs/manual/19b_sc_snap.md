# sc_snap: pull any sound onto a scale

A SuperCollider effect for audio in. Every pitched partial of the input (a melody, a chord, a pad, a whole mix)
is pulled onto the notes of a scale or chord, polyphonically, while drums and noise pass as they are. Turn it up
gently for tuning, fully for a hard quantise, or switch scales live and let a sequencer move the key. Our own
SpecSnap UGen does the work: it needs the `sc_runtime.tgz` on the stick that carries it.

**Bank:** SuperCollider (the page and button are in `nebulae_banks.txt` on the stick).

## Panel map
```
            [ speed ]            speed   = MODE (each click
 start                  size               = the scale)
                                 start   = SCALE (13)
 density    [ pitch ]  overlap   size    = GLIDE
                                 density = SNAP amount
       blend     window          overlap = TRANSIENTS pass
                                 window  = BASS split
                                 blend   = dry <-> snapped
                                 pitch   = ROOT, V/oct
                                           (click = C)

 [record]  [file]    [source]  [reset]   [freeze]
  RAW       BYPASS    LOW LAT   SAMPLE    HOLD
            (held)              ROOT
```

## Controls
| Control | Does |
|---|---|
| **Start** | The scale or chord, thirteen zones: chromatic, major, minor, harmonic minor, dorian, major pentatonic, minor pentatonic, whole tone, major chord, minor chord, sus4, 7th, fifths |
| **Pitch** + 1 V/oct | The root: the click = C, one semitone per step. A sequencer into V/oct changes the key or the chord live |
| **Density** | Snap amount: anticlockwise = none (the input as it is); clockwise = every partial exactly on its note; in between, each is pulled part of the way |
| **Size** | Glide: how fast a note slides to its target when the target changes. Anticlockwise = at once (a hard step); clockwise = up to 2 s (a slow bend) |
| **Window** | Bass split: below this frequency the sound is left as played. Anticlockwise = everything snaps; turning up raises the split from 30 Hz to 2 kHz, so a bass line or a kick stays natural while the melody and chords snap |
| **Overlap** | Transients: how much of the drums, clicks and attacks bypass the shifter. Clockwise keeps hits sharp |
| **Blend** | Dry ↔ snapped (both delayed the same, so any mix is clean) |
| **Speed** | Mode: the scale's step pattern turned round the root: C major → C dorian → C phrygian … (on a chord: its other shapes). Each click = the scale as listed |

| Button / jack | Does | LED |
|---|---|---|
| **Freeze** (button or gate) | Hold: the snapped sound rings on as it is (the input is ignored) until you press again; fades in and out | on = held |
| **Reset** (button or gate) | Sample the root: once pulses arrive here, V/oct is read only at each pulse, so key changes land on the beat. No pulse for 2 s = V/oct moves the root at once again | — |
| **Record** (button or gate) | Raw: every partial snaps on its own, so harmonics bend off their notes (metallic, bell-like). Off = natural: harmonics follow their note | on = raw |
| **Source** | Low latency: FFT 2048, about 55 ms instead of 95 ms; bass is blurrier. It crossfades when you switch | on = 2048 |
| **File** (hold) | Bypass while held: the plain input, with the same delay, to compare | — |

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Window** | Fine tune: ±50 cents (noon = A4 at 440 Hz), to match a slightly detuned source | 440 Hz |

Alt values only count once you move the knob.

## Quick start
1. Patch a melody, a pad or a chord into the input. Load `10_sc_snap` and wait for SuperCollider (5 to 10 s).
2. Turn **Density** fully clockwise and **Start** to major: everything lands on C major. Turn **Pitch** for
   another key.
3. Try a slow pitch sweep from a VCO: it becomes a staircase. Turn **Start** to a pentatonic or a chord, and
   **Speed** for the modes.
4. **Size** up for slides between the notes; **Window** up to leave the bass alone; **Overlap** up on drums.
5. **Freeze** holds the chord you have; **Record** for the metallic version; hold **File** to hear the dry input.

## Notes
- The output is about 95 ms late (FFT 4096 + the limiter; 55 ms with Source on), dry and snapped alike.
- Unpitched sound (most drums, noise, breath) passes unchanged by design: there is nothing to snap.
- Two partials closer than about 25 Hz (50 Hz with Source on) can't be told apart and pass less changed: near a
  semitone around A4, more in the bass, much less high up.
- CPU on the module: about 8 % (measured with the check patch, one unit at FFT 4096).
- The output goes through a limiter at −0.2 dB (10 ms).
