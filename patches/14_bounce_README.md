# bounce: bouncing-ball echoes

A Pure Data effect. Press Reset (or send it a gate) and a ball drops: it bounces back sooner and sooner, like a
real ball settling on a table, until it rests. Every bounce replays a slice of your input from the moment of the
drop, so the sound comes back in faster and faster repeats, rolling across the stereo field if you like. Or every
bounce can ping a pitched tone instead. Up to four balls bounce at once.

**Bank:** Pd (the page and button are in `nebulae_banks.txt` on the stick). Repo file: `14_bounce.pd`.

## Panel map
```
            [ speed ]            speed   = ROLL  centre = still
 start                  size               left / right per bounce
                                 start   = HEIGHT  30 ms .. 2 s
 density    [ pitch ]  overlap   size    = SLICE  10 .. 500 ms
                                 density = BOUNCE  dead -> lively
       blend     window          overlap = FADE per bounce
                                 window  = TONE  dark <-> bright
                                 blend   = dry <-> bounces
                                 pitch   = PITCH, 1V/oct

 [record]  [file]    [source]  [reset]   [freeze]
  JUGGLE    CATCH     PING      DROP      HOLD
```

## Controls
| Control | Does |
|---|---|
| **Start** | Height: how long until the first bounce, 30 ms to 2 s |
| **Density** | Bounce (elasticity): anticlockwise = a dead ball, a few quick bounces; clockwise = a lively one that bounces many times, slowly speeding up |
| **Size** | Slice: how much of the input each bounce plays, 10 to 500 ms |
| **Overlap** | Fade: how much quieter each bounce is than the last. Anticlockwise = every bounce at full level |
| **Pitch** + 1 V/oct | Pitch of the slices (two octaves up or down; the click = as played), and of the ping |
| **Speed** | Roll: at the centre the ball stays where it is; turn either way and each bounce lands further left or right, so it rolls off to one side as it settles |
| **Window** | Tone of the bounces: anticlockwise = darker (a low-pass), noon = open, clockwise = thinner (a high-pass) |
| **Blend** | Dry input ↔ bounces (equal power) |

| Button / jack | Does | LED |
|---|---|---|
| **Reset** (button or gate) | Drop a ball. Each drop takes the next of four balls, so drops can overlap; a clock into Reset keeps them coming | — |
| **File** | Catch: every ball stops at once | — |
| **Source** (button or gate) | Ping: each bounce plays a short pitched tone (C4 at the Pitch click) instead of the input | on = ping |
| **Freeze** (button or gate) | Hold: the 10 s buffer stops taking in new sound and loops what it holds; balls dropped now bounce that | on = held |
| **Record** (button or gate) | Juggle: a ball now, and every ball is dropped again 50 ms after it rests: endless bouncing | on = juggling |

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Scatter: an uneven floor, each bounce up to 30 % early or late | none |
| alt **Size** | Rise: each bounce up to a semitone higher than the last | none |
| alt **Density** | Shortest bounce: where the ball comes to rest, 5 to 100 ms | 5 ms |

Alt values only count once you move the knob.

## Quick start
1. Load `P_bounce` and patch a sound in: a drum loop, a voice, a synth.
2. Press **Reset**: the sound from that moment bounces back, faster and faster, and rests.
3. **Start** for a higher drop, **Density** for a livelier ball, **Size** for longer slices.
4. **Speed** off the centre: the bounces roll off to one side. **Overlap** up: they fade as they go.
5. Patch a clock into **Reset** for bouncing rhythms in time, or press **Record** to juggle.
6. Press **Source** with nothing patched in for a bouncing pinged tone; **Pitch** and alt **Size** tune it.

## Notes
- Each bounce is a slice of the input from the moment the ball was dropped, not from the moment of the bounce:
  the ball "carries" the sound it was dropped with.
- A ball rests when its bounces get shorter than the shortest bounce (alt Density) or after about 9 s.
- CPU, measured offline with four balls juggling: about 0.4 × 07_shimmer.
