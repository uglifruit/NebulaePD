# instr/: Csound instruments

Each `.instr` is one self-contained file. To use it, copy it to the root of the USB stick, where it appears in the
**Csound user bank** (Speed anticlockwise in the selector). They run on stock firmware v2.1.2 as well as on the
custom firmware. Getting them onto the module: [`docs/DEPLOY.md`](../docs/DEPLOY.md). Csound notes and the test
recipes: [`docs/INSTR.md`](../docs/INSTR.md).

## Instruments
| File | What it is | Guide | Design | Tests |
|---|---|---|---|---|
| `stretch.instr` | Extreme time-stretch and freeze of stick files or grabbed input | [15_stretch](../docs/manual/15_stretch.md) | [INSTRUMENT_IDEAS](../docs/INSTRUMENT_IDEAS.md) | `tools/stretch_sim.py` |
| `morph.instr` | Spectral morphing and cross-synthesis | [16_morph](../docs/manual/16_morph.md) | [MORPH](../docs/MORPH.md) | `tools/morph_sim.py` |
| `scan.instr` | Scanned synthesis (its own mass-spring ring) | [17_scan](../docs/manual/17_scan.md) | [SCAN](../docs/SCAN.md) | `tools/scan_sim.py` |
| `pulsar.instr` | Pulsar synthesis | [17b_pulsar](../docs/manual/17b_pulsar.md) | [PULSAR](../docs/PULSAR.md) | `tools/pulsar_sim.py` |
| `tanpura.instr` | A self-playing tanpura drone | [17c_tanpura](../docs/manual/17c_tanpura.md) | [TANPURA](../docs/TANPURA.md) | `tools/tanpura_sim.py` |
| `chorale.instr` | A choir drone | [17d_chorale](../docs/manual/17d_chorale.md) | [CHORALE](../docs/CHORALE.md) | `tools/chorale_sim.py` |
| `radiate.instr` | A stereo filter of four resonant peaks (after the Make Noise QPAS) | [17e_radiate](../docs/manual/17e_radiate.md) | [RADIATE](../docs/RADIATE.md) | `tools/radiate_sim.py` |
| `gurdy.instr` | A hurdy-gurdy | [17f_gurdy](../docs/manual/17f_gurdy.md) | [GURDY](../docs/GURDY.md) | `tools/gurdy_sim.py` |
| `plates.instr` | An eight-voice touch drone (after the SOMA Lyra-8) | [17g_plates](../docs/manual/17g_plates.md) | [PLATES](../docs/PLATES.md) | `tools/plates_sim.py` |
| `veil.instr` | A drone voice with six algorithms (after the Forge TME Vhikk X) | [17h_veil](../docs/manual/17h_veil.md) | [VEIL](../docs/VEIL.md) | `tools/veil_sim.py` |
| `register.instr` | Shift-register noise (after the Hikari Monos) | [17i_register](../docs/manual/17i_register.md) | [REGISTER](../docs/REGISTER.md) | `tools/register_sim.py` |
| `hex.instr` | Tones into a time/filter core (after the Make Noise Strega) | [17ia_hex](../docs/manual/17ia_hex.md) | [HEX_CAULDRON](../docs/HEX_CAULDRON.md) | `tools/hex_sim.py` |
| `cauldron.instr` | Your input into the same core (after the Make Noise Bruxa) | [17ib_cauldron](../docs/manual/17ib_cauldron.md) | [HEX_CAULDRON](../docs/HEX_CAULDRON.md) | `tools/cauldron_sim.py` |
| `quartet.instr` | Four wavetable voices, a runaway delay (after the Neutral Labs Elmyra 2) | [17ic_quartet](../docs/manual/17ic_quartet.md) | [QUARTET_SOMNUS](../docs/QUARTET_SOMNUS.md) | `tools/quartet_sim.py` |
| `somnus.instr` | Oscillators and a looper through filter, resonator, echo (after the Befaco Oneiroi) | [17id_somnus](../docs/manual/17id_somnus.md) | [QUARTET_SOMNUS](../docs/QUARTET_SOMNUS.md) | `tools/somnus_sim.py` |
| `avalanche.instr` | Four relaxation oscillators kicking each other (after the Jolin Lab Tabor) | [17ie_avalanche](../docs/manual/17ie_avalanche.md) | [AVALANCHE_LATTICE](../docs/AVALANCHE_LATTICE.md) | `tools/avalanche_sim.py` |
| `lattice.instr` | An 8-path delay network, reverb to multi-tap (after the Make Noise Soundhack Plexiphon) | [17if_lattice](../docs/manual/17if_lattice.md) | [AVALANCHE_LATTICE](../docs/AVALANCHE_LATTICE.md) | `tools/lattice_sim.py` |
| `horizon.instr` | A feedback loop you play into (after the Bastl Dark Matter) | [17ig_horizon](../docs/manual/17ig_horizon.md) | [HORIZON_PRISM](../docs/HORIZON_PRISM.md) | `tools/horizon_sim.py` |
| `prism.instr` | Six resonant bands on a scale, rotating (after the 4ms Spectral Multiband Resonator) | [17ih_prism](../docs/manual/17ih_prism.md) | [HORIZON_PRISM](../docs/HORIZON_PRISM.md) | `tools/prism_sim.py` |
| `tangle.instr` | A Benjolin-style chaos synth that drives the gate out | [17ii_tangle](../docs/manual/17ii_tangle.md) | [TANGLE](../docs/TANGLE.md) | `tools/tangle_sim.py` |

