# sc_radio (SuperCollider): design and decisions

Built 2026-11-29. The owner asked which norns scripts offer something new on the Nebulae, picked four (radio,
infinity series, west-coast voice, bounce), and asked whether Radio could use files from a folder called `radio`.
Radio is after the norns scripts ortf, pirate-radio and uhf: **ideas only**, no code (they are GPL; this repo is
MIT). Guide: `docs/manual/19c_sc_radio.md`. Patch: `sc/11_sc_radio.scd`.

## Decided with the owner (walk-through, all recommended options)
| Step | Decision |
|---|---|
| Files | A `radio/` folder on the stick (firmware uf2_4 copies it), with a fallback to root files named `radio_*` until uf2_4 is installed |
| Engine | SuperCollider (streams nothing: files are loaded into RAM, see below; the SC bank has room) |
| Between stations | Static, with the neighbours bleeding through, whistling and warbling near them |
| Time | Stations keep playing while you're tuned away (each on its own clock) |
| Input | The live input is a station on the dial |
| Panel | Dial on Start; Size = fine tune; Speed = scan (centre still); Pitch = V/oct transpose; Density = signal; Overlap = fading; Window = band AM → FM → shortwave; Blend = static level |
| Buttons | Freeze = stuck signal (Size = loop length while frozen); Reset = random station; Record = make a station (press, press; RAM only); File = seek; Source = live input on/off the dial |

## Decided while the owner was away (to review)
| # | Decision | Alternatives |
|---|---|---|
| 1 | **Alt layer:** Start = dial drift, Size = crackle, Density = speaker (line → small transistor speaker), Overlap = fading speed, Window = interference whistles, Blend = room. Each one's 0 is its "off", because the firmware resets every alt value to 0 on a load | other mappings; alt buttons are unused |
| 2 | **Pitch is varispeed** (playback rate, pitch and speed together), not a pitch shift. Clean, and each station's clock simply runs faster or slower. The live input isn't changed | a granular pitch shift (time stays real, sounds worse) |
| 3 | **Fixed slots:** live input first (far left), then the files in name order, then four recording slots (far right), evenly spaced. Nothing moves when Source or Record changes what's on the dial; empty slots are static | re-spacing the dial when stations come and go |
| 4 | **Stations in RAM:** each file's first 600 s (180 s until 2026-11-29, when the owner's stations turned out to be hour-long films), or less so that all files together fit in 115.2 M samples (20 min of 48 kHz stereo, about 460 MB): mono and lower-rate files get longer. Up to 16 files. They load one at a time after the patch starts, each joining the dial when it's ready | disk streaming (DiskIn, only the nearest two playing, virtual clocks): more code, a cue delay at each jump |
| 5 | **Each station starts at a random place** and loops, so they aren't all at their beginnings | all from the start |
| 6 | **A slow AGC on every station** (0.4 s attack, 3 s release, at most ×4), as a receiver has, so files of any level sit together | none (loud files dominate) |
| 7 | **Tuning response:** a station's level falls as a Gaussian of the distance from it (σ = 0.28 of the spacing): −9 dB a third of the way off, −27 dB halfway. A strong, well-tuned station quiets the static (by up to 92 %) | sharper/wider tuning |
| 8 | **Off-tune character per band:** AM muffles (low-pass down to 0.9 kHz) and whistles (a beat tone rising with the offset); FM distorts (level-following `tanh`) and goes mono when weak; shortwave frequency-shifts the voice (±300 Hz at half a spacing, the SSB effect) and whistles | — |
| 9 | **Scan:** still between and on the two clicks; past a click, dial widths per second = 0.01 + 0.23·a² (a = 0 at the click .. 1 at the end): one sweep in 100 s just past the click, about 4 s at the end. Until 2026-12-08 only the exact centre (±0.005) was still, and Speed arrives from the last instrument often on a click (0.625), so the dial crept off every station (owner: "drift of stations very high") | seek-and-stop scanning (stops for a few seconds at each station) |
| 10 | **The knob takes over again** once Start moves more than 0.03 from where it was when a jump or scan last moved the dial: a 0.4 s glide back to the knob's place | the knob staying relative for ever |
| 11 | **Reset** picks any station but the one tuned; **File** the next occupied slot up the dial, round to the first. Both land exactly on the station (fine tune included): the station dips (20 ms in, 0.22 s out) under a soft swell of low-passed pink noise. Until 2026-12-08 it was a 0.15 s white-noise burst, which the owner heard as a hi-hat | no sound at all |
| 12 | **Freeze** keeps the last 2.2 s; the loop is the `len` before the moment of freeze, 4 ms fades at its ends (a skip, not a seamless loop); the fine tune is held while frozen | a seamless crossfaded loop |
| 13 | **Record** takes the output before the room (so a recorded station isn't reverberated twice), up to 60 s; under 0.25 s is dropped; four slots, the oldest replaced; RAM only | saving to the stick (needs the stick mounted at run time) |
| 14 | Edges (File, Record) in the first second after load are ignored, as in the Pd patches | — |

## How it works
- **sclang** finds the files (`~radioFindFiles`), loads them, and runs the logic: scan (a 25 Hz routine), jumps,
  the takeover, Source, Record.
- **Station synths** (`sc_radio_st1/st2` for files, `sc_radio_rst` for recordings, `sc_radio_live`) each write two
  channels to a private 42-channel bus, all the time. PlayBuf keeps a double-precision phase, so long files still
  varispeed cleanly; recordings (at most 2.88 M frames) use BufRd + Phasor.
- **The tuner** (`sc_radio`) reads all 21 slots, weights each by its distance from the dial, builds the three band
  chains and their static, the speaker, the freeze loop and the room, and writes the varispeed rate to a control
  bus the stations read.
- **The recorder** (`sc_radio_rec`) records the tuner's pre-room output and reports its length with SendReply.

## Firmware uf2_4
`firmware/src/QB_Nebulae_V2/Code/nebulae/stickfolders.py`, called from `fileloader.reload` after the plugin
install. A stick `radio/` folder is mirrored to `/home/alarm/radio/` at every instrument load: only new or changed
files (size or date) are copied, files gone from the stick are removed, a missing folder leaves the card alone, and a
file isn't copied if it would leave under 300 MB free (the card has about 1.3 GB free). `/home/alarm/radio`, not a
subfolder of `/home/alarm/audio`, so nothing that scans the audio folder sees it. Tests: `TestStickFolders` (6) in
`firmware/tests/test_firmware.py`: 71 logic tests and 15 build tests pass.

## Tests
- `python tools/sc_radio_tests.py`: 15 scenarios, 28 checks, NRT in SC 3.10.4 (tuning, bleed, empty slots, live
  input, varispeed, Blend 0, signal, the three bands, fine tune, offset, freeze, speaker, a 37-turn offset, a jump, everything
  moving).
- `python tools/sc_radio_live_test.py`: the sclang side live, driven by the firmware's OSC sender: file finding (mono,
  44.1 kHz), File, Reset, Source, Record, scan and takeover, and the `radio_*` fallback.
