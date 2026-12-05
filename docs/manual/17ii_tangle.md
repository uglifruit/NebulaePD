# tangle: two oscillators tangled through a shift register

A Csound chaos synth. Two triangle oscillators are compared to make a pulse wave (PWM). The second oscillator clocks a
shift register that samples the first. Three of the register's bits make a stepped voltage that pushes both
oscillators and the filter around. That loop is what makes it wander between tones, rhythms and chaos. **Freeze**
locks the register into a repeating pattern. **Size** sets how many steps the pattern has. The **gate output** plays
the register's bits as a rhythm.

**Inspired by:** Rob Hordijk's **Benjolin**. Our own design and name, not a copy.

**Bank:** Csound user (the page and button are in `nebulae_banks.txt` on the stick).

## Panel map
```
            [ speed ]            speed   = OSC2  the clock, 0.1 Hz..4 kHz
 start                  size     start   = REG -> OSC1
                                 size    = LENGTH  3 .. 16 steps
 density    [ pitch ]  overlap   density = REG -> OSC2
                                 overlap = RESONANCE
       blend     window          window  = CUTOFF
                                 blend   = REG -> FILTER
                                 pitch   = OSC1, 1V/oct

 [record]  [file]    [source]  [reset]   [freeze]
  INPUT     MODE      XOR       EXT CLOCK LOCK
  FEEDS IT                                  gate out = the register's bit
```

## Controls
| Control | Does |
|---|---|
| **Pitch** + 1 V/oct | OSC1, the tone (the click = C3, 130.8 Hz) |
| **Speed** | OSC2, the register's clock: 0.1 Hz (slow rhythms) to 4 kHz (buzzing chaos) |
| **Start** | How far the register's stepped voltage moves OSC1 (up to ±2.5 octaves round its note) |
| **Size** | Register length: 3 to 16 steps. With Freeze on it's the length of the loop |
| **Density** | How far the register moves OSC2, its own clock: the more, the more chaotic |
| **Window** | Filter cutoff: 30 Hz to 16 kHz |
| **Overlap** | Resonance. It self-oscillates (a sine at the cutoff) near the top |
| **Blend** | How far the register steps the filter cutoff (up to ±3 octaves): sequenced filter sweeps |

| Button / jack | Does | LED |
|---|---|---|
| **Freeze** (button or gate) | Loop lock: the register feeds its own bits back in, so the current pattern repeats every Size steps | on = locked |
| **Source** (button or gate) | XOR feedback: each new bit is OSC1's bit XOR the bit leaving the register (on), or OSC1's bit alone (off). Off follows OSC1 more plainly; on tangles it more | on = XOR |
| **Record** (button or gate) | Your input feeds the register: the left input's polarity replaces OSC1 as the bit it samples. The register then turns your audio into patterns | on = input |
| **Reset** (button or gate) | External clock: each gate steps the register instead of OSC2. OSC2 takes over again 2 s after the last gate | — |
| **File** | Output mode (below): a press = the next one; held 1 s = back to Classic. It starts in Classic every time | — |
| **Gate out** | High while the register's output bit is 1. With Freeze on, a rhythm Size steps long. It updates every ~5 ms, so it's for rhythms, not audio | — |

## Output modes (File)
| # | Mode | Left | Right |
|---|---|---|---|
| 1 | **Classic** | filtered PWM | raw PWM |
| 2 | **Stereo** | low-pass | band-pass |
| 3 | **Dual** | OSC1 (triangle) | OSC2 (triangle) |
| 4 | **Digital** | the register's stepped wave | OSC1 XOR OSC2 (a pulse) |
| 5 | **External** | filtered input L | filtered input R |

No light shows the mode, so count your presses (or hold File for Classic). A change fades over about 20 ms.
In External, the oscillators and the register still run: Blend and alt Window move the filter over your audio.

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Filter response: low-pass → band-pass → high-pass (Classic and External) | low-pass |
| alt **Size** | Stereo spread: the right filter's cutoff ±1 octave | none (middle) |
| alt **Density** | Drive into the filter | a little |
| alt **Window** | OSC2 moves the cutoff (filter FM) | none |
| alt **Overlap** | Chaos: random flipped bits (ignored while locked) | none |
| alt **Blend** | Output level (±12 dB) | 0 dB |
| alt **Pitch** | OSC1 fine tune, up to +1 semitone | in tune |
| alt **Speed** | The Nebulae's input gain | — |

## Quick start
1. Load `025_tangle`: Classic mode, a mid cutoff, some resonance, a little register movement.
2. Turn **Speed** anticlockwise for slow stepped patterns, clockwise for buzzing chaos.
3. Raise **Start** and **Density**: the register moves the oscillators and the patterns start to evolve.
4. When you hear a pattern you like, press **Freeze** to lock it. **Size** sets its length; patch the **gate out**
   to a drum.
5. Raise **Blend** and **Overlap**: the register plays the filter as a sequence.
6. Press **File** for the other modes: Stereo, Dual, Digital, External.
7. Patch a clock into **Reset** to step the register in time. Press **Record** to let your input feed it.

## Notes
- Everything is computed sample by sample. CPU, measured offline: 1.2× the factory granular looper (1.4× with
  everything at the top).
- Changes from the hardware's limits: the register can be 3 to 16 steps (the original has 8), the comparator's
  edges are softened to keep the high notes clean, and there are five output modes.
