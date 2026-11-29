# sc_series: the infinity series as a canon

A SuperCollider sequencer with its own voices, playing Per Nørgård's infinity series: a melody that contains
itself. Every second note of it is the same melody upside down, and every fourth note is the melody again. So
voices that play it at half, a quarter and an eighth of the speed always fit together: a canon that never ends and
never quite repeats.

**Bank:** SuperCollider (the page and button are in `nebulae_banks.txt` on the stick).

## Panel map
```
            [ speed ]            speed   = TEMPO  (clocked: swing)
 start                  size     start   = WHERE in the series
                                 size    = LOOP  2..64, CW = endless
 density    [ pitch ]  overlap   density = VOICES 1..4
                                 overlap = INTERVAL  1..4 steps
       blend     window          window  = TIMBRE mallet/bell/reed
                                 blend   = SPACE
                                 pitch   = ROOT, 1V/oct (click C3)

 [record]  [file]   [source]  [reset]   [freeze]
  BACKWARDS HOME     INVERT    CLOCK     HOLD
```

## Controls
| Control | Does |
|---|---|
| **Pitch** + 1 V/oct | The root: the click = C3. The fastest voice plays an octave above it |
| **Start** | Where in the series to begin: 4096 places, each a different melody of the same family |
| **Size** | The loop: 2 to 64 notes of the fastest voice, then back to the start. Fully clockwise = endless |
| **Density** | Voices, 1 to 4. Each new voice plays half as fast as the one before, lower down (alt Window) |
| **Overlap** | The interval: one step of the series = 1, 2, 3 or 4 steps of the scale. Small = stepwise and close; large = leaping |
| **Window** | Timbre: a soft mallet → an FM bell → a reed |
| **Blend** | Space: a reverb |
| **Speed** | Free running: the tempo, from a note a second to 16 a second (4 a second at the centre). With a clock in Reset: swing, right of the right click |

| Button / jack | Does | LED |
|---|---|---|
| **Reset** (button or gate) | Clock: one pulse = one note of the fastest voice. The patch measures the clock and sends each note ahead, so notes land on the pulses despite SuperCollider's latency. No clock = it runs at its own tempo; a clock after a pause restarts the loop | — |
| **Freeze** (button or gate) | Hold: the series stops where it is and the voices repeat their notes, in rhythm | on = held |
| **Record** (button or gate) | Backwards: the series runs in reverse (retrograde) from where it is | on = backwards |
| **Source** (button or gate) | Invert: the melody upside down | on = inverted |
| **File** (button or gate) | Home: back to the start of the loop | — |

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Scale: major, minor, dorian, phrygian, lydian, mixolydian, major pentatonic, minor pentatonic, chromatic | major |
| alt **Size** | Note length: short → long and ringing | short |
| alt **Window** | Voice spacing: an octave lower each → a fifth lower each → all in unison | octaves |
| alt **Blend** | Stereo: wide → mono | wide |

Alt values only count once you move the knob.

## Quick start
1. Load `12_sc_series` and wait for SuperCollider to start (5 to 10 s): one voice, the series from its beginning.
2. Turn **Density** up: a second voice at half speed joins, then a third and a fourth. Listen to them fitting.
3. Turn **Start** for another part of the series, **Overlap** for wider leaps, alt **Start** for another scale.
4. Turn **Size** down for a short repeating phrase; fully clockwise for the endless series.
5. **Source** turns it upside down, **Record** runs it backwards, **Freeze** holds it.
6. Patch a clock into **Reset** to play it in time with the rest of your rack.

## Notes
- The series: a(0) = 0, a(2n) = −a(n), a(2n + 1) = a(n) + 1, so 0 1 −1 2 1 0 −2 3 −1 2 0 1 2 −1 −3 4 … Voice v plays
  every 2^v-th note, which is the melody itself 2^v times slower (upside down on the second and fourth voices).
- The output goes through a limiter at −0.5 dB. CPU not measured on the module yet (a few notes at a time).
