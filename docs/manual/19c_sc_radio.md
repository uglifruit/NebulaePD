# sc_radio: a radio whose stations are your files

A SuperCollider instrument. Every audio file in the stick's `radio` folder is a station on a dial. Each one keeps
playing whether you're tuned to it or not, like a broadcast. Between stations there is static, with the nearest
ones fading in and out of it, whistling and warbling as you get close. Your live input can be a station too, and
anything you hear can be recorded into a new one.

**Bank:** SuperCollider (the page and button are in `nebulae_banks.txt` on the stick).

**Stations:** put WAV, AIFF or FLAC files in a folder called `radio` on the stick (needs firmware uf2_4). Until
uf2_4 is installed, files in the stick's root named `radio_…` are used instead. Up to 16 stations, sorted by name.
Each plays its first 10 minutes, looping (less when there are many). **MP3 doesn't work** (the module can't decode
it): convert long recordings first with `python tools/radio_prep.py` on the PC, which makes 10-minute mono WAV
excerpts.

## Panel map
```
            [ speed ]            speed   = SCAN
 start                  size     start   = DIAL
                                 size    = FINE TUNE
 density    [ pitch ]  overlap             (frozen: loop length)
                                   (still between the clicks)
                                 density = SIGNAL  weak -> strong
       blend     window          overlap = FADING
                                 window  = BAND  AM -> FM -> SW
                                 blend   = STATIC level
                                 pitch   = VARISPEED, 1V/oct

 [record]  [file]   [source]  [reset]   [freeze]
  RECORD    SEEK     LIVE IN   RANDOM    STUCK
```

## Controls
| Control | Does |
|---|---|
| **Start** | The dial: sweep across the stations and the static between them |
| **Size** | Fine tune, half a station either way: the whistle and warble right next to a station. While frozen: the length of the stuck loop (40 ms to 1.5 s) |
| **Speed** | Scan: between the two clicks (and on them) the dial stays still; turn past a click and it sweeps by itself, faster further out |
| **Pitch** + 1 V/oct | Varispeed every station, like tape (pitch and speed together; the click = normal). The live input isn't changed |
| **Density** | Signal strength: anticlockwise the static swamps everything, even on a station; clockwise stations come in clean |
| **Overlap** | Fading: how much the reception swells and drops by itself |
| **Window** | The band. **AM** (anticlockwise): mono, narrow, mains hum, crackle; off tune it muffles and whistles. **FM** (noon): wide stereo, bright hiss; off tune it distorts, and a weak station goes mono. **Shortwave** (clockwise): mono, thin, whistles and phasing; off tune the voice shifts up or down |
| **Blend** | The static's level, against the stations (fully anticlockwise = no static, only the stations) |

| Button / jack | Does | LED |
|---|---|---|
| **File** (button or gate) | Seek: jump to the next station up the dial (round to the first after the last), through a soft swish of static | — |
| **Reset** (button or gate) | Jump to a random station, through the same swish. A clock into Reset channel-hops in time | — |
| **Source** (button or gate) | Your live input on the dial (the first slot, far left) or off it. Off, its slot is static | on = on the dial |
| **Freeze** (button or gate) | Stuck signal: a short loop of what you're hearing, static and all, as if the broadcast had caught on a skip. Size sets the loop's length. Press again to let go | on = stuck |
| **Record** (button or gate) | Press to start, press to stop: what you hear (up to 60 s) becomes a new station. There are four recording slots at the far right of the dial; a fifth recording replaces the oldest. Recordings last until the next instrument load | on = recording |

Speed is remembered from the last instrument, so it may arrive on a click: that's still, too. A station you've tuned
stays tuned.

After a Reset, a File press or a scan, the dial stays where it landed. Turn Start a little further and the knob
takes over again: the dial glides back to where the knob points.

## Alt layer (hold Source)
| Control | Does | Default |
|---|---|---|
| alt **Start** | Dial drift: the tuning wanders by itself, like an old set warming up | none |
| alt **Size** | Crackle: more clicks and lightning crashes in the static | the band's own |
| alt **Density** | Speaker: line out → a small transistor speaker (boxy, narrow, a little overdriven) | line out |
| alt **Overlap** | Fading speed: slow swells → fast flutter | slow |
| alt **Window** | Interference: drifting carrier whistles on every band | none |
| alt **Blend** | Room: the radio heard in a room | dry |

Alt values only count once you move the knob.

## Quick start
1. Put a few recordings in a `radio` folder on the stick (speech, music, field recordings: anything works).
2. Load `11_sc_radio` and wait for SuperCollider to start (5 to 10 s). The stations join the dial as they load.
3. Turn **Start** slowly across the dial: static, then a station swimming into tune, then static again. Use **Size**
   for the last bit of tuning.
4. **Window** changes the band: AM, FM, shortwave. **Density** down for a weak, noisy signal; **Overlap** up for
   fading.
5. Press **File** to seek from station to station, or patch a clock into **Reset** to hop at random in time.
6. Press **Freeze** on a good moment: a stuck loop. Turn **Size** for its length.
7. Press **Source** and patch something in: it's on the far left of the dial. Press **Record** twice to turn what
   you hear into a new station on the far right.

## Notes
- The dial has one slot for the live input, one per file, and four for recordings, all evenly spaced: with three
  files, eight slots. Empty slots are static.
- Every station is levelled (a slow automatic gain, as a receiver has), so quiet and loud files sit together.
- The output goes through a limiter at −0.5 dB.
- CPU, measured on the PC with 3 stations: about 6 % of a core. Not measured on the module yet.
