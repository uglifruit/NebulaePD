# Nebulae Unbound

**More instruments, custom firmware and a companion screen for the Qu-Bit Nebulae V2.**
(This repository used to be called NebulaePD.)

The Nebulae V2 is a Eurorack module built around a Raspberry Pi that runs instruments written in Csound or Pure
Data. This project began as a few Pure Data patches. It now includes:
- over 45 new instruments in Pure Data, Csound and **SuperCollider**;
- custom firmware with a paged instrument selector, SuperCollider support and knob pickup;
- an **HDMI companion display**, which shows what every knob and button does as you play;
- an illustrated manual covering all of it.

**On stock firmware?** [Why switch](docs/WHY_SWITCH.md) shows, with pictures, what changes: faster V/oct, page-by-page
instrument choice, knobs that pick up after the ALT layer, and the optional screen.

![The Nebulae in a rack, with a small HDMI screen above it showing the companion display for tangle](docs/img/nebulae_display.jpg)

*The companion display on a small HDMI screen above the rack, playing tangle. The title, [BENJOLIN], is what tangle
is modelled on. Every knob shows its function on this instrument, its value, any CV, and its alt function underneath.*

| Holding Source: the alt layer | The same page as a screenshot |
|---|---|
| ![A hand holding Source on the Nebulae while the screen shows tangle's alt functions](docs/img/nebulae_display_alt.jpg) | ![The companion display showing tangle: each knob's name, value, CV and alt function, and the five buttons](docs/img/display_tangle.png) |
| **The knob page while playing gloop** | **The quick-reference card (hold Source for 2 s)** |
| ![Companion display: gloop's knob page](docs/img/display_gloop.png) | ![Companion display: tangle's quick-reference card](docs/img/display_quickref_tangle.png) |

## Instruments
Every instrument has a guide with a panel map, the controls, the buttons, the alt layer (hold Source) and a quick
start. "After …" means the instrument was inspired by that module or instrument. It is not a copy.

