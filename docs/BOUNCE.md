# 14_bounce (Pd): design and decisions

Built 2026-11-29 while the owner was away: the fourth of the four norns-round picks. After the norns scripts
boingg and rebound (ideas only, no code). Builder `tools/bounce.py`; guide `patches/14_bounce_README.md`; tests
`tools/bounce_tests.py`. Stick: `P_bounce.pd` (the Pd bank's 16th file).

## How it works
- **Per ball** (four, round robin on Reset): a drop sets T = T1 (Start), E = 0, k = 0, A = 1 and schedules a
  `[delay]`. Each bounce: E += T, k += 1, A ×= e^damp, the rate, the pan; then two `vline~` messages, sample
  accurate: the tap (`vd~`, jump to E + 1 ms at 1 ms, then a ramp of (1 − rate) × slice for the pitch) and the
  envelope (0 in 1 ms, A in 2 ms, 0 over the slice). The next bounce after T × e × (1 + scatter), unless it is under
  the shortest bounce or the ball has lived past the buffer, and then it rests (Juggle: dropped again 50 ms later).
- **The tap reads the drop moment:** at E ms after the drop, a delay of E ms is the audio of the drop. So a ball
  carries the sound it was dropped with.
- **Buffer:** `delwrite~` 10 s per side. Freeze feeds the buffer its own output from 9.99 s back and keeps the input
  out, so it loops what it holds; a tap at any delay still reads held sound.
- Control math is `resonator.program()` expressions (old Pd has no `expr`).

## Decided without the owner (all to review)
| # | Decision | Alternatives |
|---|---|---|
| 1 | **Pd**, for Reset in time with no added latency | SC (32 ms) |
| 2 | **An effect first:** each bounce replays a slice of the input from the drop moment; Source = a pitched ping instead | a voice first (pinging a resonator), the input optional |
| 3 | **Knobs:** Start = height (first bounce 30 ms–2 s), Density = elasticity (0.3–0.97), Size = slice (10–500 ms), Overlap = fade per bounce (e^(0..3)), Pitch = slice rate / ping pitch (±2 octaves), Speed = roll (pan +0.08 per bounce at full), Window = tone (low-pass / high-pass, as shift), Blend = dry/wet | Speed = a time scale (gravity) |
| 4 | **Four balls**, round robin | one ball (a new drop restarts it) |
| 5 | **Buttons:** Reset = drop, File = catch all, Source = ping, Freeze = hold the buffer, Record = juggle | File = next pattern |
| 6 | **Alt:** Start = scatter (±30 %), Size = rise (up to +1 semitone per bounce), Density = shortest bounce (5–100 ms). The rest unused | — |
| 7 | **The ping:** a sine at C4 × the rate, the same envelope as a slice | a struck resonator / noise knock |
| 8 | A ball rests after 9.39 s (the slice must stay inside the buffer) | a longer buffer |

## Found on the way
- Ball 1's interval variable `bb_T1` was the same name as the global first-bounce time `bb_T1`, so re-dropping
  ball 1 shortened every ball's height. Per-ball names are now `bb<ball>_<name>`.
- `[sel 0]`'s right outlet passes the value on: a float into `[v name]` sets it instead of reading it. A `[t b]`
  goes in between.

## Tests (`python tools/bounce_tests.py`, 11 scenarios)
geometry (12 bounces at the geometric sum, to 0.01 ms; each in the audio; rests; the drop moment), damping
(0.343 per bounce at e = 0.7, log and audio), pitch (1 kHz → 2 kHz), ping (C4), roll (the pan per bounce as
designed), catch, juggle (4 drops in 3.5 s), freeze (a drop 10 s later replays the held 1 kHz; without Freeze the
new 2 kHz), balls (four at once), runaway (20 s, bounded, no NaN), cpu (0.40 × 07_shimmer).
