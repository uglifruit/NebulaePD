# expanse: a reverb from a coffin to the heavens

A Csound stereo reverb. One knob takes the space from a tiny box to an impossibly large hall, and moving it bends
what's already ringing. Decay goes past infinity. The modulation moves from chorus through randomly shifting walls
to shimmer. The reverb can also play backwards, follow a clock, and rein itself in.

**Inspired by:** Make Noise **Erbe-Verb** (DSP by Tom Erbe). Our own design and name, not a copy.

**Bank:** Csound user (the page and button are in `nebulae_banks.txt` on the stick).

## Panel map
```
            [ speed ]            speed   = SPEED of the modulation
 start                  size               0.01 .. 256 Hz
                                 start   = PRE-DELAY 7 .. 500 ms
 density    [ pitch ]  overlap   size    = SIZE  coffin .. heaven
                                 density = DECAY  0 .. 120 %
       blend     window          overlap = DEPTH  chorus <- 0 -> random
                                           .. shimmer at the top
                                 window  = ABSORB  diffuse, then dark
                                 blend   = MIX  dry <-> wet
                                 pitch   = TILT  flat at the click

 [record]  [file]    [source]  [reset]   [freeze]
  REVERSE   CLEAR     REIN      TEMPO     INFINITE
  (on/off)            (on/off)  (clock)   (held)
```

## Controls
| Control | Does |
|---|---|
| **Size** | The space: a coffin at the left, a room at noon, a plate past 1 o'clock, a hall around 3, the heavens at the right. It glides: turning it while the reverb rings bends the pitch of what's in it |
| **Density** | Decay: how much each reflection gives back, 0 to 120 %. Around five-sixths it rings on; above that it grows until a soft limiter holds it |
| **Window** | Absorb. The first third adds diffusion: separate echoes blur into a smooth wash. Past that it adds damping: darker and shorter, like rugs and people in the room |
| **Overlap** | Depth of the modulation. Noon: none. Left: a multiphase chorus, from a gentle shimmer of detune to doppler swirls. Right: the walls move at random, grainy near the top. The last tenth: shimmer (pitch-shifted reflections, an octave up unless you change it) |
| **Speed** | Speed of that modulation, 0.01 to 256 Hz. The left click is about 0.5 Hz, the right about 6 Hz. At the top it reaches audio rate: metallic tones |
| **Start** | Pre-delay: 7 to 500 ms before the reverb starts, separate from Size. Sweeping it bends the pitch. In reverse, it sets the length of each reversed piece |
| **Pitch** | Tilt, the last stage. At the click it's flat. Left: lows up to +12 dB, highs down to −24 dB (thick, thunderous). Right: lows down, highs up to +24 dB (thin, bright) |
| **Blend** | Mix: dry ↔ wet |

| Button / jack | Does | LED |
|---|---|---|
| **Record** (button or gate) | Reverse on/off: the reverb is fed from the pre-delay played backwards, in pieces as long as the pre-delay | on = reverse |
| **Freeze** (button or gate) | Infinite (momentary): while held, or while a gate is high, nothing is lost and the sound keeps coming in. Let go and it wanes back to the Decay setting | on while held |
| **Source** | Rein on/off: when the reverb gets loud, its own level pulls Decay down and darkens it. Useful at high Decay | on = rein |
| **Reset** (button or gate) | Tempo. Send a clock (or tap twice): Start then picks ratios of the beat (×12 at the left, one beat at noon, ÷12 at the right) and Speed picks multiples of it. With no pulse for 2.5 beats it's free again | flashes |
| **File** | Clear: the reverb empties at once | — |
| **Pulse** out | High while the reverb is louder than a threshold (alt Blend): its loudness as a gate | — |

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Input level (unity at three quarters, drive above) | unity |
| alt **Size** | Stereo width: mono at the left, normal at noon, extra wide at the right | normal |
| alt **Density** | Rein strength | half |
| alt **Window** | Low cut inside the reverb (stops a long or infinite tail from booming) | off |
| alt **Overlap** | Shimmer interval, six steps: −12, +5, +7, +12, +19, +24 semitones | +12 |
| alt **Blend** | Pulse threshold, −60 to −10 dB | −30 dB |

## Quick start
1. Load `expanse` and play into it, with **Blend** around 11 o'clock.
2. Turn **Size**: from a box to a hall to the heavens. Turn it while it rings to bend the tail.
3. **Density** lengthens the tail; **Window** smooths it and then darkens it.
4. Move **Overlap** left for chorus and doppler, right for drifting walls, and fully right for shimmer. **Speed** sets
   how fast.
5. Hold **Freeze** to keep everything ringing; let go and it fades. **File** empties it.
6. Press **Record** for reverse, with **Start** setting how long each backwards piece is.
7. Patch a clock into **Reset** to lock the pre-delay and the modulation to it.

## Some spaces (from the Erbe-Verb manual's starting points)
| Space | Size | Start | Density | Window | Overlap |
|---|---|---|---|---|---|
| Room | noon | noon | noon | 2 o'clock | noon |
| Plate | 1 o'clock | left | 1 o'clock | 10 o'clock | noon |
| Hall | 3 o'clock | 11 o'clock | 1 o'clock | 11 o'clock | 1 o'clock |
| Ambient | 4 o'clock | 11 o'clock | 2 o'clock | 11 o'clock | 2–3 o'clock |
| Shimmer | 4 o'clock | 11 o'clock | 2 o'clock | 11 o'clock | right |
| Reverse | left | 3 o'clock to right | left | left | noon, **Record** on, Blend right |
| Heaven | right | right | right | — | — |

## Notes
- Decay works per reflection, as on the original, so a bigger space rings longer at the same Density.
- Infinite keeps the middle of the sound for as long as you hold it; the very top slowly darkens.
- CPU, measured offline: about three quarters of the factory granular looper.