### Pure Data
| Instrument | What it is |
|---|---|
| drone | A demo drone that uses every main control |
| echo | A stereo tape echo with freeze |
| [gloop](patches/03_gloop_README.md) | A 4-head looper (after the Cutlasses Gloop) |
| [glitch](patches/04_glitch_README.md) | A clocked beat-repeater and breakbeat slicer (after the author's Workshop Computer Glitch) |
| [spectral](patches/05_spectral_README.md) | Spectral Clouds+: a frozen, gathered, playable spectrum (after Spectral Clouds / WorkshopSpectral) |
| [topo](patches/06_topo_README.md) | A drum-pattern map and drum synth (after Mutable Instruments Grids) |
| [topo kits](patches/11_topokits_README.md) | Topo playing your own sample kits |
| [shimmer](patches/07_shimmer_README.md) | A shimmer reverb |
| [resonator](patches/08_resonator_README.md) | Four voices: exciter → resonator → delay (after the Morphor ECHON) |
| [chop](patches/09_chop_README.md) | A slice sequencer for recorded or stick audio |
| [vocoder](patches/10_vocoder_README.md) | A 20-band vocoder with its own chord carrier |
| [shift](patches/12_shift_README.md) | A frequency shifter in a feedback delay |
| [partials](patches/13_partials_README.md) | An additive drone organ |
| [bounce](patches/14_bounce_README.md) | Bouncing-ball echoes of the input |

### Csound
| Instrument | What it is |
|---|---|
| [stretch](docs/manual/15_stretch.md) | Extreme time-stretch and freeze |
| [morph](docs/manual/16_morph.md) | Spectral morphing and cross-synthesis |
| [scan](docs/manual/17_scan.md) | Scanned synthesis |
| [pulsar](docs/manual/17b_pulsar.md) | Pulsar synthesis |
| [tanpura](docs/manual/17c_tanpura.md) | A self-playing tanpura drone |
| [chorale](docs/manual/17d_chorale.md) | A choir drone |
| [radiate](docs/manual/17e_radiate.md) | A stereo filter of four resonant peaks (after the Make Noise QPAS) |
| [gurdy](docs/manual/17f_gurdy.md) | A hurdy-gurdy |
| [plates](docs/manual/17g_plates.md) | An eight-voice drone you touch into life (after the SOMA Lyra-8) |
| [veil](docs/manual/17h_veil.md) | A drone voice with six algorithms (after the Forge TME Vhikk X) |
| [register](docs/manual/17i_register.md) | Shift-register noise (after the Hikari Monos) |
| [hex](docs/manual/17ia_hex.md) | A tonic spilled into a time/filter experiment (after the Make Noise Strega) |
| [cauldron](docs/manual/17ib_cauldron.md) | Your sound poured into a time/filter experiment (after the Make Noise Bruxa) |
| [quartet](docs/manual/17ic_quartet.md) | Four wavetable voices, eleven programs, a runaway delay (after the Neutral Labs Elmyra 2) |
| [somnus](docs/manual/17id_somnus.md) | Oscillators and a looper through filter, resonator, echo and ambience (after the Befaco Oneiroi) |
| [avalanche](docs/manual/17ie_avalanche.md) | Four oscillators that charge, fire and kick each other into rhythms (after the Jolin Lab Tabor) |
| [lattice](docs/manual/17if_lattice.md) | A network of delays, from reverb to multi-tap echo (after the Make Noise Soundhack Plexiphon) |
| [horizon](docs/manual/17ig_horizon.md) | A feedback loop you play into: drive, boost, scream (after the Bastl Dark Matter) |
| [prism](docs/manual/17ih_prism.md) | Six resonant filters on a scale, rotating (after the 4ms Spectral Multiband Resonator) |
| [tangle](docs/manual/17ii_tangle.md) | Two oscillators tangled through a shift register, with chaos, patterns and a gate out (after the Benjolin) |
| [Pearls](docs/manual/17j_pearls.md) | Mutable Instruments Beads, in XponentOneAudio's port (needs the custom firmware) |

### SuperCollider (needs the custom firmware)
| Instrument | What it is |
|---|---|
| [sc_drift](docs/manual/18a_sc_drift.md) | A drone / pad |
| [sc_strike](docs/manual/18b_sc_strike.md) | A plucked string |
| [sc_cloud](docs/manual/18c_sc_cloud.md) | Granular clouds from the input |
| [sc_pattern](docs/manual/18d_sc_pattern.md) | A generative sequencer on Euclidean patterns |
| [sc_follow](docs/manual/19_sc_follow.md) | Listens to a melody and plays a harmony along |
| [sc_mosaic](docs/manual/19_sc_mosaic.md) | Rebuilds the input from pieces of a stick file |
| [sc_space](docs/manual/19_sc_space.md) | Diffuse delays into a long reverb |
| [sc_swarm](docs/manual/19_sc_swarm.md) | A drone of 32 drifting oscillators |
| [sc_snap](docs/manual/19b_sc_snap.md) | Pulls any sound onto a scale or chord (our own SpecSnap UGen) |
| [sc_radio](docs/manual/19c_sc_radio.md) | A radio whose stations are your own recordings |
| [sc_series](docs/manual/19d_sc_series.md) | The infinity series: a canon that never ends |
| [sc_west](docs/manual/19e_sc_west.md) | A west-coast voice: folds, FM and a low-pass gate |

The manual also has guides for Qu-Bit's five factory instruments and for community instruments that aren't in this
repository: Durm, Plasma Membrane, ReconetC!, Rhythmic Chords, Avalon, Bowed Drone, Mars Affects and Realms. Get
those from their authors.

## Getting started
**Download:** the [Releases](https://github.com/uglifruit/nebulae-unbound/releases) page has everything in one zip:
- the firmware (**Raspberry Pi 4 units only**);
- the SuperCollider runtime, the instruments and the display;
- the manual, a backup instrument and Qu-Bit's stock firmware to go back.

Read its `READ_ME_FIRST.txt` before installing.

Copy instrument files to the root of the Nebulae's USB stick, then choose them in the instrument selector.
[`docs/DEPLOY.md`](docs/DEPLOY.md) has the steps for stock and custom firmware.
- **Pure Data and Csound** instruments run on Qu-Bit's stock firmware v2.1.2.
- **SuperCollider, Pearls** and the display's live values need the custom firmware.

## Custom firmware
An unofficial update to the Nebulae's firmware. The current build is **uf2_8**, and it has been working on the
author's module since 9 December 2026. It adds:
- **A paged instrument selector.** Speed picks one of four banks (Csound user, factory, Pure Data, SuperCollider),
  Pitch picks a page of five, and a lit button loads straight away. There is no limit on the number of instruments
  in a bank.
- **SuperCollider** as a third engine, installed once from the stick (SC 3.10.4 + sc3-plugins).
- **Knob pickup.** After you use the alt layer, a knob keeps its value until you turn it back to that value, so
  nothing jumps. The button LEDs show which way to turn.
- **Faster Pitch CV** (less glide on big V/oct jumps).
- **Safer loading.** An instrument that fails to load falls back to the granular looper, and a boot guard stops boot
  loops.
- **A private Csound plugin folder**, which Pearls uses.
- **A stick `radio/` folder** for sc_radio's stations.
- **Live values for the companion display.**

[Why switch from stock](docs/WHY_SWITCH.md) explains each of these with diagrams and the measured numbers.

**Read before installing:**
- The firmware is built from the module's own Pi 4 firmware tree (`firmware/base`), not from GitHub's v2.1.2.
  Qu-Bit's Pi 4 units carry changes that GitHub's tree lacks.
- It has been run on one unit only: a Pi 4 Nebulae V2.
- **Pi 4 units only.** Look at the Pi on the back of the module: a Pi 4 has a USB-C power socket and two micro-HDMI
  sockets. A Pi 3 has micro-USB power and one full-size HDMI socket, and must not install it.
- Download it from [Releases](https://github.com/uglifruit/nebulae-unbound/releases), or build it with
  `tools/fwbuild.py` (`tools/release.py` assembles a release).
- Stock firmware is always one update away.

[`docs/FIRMWARE.md`](docs/FIRMWARE.md) covers the backup, the install, the revert and the full history.

## Companion display
An HDMI screen (a TV works) beside the case shows what the panel is doing on whatever instrument is loaded. It never
changes an instrument, and the module works exactly as before without it.
- What each knob and button does on this instrument: a short name, and the alt function underneath.
- Live knob positions, with each CV shown as an arc on the knob.
- The pickup ball, when a knob is waiting to pick up its held value.
- The alt layer while Source is held, and the button lights.
- The whole bank, with one-line descriptions, while you choose an instrument.
- A quick-reference card: hold Source still for 2 s.
- Titles that say what each instrument is modelled on (you can edit them in `display/nicknames.txt`).

It needs firmware uf2_8 for live values. With older firmware it shows the labels and the help only.

Guides:
- the owner's guide: [`docs/manual/00_u_display.md`](docs/manual/00_u_display.md);
- the program: [`display/README.md`](display/README.md);
- the design: [`docs/DISPLAY.md`](docs/DISPLAY.md).

## Experimental
- **Storyteller.** A proof of concept: the Nebulae pairs with a PC as a Bluetooth keyboard and types what is
  happening to it, as raw data and then as poetry. The sound is the factory granular looper.
  See [`docs/STORYTELLER.md`](docs/STORYTELLER.md) and [`docs/BLUETOOTH.md`](docs/BLUETOOTH.md).
- **Pearls.** XponentOneAudio's port of Mutable Instruments Beads, running on the custom firmware. The plugin was
  rebuilt from their source and is byte-identical to their release.
  See [`docs/PEARLS.md`](docs/PEARLS.md) and [`pearls/`](pearls/).
- **SpecSnap.** A custom SuperCollider UGen in C++ that quantises pitch polyphonically in the spectrum. It drives
  sc_snap. See [`docs/SC_SNAP.md`](docs/SC_SNAP.md).

## Documentation
- [The complete manual (PDF)](docs/manual/Nebulae%20instruments.pdf), and its sources in [`docs/manual/`](docs/manual/)
- [`docs/DEPLOY.md`](docs/DEPLOY.md): getting instruments onto the module, and testing on a PC
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): hardware and software architecture
- [`docs/PROTOCOL.md`](docs/PROTOCOL.md): the control messages an instrument receives
- [`docs/FIRMWARE.md`](docs/FIRMWARE.md): the custom firmware
- [`docs/DISPLAY.md`](docs/DISPLAY.md): the companion display
- [`docs/INSTR.md`](docs/INSTR.md): Csound notes
- [`docs/INSTRUMENT_IDEAS.md`](docs/INSTRUMENT_IDEAS.md): ideas not yet built
- [`HANDOFF.md`](HANDOFF.md): the developer's handbook, covering the platform facts, test recipes and workflow
- one design document per instrument in [`docs/`](docs/), giving the decisions and how it was tested

## How it's made
- The Pure Data patches are generated by Python builders in `tools/`, so the `.pd` files are never edited by hand.
- Every instrument is tested offline before it goes near the module:
  - Pd in batch mode;
  - Csound in 6.18 and the module's older 6.09;
  - SuperCollider 3.10.4 in NRT and live.

  The checks look at the rendered audio: tuning, clicks, NaNs, levels and CPU.
- Then it is played on the hardware.

[`HANDOFF.md`](HANDOFF.md) explains the workflow.

## Repository layout
| Folder | Contents |
|---|---|
| `patches/` | Pure Data instruments and their guides |
| `instr/` | Csound instruments, utilities and demos ([`instr/README.md`](instr/README.md)) |
| `sc/` | SuperCollider instruments ([`sc/README.md`](sc/README.md)) and the SpecSnap UGen (`sc/ugens/`) |
| `firmware/` | Custom firmware: the unit's base tree, the modified source and tests |
| `display/` | The companion display program, fonts and per-instrument help files |
| `bt/` | The Bluetooth keyboard and the Storyteller |
| `pearls/` | Pearls' instrument and Csound plugin |
| `docs/` | The manual, instrument guides and technical documents |
| `tools/` | Instrument builders, simulators, tests, and the firmware and stick tools |
| `sim/` | Desktop Pure Data test harness |
| `lib/` | The shared Pure Data control receiver |
| `reference/`, `upstream/` | Qu-Bit's development reference and files from their repository |

`SDImage/`, `external/` and `firmware/dist/` hold local build material and are not in the repository.

## Status
- Every instrument here has been played on the author's module: a Pi 4 Nebulae V2 with firmware v2.1.2 and then
  uf2_8.
- Other units are untested.
- Known issue: **spectral clicks**.

This is an ongoing personal project. Read the backup and revert instructions before installing the custom firmware.

## Licence
[MIT](LICENSE). Third-party material keeps its own licence:
- Qu-Bit Electronix's code in `upstream/` and `firmware/base/`: MIT
  (see [`upstream/UPSTREAM_LICENSE`](upstream/UPSTREAM_LICENSE));
- Pearls: [`pearls/LICENSE.txt`](pearls/LICENSE.txt);
- PFFFT: [`sc/ugens/specsnap/vendor/pffft/LICENSE.txt`](sc/ugens/specsnap/vendor/pffft/LICENSE.txt);
- the DejaVu fonts: [`display/fonts/LICENSE.txt`](display/fonts/LICENSE.txt).

The release download also contains the SuperCollider runtime, which is GPL software:
- SuperCollider 3.10.4: GPL 3;
- sc3-plugins 3.10.0: GPL 2;
- avahi: LGPL 2.1.

Its corresponding source is attached to each release, and the bundle's `LICENSES/NOTICE.txt` lists every part.

This is an independent project, not affiliated with or endorsed by Qu-Bit Electronix. Module and instrument names
belong to their makers and are used only to say what inspired an instrument.
