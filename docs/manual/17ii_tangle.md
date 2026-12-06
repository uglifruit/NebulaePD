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

## Patching ideas (by mode)
The two outputs carry different things in each mode, so it's worth patching them to different places. The outputs
are audio outputs: they can't hold a slow voltage (anything below about 4 Hz fades away), so use the **gate out**,
not the audio outputs, to drive other modules slowly.

| Mode | Patch it like this |
|---|---|
| **Classic** | Left (filtered) is the finished voice: send it to your mixer. Right (raw PWM) is the classic source for your own filter, a wavefolder or a low-pass gate: two different voices from one pattern. |
| **Stereo** | Left and right to a stereo pair, with alt Size to widen it. Or split them: the low-pass as a bass voice kept dry, the band-pass as a lead into a delay or reverb. |
| **Dual** | Left is OSC1 stepping through the register's notes (raise Start; Freeze makes it a repeating sequence). Send it through a VCA opened by an envelope on the **gate out** to play notes. Right is OSC2, the clock you can hear: at audio rates, use it as a second voice or patch it into another oscillator's FM input. |
| **Digital** | Both are raw and harsh, best with Speed past 2 o'clock. Right (XOR) is a ring-mod clang, great into a filter or a wavefolder. Left (the register's stepped wave) is a bit-crushed buzz. At slow Speed, left only clicks at each step. |
| **External** | Drums, a synth or a loop into the inputs: Blend steps the filter with the register, Freeze repeats that pattern, and a clock in **Reset** keeps it in time. **Record** lets your input's own shape write the patterns. The left input feeds the left filter, the right input the right, so mult a mono source into both. |

**The gate out** follows the register's output bit in every mode:
- Into a resonant filter or a low-pass gate: it **pings** it in the register's rhythm.
- Into envelopes and drums: a rhythm Size steps long (with Freeze on) that moves with the sound.
- Into tangle's own **Reset**: each time the bit rises, the register takes one step and then stalls for 2 s before
  OSC2 carries it on. It holds a sound, changes, then holds again (about every 2 s at Speed 11).
- It updates every ~5 ms, so it follows the register up to about 1 o'clock on Speed. Past that it blurs.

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

## Sounds: from metal to bloops
**Speed** is the big dial between the two ends: it sets how fast the register steps.

| Speed | Clock | What you hear |
|---|---|---|
| 8 to 10 o'clock | 0.3 to 2.4 Hz | Slow steps: a melody (Start), a filter sequence (Blend). The gate out is a slow rhythm |
| 10 to 12 | 2.4 to 20 Hz | Fast rhythms and trills |
| 12 to 2 | 20 to 170 Hz | The steps blur into a rough, growling tone |
| 2 to 5 | 170 Hz to 4 kHz | The register runs at audio rate: metallic, clangorous, noisy |

Positions below are o'clock (fully anticlockwise = 7, fully clockwise = 5). "alt" means hold Source and turn.

| Sound | Mode | Settings | Then |
|---|---|---|---|
| **Metallic clang** | Classic | Speed 3, Pitch fully clockwise, Start 1, Size almost anticlockwise (5 steps), Density 12, Window half past 2, Overlap half past 2, Blend 10, alt Window 11 | Unlocked it's noisy and shifting; press **Freeze** and it settles into a steady, inharmonic ring. Size changes its colour |
| **Ring-mod bell** | Digital (listen to the right) | Speed 3, Pitch almost fully clockwise, Start 12, Size fully anticlockwise, Density 11, Freeze on | Pitch and Speed retune the clang; Size changes its pattern |
| **Growl** | Classic | Speed 1, Pitch 12, Start 12, Size 11, Density 1, Window half past 11, Overlap 1, Blend 12 | Speed towards 12 rattles, towards 2 buzzes |
| **Sequencer** | Dual (listen to the left) | Speed 10, Start 12, Size 11 (8 steps), Density fully anticlockwise, Freeze on | Pitch transposes the loop. Gate out → an envelope → a VCA on the left for notes |
| **Wobbling bass** | Stereo | Speed 11, Pitch half past 10, Start 11, Size 10, Density 10, Window 10, Overlap half past 3, Blend 12, alt Window 1, alt Density 8 | The filter swoops once per clock. Continuous, not separate notes |
| **Organic bloops** | Classic (listen to the left) | Pitch fully anticlockwise, Speed 8, Start and Size fully clockwise, Density 10, Window just before 11, Overlap half past 3, Blend 11, **alt Start 12** (band-pass) | Each edge of the slow pulse pings the filter: round drops with gaps between. Window sets how deep they are |
| **Bleeps** | as bloops | Window half past 2, Overlap nearly 4, Blend 2 | Short high bleeps with silence between |
| **Occasional bleeps** | as bleeps | Window half past 1, Pitch still fully anticlockwise, and about −1.5 V into its CV jack | Bursts of bleeps with a second or so of silence. Or use the gate out at slow Speed to ping a filter elsewhere |

**The secret of the pings:** with Pitch at the bottom, OSC1 is slow enough that each edge of the pulse kicks the
resonant filter, which rings and dies away. Keep Overlap just below self-oscillation (about half past 3 to 4).
Past 4 o'clock the filter sings by itself and the gaps fill in. Band-pass (alt Start at 12) keeps the gaps silent;
low-pass lets the pulse's thump through. In Classic the right output (raw PWM) only thumps here, so use the left.

## Notes
- Everything is computed sample by sample. CPU, measured offline: 1.2× the factory granular looper (1.4× with
  everything at the top).
- Changes from the hardware's limits: the register can be 3 to 16 steps (the original has 8), the comparator's
  edges are softened to keep the high notes clean, and there are five output modes.
