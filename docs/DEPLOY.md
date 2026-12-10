# Getting instruments onto the Nebulae

Everything goes through the module's USB stick (FAT32). Instruments go in the **root of the stick**, not in a
folder:
- Csound instruments: `.instr`;
- Pure Data patches: `.pd`;
- SuperCollider patches: `.scd` (custom firmware only).

The module copies them into its banks: at boot on stock firmware, and at every instrument load on the custom
firmware. Copied files go to:
- `.pd` files to `/home/alarm/pd`;
- sound files to `/home/alarm/audio`.

The full player's guide, with the selector and every instrument, is the manual:
[`docs/manual/`](manual/) (PDF: `docs/manual/Nebulae instruments.pdf`).

## With stock firmware (v2.1.2)
Pure Data and Csound instruments run on Qu-Bit's own firmware.
1. Copy the `.pd` or `.instr` file to the stick root. To load new files while the module is powered, hold **File**
   and press **Source**.
2. Hold the **Speed** encoder for about 2-3 s to open the instrument selector (firmware v2.1.2 manual, p. 24).
3. Turn Speed to pick the bank:
   - left light = Csound user (`.instr`);
   - both lights = factory;
   - right light = Pure Data.
4. Instruments appear in name order across the five button LEDs. Press a button, then click Speed to load it.
   - Click Pitch to cancel.
   - Pitch scrolls when there are more than five.
5. The module boots into the last instrument used.

## With the custom firmware (uf2)
The custom firmware ([`docs/FIRMWARE.md`](FIRMWARE.md)) replaces the selector with a paged one and adds a
SuperCollider bank:
1. **Hold Speed for 1.5 s**: the selector opens.
2. **Turn Speed** to pick the bank:
   - anticlockwise = **Csound user** (left light);
   - middle = **factory** (both lights);
   - clockwise = **Pure Data** (right light green);
   - clockwise again = **SuperCollider** (right light **blue**).
3. **Turn Pitch** to pick a page of five. The Pitch light shows the page:
   - white = 1-5, orange = 6-10, yellow = 11-15, blue = 16-20, green = 21-25, purple = 26-30;
   - then the same colours **blinking slowly** (31-60), then **blinking fast** (61 on).

   There's no limit per bank.
4. **Lit buttons** have an instrument; the bright one is running. **Press one** and it loads at once.
5. A Pitch or Speed **click** leaves without loading.

The buttons, left to right, are Record, File, Source, Reset and Freeze: positions 1-5 of each page.
- Instruments sit in name order, ignoring case, with digits before letters. Adding a file moves the ones after it
  along.
- Files starting with `_` are hidden in the Pd and SC banks.

### The bank sheet
To list which button loads which instrument, write a sheet for the stick:
```
python tools/stick_manifest.py D:\ --write D:\nebulae_banks.txt
```
The module ignores `.txt` files. Run it again whenever the stick changes.

### Other files on the stick
| On the stick | For |
|---|---|
| `neb_update.zip` | A firmware update. It installs at power-on: **unplug every CV/gate cable first** (it recalibrates). See [FIRMWARE.md](FIRMWARE.md) |
| `sc_runtime.tgz` | SuperCollider, installed once at the first load. Build it with `python tools/scbundle.py` (`--specsnap` for sc_snap) |
| `csound_plugins/` | Pearls' plugin ([`pearls/README.md`](../pearls/README.md)) |
| `display/` (+ `14_display.scd`) | The companion display ([`docs/manual/00_u_display.md`](manual/00_u_display.md)) |
| `radio/` | sc_radio's stations: WAV, AIFF or FLAC; convert long recordings with `tools/radio_prep.py` |
| `bt_keyboard/` | The Bluetooth storyteller ([`docs/STORYTELLER.md`](STORYTELLER.md)) |
| `neb_fwbackup/` | The firmware backup written by `fw_backup.instr`. **Keep it**: the revert to stock uses it |
| `.wav` / `.flac` | Sounds for the loopers and the instruments that play stick files |

### After copying: check the stick
This stick has corrupted files before (same size, random bytes) while its file system looked clean.
1. Eject the stick and plug it back in, so Windows reads the flash, not its cache.
2. Run:
   ```
   python tools/stick_verify.py D:/
   ```
   It compares every instrument, runtime, station and display file with the repo by content.

## Desktop testing
1. Install Pd vanilla (Windows: `C:\Program Files\Pd`).
2. Open a patch from `patches/` and turn DSP on.
3. Drive the controls with `sim/sim_controls.pd` (same Pd session) or `python sim/send_fudi.py density 0.7 pitch 0.6`.
4. Headless load check: `pd -nogui -noaudio -stderr -open patches/01_drone.pd -send "; pd quit"`. No output means no
   load errors.

The offline test recipes for every engine (Pd batch runs, Csound 6.09/6.18, SuperCollider NRT) are in
[`HANDOFF.md`](../HANDOFF.md) §5 and [`docs/INSTR.md`](INSTR.md).

A Pd patch must contain `[netreceive 3000]`; every patch here embeds it. The control messages are in
[`docs/PROTOCOL.md`](PROTOCOL.md).