- `python tools/sc_osc_tests.py sc/11_sc_radio.scd`: all 15 controls reach the synth.
- Found on the way: `~cur.size` on an Event returns its entry count, not the Size value (the same trap as
  `~neb.synth`); use `~cur[\size]`. And a `tanh` drive can undo a fade: the off-tune distortion kept a station
  nearly at full level until it was made to follow the input level.

## The owner's stations (2026-11-29)
The owner filled `radio/` with five MP3 films (about an hour each, mono, 22.05/44.1 kHz). The module's libsndfile is
1.1.0 without its MP3 decoder (no mpg123 or lame installed; checked in `firmware/device/inventory_*.txt`), and
stickfolders/Radio take only WAV, AIFF and FLAC, so MP3 can't be used. The owner chose 10-minute excerpts:
`tools/radio_prep.py` (miniaudio on the PC) makes a mono 16-bit 22.05 kHz WAV of 600 s from 10 min in, with 50 ms
fades; 26.5 MB each. The MP3s were moved off the stick to `firmware/dist/radio_mp3/` (not committed), the WAVs are in
`firmware/dist/radio_wav/` and on the stick. All five load in the patch at 600 s (0.4 s on the PC).

## Hardware
**2026-11-30, the owner: "Radio worked"** (uf2_4 installed, the five film excerpts copied on the first load). Not yet reported: how the bands, scan, Freeze and Record feel; CPU on the module.

**2026-12-08, the owner:** File/Reset "trigger a hi-hat sound", and "drift of stations very high, so it's hard to
tune them in and keep them". Both fixed the same day (decisions 9 and 11): Speed is still between and on its clicks,
and a jump is a soft swish. Tests: `[jump]` in `sc_radio_tests.py` (28 checks; highs above 6 kHz +3 dB during a
jump against +26 dB with the old burst), and the live test now checks that Speed on the click leaves the dial still.
