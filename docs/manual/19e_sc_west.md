# sc_west: a west-coast voice

A SuperCollider voice in the west-coast style: a complex oscillator, a wavefolder and a low-pass gate. Strike it
from Reset and it rings like a struck bar: bright at first, darkening and dying away, the folds and the FM closing
with it. Hold the gate open with Freeze for a drone, or run your own sound through the folder and the gate.

**Bank:** SuperCollider (the page and button are in `nebulae_banks.txt` on the stick).

## Panel map
```
            [ speed ]            speed   = DRIFT <- -> GLIDE
 start                  size     start   = FM RATIO (stepped)
                                 size    = FM INDEX
 density    [ pitch ]  overlap   density = FOLDS
                                 overlap = DECAY 30 ms .. 4 s
       blend     window          window  = SHAPE sine/tri/saw
                                 blend   = PEAK  dark -> bright
                                 pitch   = NOTE, 1V/oct (click C3)

 [record]  [file]   [source]  [reset]   [freeze]
  AUTO      -        INPUT     STRIKE    HOLD
```

## Controls
| Control | Does |
|---|---|
| **Pitch** + 1 V/oct | The note: the click = C3 |
| **Start** | FM ratio, stepped: 1/4, 1/2, 3/4, 1, 5/4, 3/2, 2, 5/2, 3, 7/2, 4, 5, 6, 7, 8 times the note. Whole numbers stay harmonic; the halves and quarters give bell-like and sub tones |
| **Size** | FM index: none → deep. The strike opens it a little more |
| **Density** | Folds: none → many. The folder adds harmonics, and turning it sweeps them; the strike opens it a little more |
| **Overlap** | Decay of the gate: 30 ms (a click, a pluck) → 4 s (a long ring) |
| **Window** | The shape before the folder: sine → triangle → saw |
| **Blend** | Peak: how bright the gate opens on a strike (400 Hz → 18 kHz) |
| **Speed** | Left of the centre: drift, the pitch wanders like an old oscillator (up to 25 cents). Right of it: glide between notes (up to 2 s). The centre: neither |

| Button / jack | Does | LED |
|---|---|---|
| **Reset** (button or gate) | Strike: ping the low-pass gate. A sequencer into Pitch and a gate into Reset play it | — |
| **Freeze** (button or gate) | Hold: the gate stays open, a drone. The knobs shape it live | on = held |
| **Record** (button or gate) | Auto-strike: the gate is struck by an internal clock (alt Start = its rate) | on = auto |
| **Source** (button or gate) | Input: your sound (both inputs, levelled) instead of the oscillator, through the folder and the gate | on = input |
| **File** | Not used | — |

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Auto-strike rate: 1 to 16 a second | 1 a second |
| alt **Size** | Fold symmetry: odd harmonics only → even ones too (a hollower → a fuller sound) | symmetric |
| alt **Density** | Modulator detune: up to 3 % sharp, so the FM beats and shimmers | exact |
| alt **Overlap** | Attack: a ping → a slow swell (up to 0.5 s) | a ping |
| alt **Window** | Stereo width: mono → a wide chorus | mono |
| alt **Blend** | Reverb | dry |

Alt values only count once you move the knob.

## Quick start
1. Load `13_sc_west` and wait for SuperCollider to start (5 to 10 s). It's silent until struck.
2. Press **Reset**: a short, bright ping on C3. Turn **Overlap** up for a longer ring.
3. Turn **Density** for folds and **Size** for FM; **Start** picks the FM ratio (try 3/2 or 7/2 for bells).
4. Patch a sequencer into **Pitch** and its gate into **Reset**. **Speed** right of the centre for glide.
5. Press **Freeze** for a drone and sweep **Density** and **Window** by hand or with CV.
6. Press **Source** and patch a drum loop in: every strike gates and folds your sound.

## Notes
- The folder is a smooth sine folder; at high notes and many folds it can alias (part of the character).
- The output goes through a limiter at −0.5 dB. CPU not measured on the module yet (one voice).