All of these have been played on the author's module.
- The `*_sim.py` tests render with Csound 6.18 under WSL.
- Each also has a check in Csound 6.09.1 (`python tools/<name>_sim.py m609` or similar). That version is older than
  the module's 6.11, so it is the safe side.

Pearls (Mutable Instruments Beads, XponentOneAudio's port) lives in [`pearls/`](../pearls/). It needs the custom
firmware for its plugin.

## Utilities
These are described in [`docs/manual/30_utilities.md`](../docs/manual/30_utilities.md).

| File | What it does |
|---|---|
| `fw_backup.instr` | Backs up the module's firmware to `neb_fwbackup/` on the stick, plus an inventory. Changes nothing on the module |
| `diag_log.instr` | Writes `neb_diag.txt` (service journal, kernel log, versions) to the stick: for finding out why an instrument boot-loops ([`docs/INSTR.md`](../docs/INSTR.md), "Capturing the crash log") |
| `sc_probe.instr` | The SuperCollider probe used before the custom firmware had SC ([`docs/FIRMWARE.md`](../docs/FIRMWARE.md), Stage 2) |
| `bt_test.instr` | The Bluetooth check: radio power, the stack, then a keyboard typing a hello ([`docs/BLUETOOTH.md`](../docs/BLUETOOTH.md)) |
| `bt_storyteller.instr` | The granular looper narrating to a PC over Bluetooth ([`docs/STORYTELLER.md`](../docs/STORYTELLER.md)). **Generated** by `tools/storyteller.py`: don't edit it by hand |

## Experimental
- `gendyn_orc.instr`: GENDYN without the `gendy`/`butterlp` opcodes.
  - The algorithm is ported into orchestra code.
  - The negative-Pitch runaway is fixed.
  - Blend sets 2-20 points, and Window reaches all 6 distributions.
  - The original GENDYN boot-loops the module. This version hasn't been confirmed on hardware.
- `demos/gendyn_fixed.instr`: the first GENDYN rewrite. **It also boot-loops on hardware: don't use it.**

## Template and demos
- `00_template.instr`: a minimal passthrough with a reference for the config and globals. Start a new instrument
  here.
- `demos/`: small factory and community instruments copied from Qu-Bit's repository, for study (MIT, Qu-Bit
  Electronix; V1 ports by Chris Erin, originals by Collin Russell and others; see each file's header). Each is one
  file for the stick root.

| Demo | What it does | Size |
|---|---|---|
| test_io | Audio passthrough, Source = mute (the official template) | 17 lines |
| synth_voice | vco2 saw/square + sub, moogladder; Pitch = freq, Density = cutoff, Overlap = res, Blend = wave, Window = sub | 45 |
| drip_water | `dripwater` physical model through a ladder filter, random drip scheduling | 35 |
| vinyl_dust | `dust2` noise through moogvcf2 | 29 |
| bowed_drone | Bowed string / physical model drone | 45 |
| fm_grit | Extreme-ratio FM + reverb | 60 |

The larger upstream instruments are not copied here:
- the Granular Looper (about 1000 lines);
- Realms, Mars Affects, Avalon and One Shot.

Clone Qu-Bit's [QB_Nebulae_V2](https://github.com/Qu-Bit-Electronix/QB_Nebulae_V2) into `external/` to read them.
