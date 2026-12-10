# Custom firmware — safety, backup, install, revert

Goal: a custom Nebulae firmware for the owner's **Pi 4** unit (stock v2.1.2) with:
- a paged instrument selector;
- faster Pitch CV;
- robustness fixes;
- later, a Pd back-channel (EOL/LEDs) and SuperCollider.

**Stock v2 must always be one step away.** Plan: `Stage 0` (this page, no firmware change) → `uf1` (selector,
Pitch, fixes, Pd externals copied from the stick, `_`-prefixed abstractions hidden from the selector) → `uf1b` (back-channel) → `uf2` (SuperCollider).

## To do
**Installed and working 2026-12-09: uf2_8** (the owner: "it's good"). Only `displaysender.py` and the VERSION line differ from uf2_7.
An alt knob waiting for pickup now sends the value it holds (the knob plus the pickup gap, the same reckoning as the
LED guide) instead of the channel's stale reading. The display then shows the ring at that value with the ball at the
knob, as for a main knob, instead of "-" (the owner: "as soon as I touch the knob it clearly knows the value ... the
LEDs show the direction"). 96 logic tests (1 new), 15 build.
sha256 `fd590ed6bf5a40dabc606d64bc9a272c0028eb8f3637e92d299714e94fb00d68`. Install as before; revert: uf2_7's zip.

**Installed and working 2026-12-09: uf2_7, the owner's first display fixes** ("works well"; the alt pickup led to uf2_8). Only `displaysender.py` and the VERSION
line differ from uf2_6.
- `/fw/wait`: which knobs are held waiting for pickup (main and alt). The display then shows the pickup ball, not a
  CV arc, for a knob held after leaving ALT, and "-" for an alt knob not yet picked up after a load (the firmware
  holds it at the reset default, and its reported value is stale until Source is held: it showed as ~100 %, the
  owner's "5 o'clock").
- `/fw/leds` remembers a press between two packets, so a short tap on File / Reset (a ~10 ms trigger) shows.
- Install as uf2_6 (zip to the stick root, CV/gate cables out). Revert: uf2_6's zip.
- 95 logic tests (2 new), 15 build. sha256 `c5dc62a01fe1e25ed121fe6f9a502f321fb4069b0d649a88ec2f7c05ab2d6679`.

**Installed and confirmed 2026-12-09: uf2_6** ("Looks great": live rings, alt view, selector page, start at boot;
navigation "excellent"). The owner's notes led to uf2_7 above.

**Built 2026-12-08: uf2_6, the companion display** (`docs/DISPLAY.md`). Not on the stick; the owner
decides when (the screen adaptor is on order).
- **What changes:** with a `display/` folder on the stick, the HDMI display starts by itself at the first instrument
  load after power-on (that load takes a few seconds longer, once). Its knob rings, alt layer, pickup dot, lit
  buttons, "loading" / "failed" and the selector page then follow the panel live. Without the folder nothing
  changes. `display = 0` in `neb_options.txt` turns it all off.
- **Files changed** (compared file by file with uf2_5): the new `displaysender.py` (status messages, the launcher);
  one call each in `ui.py` (end of `update()`), `nebulae.py` (load events), `fileloader.py` (the launcher, stick
  mounted); the `display` option in `nebopts.py`; the VERSION line. Each file imports `displaysender` inside
  try/except and calls it guarded, so even a broken module there can't stop the firmware.
- **Cost on the control loop:** at most every 0.1 s it reads the cached control values (no ADC reads) and sends one
  UDP packet only if something changed (everything once a second). The display runs as its own idle-priority
  process (`display/start.sh`).
- **Install:** as every uf build: `firmware/dist/v2_1_2_uf2_6/neb_update.zip` to the stick root, **unplug every
  CV/gate cable**, power on, wait for the update LEDs and the reboot.
- **Test:** the TV on before the module; the display should come up at the first load with live rings; hold Source
  (the ALT view), hold Speed (the selector page), turn a held knob (the dot). `neb_log.txt` gets "uf2: display:
  started". Revert: uf2_5's `neb_update.zip`.
- **Tests:** 93 logic (17 new: `TestDisplaySender`, `TestDisplayLaunch`, an end-to-end run of the real
  controlhandler + ui + sender into the real display program, the import guard) and 15 build tests.
- Not compiled with Python 2 (none on the PC); plain Python 2 constructs, ASCII.
- `neb_update.zip` sha256 `daf34171a13e42aa08045ba91cd5632b90f72079416f53c8adb71f95958bb46c` (with the knob and CV
  readings rounded to whole percent, so a still panel sends nothing).

**Waiting: install uf2_5 (no 25-instrument limit per bank), built 2026-12-06.** The owner asked to remove the
limit; the page lights are their pick from three options.
- **What changes:** the selector reaches every file in a bank. Pages 1-5 look as before (white, orange, yellow,
  blue, green). Page 6 (26-30) is purple, the sixth octave colour. Pages 7-12 repeat the six colours with both
  Pitch lights blinking slowly (1 Hz); page 13 on blinks fast (4 Hz).
- **Files changed:** `instrpager.py` (no cap, plus `pageLight()` and `blinkOn()`) and `ui.py` (the selector's Pitch
  lights), plus the VERSION line. Nothing else; the archive was compared file by file with uf2_4.
- **Install:**
  1. Copy `firmware/dist/v2_1_2_uf2_5/neb_update.zip` to the stick root.
  2. **Unplug every CV/gate cable**, power on, and wait for the update LEDs and a reboot (it recalibrates the CV).
  3. Test: hold Speed 1.5 s on the Csound bank and turn Pitch clockwise to the last page. With 26+ instruments,
     page 6 is purple. A test stick with 31+ files in one bank shows page 7 as white, blinking slowly.
  4. Revert, if needed: uf2_4's `neb_update.zip` (`firmware/dist/v2_1_2_uf2_4/`).
- **Tests:** 89 pass (logic and build). The new tests are `test_no_cap`, `test_page_light`, `test_blink`, and
  `TestSelector.test_past_25`: 40 Pd patches, real controlhandler + ui; page 6 purple, page 7 white blinking, the
  Freeze button on page 8 loads `40_p`.
- Not compiled with Python 2 (none on the PC); plain Python 2, ASCII, `int`/`%`/`min`/`max` only.
- `neb_update.zip` sha256 `9c503704edbda95d425bd9daac717c87ca0d54c66ec12e54eae8a5ce5ce49ccc`.

The module ran uf2_4 before this.

**Done 2026-11-30: uf2_4 (the stick's `radio/` folder) installed and working** (`neb_log.txt`: "Firmware updated to: v2_1_2_uf2_4", the five stations copied once, Radio played them). For sc_radio (`docs/SC_RADIO.md`).
It adds `stickfolders.py` and one call in `fileloader.py` (plus the VERSION line): at every instrument load the
stick's `radio/` folder is mirrored to `/home/alarm/radio/`, copying only new or changed files (size or date),
removing ones gone from the stick, never filling the card below 300 MB free. No `radio/` folder = the card's copy is
left alone. Nothing else changes.
1. Copy `firmware/dist/v2_1_2_uf2_4/neb_update.zip` to the stick root (also in `firmware/dist/stage_radio/`).
2. **Unplug every CV/gate cable**, power on, and wait for the update LEDs and a reboot.
3. Test: make a `radio` folder on the stick with a few WAVs, load `11_sc_radio` (SC bank). The first load copies them
   (lines `uf2: radio/: copied …` in `neb_log.txt`); the next loads copy nothing. Turn Start: the stations.
4. Revert, if needed: uf2_3's `neb_update.zip` (`firmware/dist/v2_1_2_uf2_3/`).

71 logic tests and 15 build tests pass. Not compiled with Python 2 (none on the PC); plain Python 2, no non-ASCII
bytes, the same constructs as `csplugins.py`.
`neb_update.zip` sha256 `cf6354b6ae8f45e371ef88a64d6ebc3b9105b67f5825ab8525fe785227ecd5d3`.

**Done 2026-11-19: uf2_3 (the pickup guide on the button LEDs) installed and confirmed working on hardware by the
owner** ("That work great"). uf2_3 changes `control.py`, `controlhandler.py`, `ui.py`, `nebopts.py` and adds `pickupguide.py`.
1. Copy `firmware/dist/v2_1_2_uf2_3/neb_update.zip` to the stick root.
2. **Unplug every CV/gate cable**, power on, and wait for the update LEDs and a reboot.
3. Test: set Start, hold Source, turn Start. One LED blinks fast: Record = the held value is much lower, File =
   lower, Reset = higher, Freeze = much higher (15 % of the turn). Near it, Record/Freeze hand over to
   File/Reset; at the pickup all four flash once and the normal LEDs come back. The same after letting go of
   Source (the main knob). The guide goes away 1 s after you stop turning.
4. To turn it off: `pickup_leds=0` in `neb_options.txt`.

Not compiled with Python 2 (none on the PC; the `000_fw_backup` precheck is parked). Plain Python 2, no non-ASCII
bytes. If the module doesn't start, revert with uf2_2's `neb_update.zip` (`firmware/dist/v2_1_2_uf2_2/`).

**Done 2026-11-16: uf2_2 (knob pickup) installed and confirmed working on hardware by the owner.** It changes only
`control.py` and `nebopts.py` (plus the VERSION line).
1. Copy `firmware/dist/v2_1_2_uf2_2/neb_update.zip` to the stick root.
2. **Unplug every CV/gate cable**, power on, and wait for the update LEDs and a reboot (it recalibrates the CV).
3. Test on Veil (or any instrument): set Start, hold Source and turn Start somewhere else, let go. Start should
   do nothing until you turn it back to where it was, then carry on from there. The same going into the alt layer.
4. If you'd rather have the stock behaviour back: `knob_pickup=0` in `neb_options.txt` on the stick.

Not compiled with Python 2: none is available on the PC, and the on-module precheck (`000_fw_backup`) is parked
because the Csound bank is full. The change is plain Python 2 (reviewed line by line, no non-ASCII bytes). If the
module doesn't start after the update, revert as for any update (the STOCK card, or uf2_1's `neb_update.zip`).

**Earlier: the uf2 install session (done, the module runs uf2_1).** Files are staged in `firmware/dist/stage_uf2/`. Use the
cloned card; the STOCK card stays in the drawer.
1. **Precheck (recommended).**
   - Copy `1_precheck/*` to the stick root. There must be no `neb_update.zip` in the root yet.
   - Load `000_fw_backup` (user bank).
   - Three beeps = uf2 passed the module's Python 2 check. Low tone = stop.
2. **Install.**
   - Copy everything in `2_install/` to the stick root: `neb_update.zip` (**uf2_1**), `sc_runtime.tgz`, the SC
     instruments `01_sctest` … `04_sc_cloud` (`sc/README.md`) and Technobear's `31-simple.scd`, `pearls.instr` and
     the `csound_plugins` folder (Pearls' plugin, `docs/PEARLS.md`).
   - **Unplug every CV/gate cable**, power on, and wait for the update LEDs and a reboot.
   - The first instrument load after that installs the SuperCollider runtime from `sc_runtime.tgz`. Leave the file
     on the stick: a later load skips it once the installed copy matches.
3. **Test** with the list in "uf2 hardware test" (Stage 2 below).
4. Bring back:
   - the stick's `neb_log.txt` (lines starting `uf2:`);
   - `neb_error.txt`, if there is one;
   - a `000_fw_backup` run's `neb_fwbackup/`.

**Earlier (done):**
- uf1 install session, 2026-11-10: the calibration restore worked.
- The uf1 pitch re-capture with an in-range 0 V ↔ 1 V step is still to do: `99_pitchlog`, with Pitch clicked to
  centre.

**Decided (owner, 2026-11-09):** every Pd patch load resets the alt layer to its defaults. Because of that,
`pd_alts_at_load` can only send the defaults, which our patches already start with, so it is harmless. It stays off
as it gains nothing.

## Public releases (GitHub)
`python tools/release.py` assembles a release in `firmware/dist/release/<version>/`.
- **The bundle** `nebulae-unbound_<v>_Pi4-only.zip` contains:
  - `READ_ME_FIRST.txt`;
  - `copy_to_stick/`: the firmware, `sc_runtime.tgz`, the instruments, `display/` and Pearls;
  - `before_installing/999_fw_backup.instr`;
  - `stock_pi4_revert/`, `manual/` and `LICENSES/` (with `NOTICE.txt`).
- **The SC runtime's corresponding source**, attached unchanged from upstream, plus `SC_RUNTIME_SOURCE.txt`.
- **The release text**: `firmware/dist/release/<v>_release_notes.md`.

Every binary input is pinned by sha256. The licence review (2026-12-10) found:
- the Qu-Bit tree is MIT. It also carries `ctcsound.py` (LGPL, its own source) and a prebuilt `abl_link~`
  (Ableton Link, GPL 2+; exact revision unknown, passed on as Qu-Bit ships it, with the source links in NOTICE);
- SC 3.10.4 (GPL 3) and sc3-plugins 3.10.0 (GPL 2) are Technobear's own makepkg builds. The upstream source is
  attached, and his PKGBUILDs were requested;
- avahi is LGPL 2.1 (Debian source package attached);
- the Bluetooth storyteller is left out, because BTstack is licensed for personal, non-commercial use only.

**The stock revert in a release is `fwbuild.py --from base`, never `firmware/device_image/neb_update.zip`.** That
zip carries this unit's calibration, settings and boot instrument.

**Pi 4 only:** the firmware is built from Qu-Bit's Pi 4 tree, so every release is labelled for Pi 4 units (USB-C and
two micro-HDMI sockets on the Pi) in its name, its READ_ME_FIRST and the release text.

## How updates work (from upstream source)
- At boot, `/home/alarm/checkfirmware.sh` runs `Code/scripts/startup.sh`. The script is on the OS image and isn't user-updatable.
- `startup.sh` runs `Code/scripts/update.sh`, which looks for **`neb_update.zip` in the stick's root**. Despite its name, that file is a tar.gz of `QB_Nebulae_V2/Code/...`. `update.sh` then:
  1. moves the current tree to `/home/alarm/backup/old`;
  2. installs the new one;
  3. **forces a CV recalibration** (it assumes nothing is patched);
  4. logs "Firmware updated to: …" in `neb_log.txt`;
  5. **deletes the zip from the stick**;
  6. reboots.
- The update replaces the whole tree, so these go back to the new tree's copies:
  - calibration;
  - last instrument (`bootinstr.txt`);
  - alt settings (`nebsettings.txt`).

  Your `/home/alarm/{audio,pd,instr}` files are not touched.
- **The installer lives inside the firmware it replaces.** Custom builds therefore never change:
  - `Code/scripts/` or `Code/localfiles/`;
  - `Code/config.txt`, except the VERSION line that the build sets;
  - `bootleds.py` or `calibration_collector.py`;
  - `check_calibration.py`, except the one-line import fix.

  `tools/fwbuild.py` refuses to build if they differ. The install itself (`tar` + `mv` in `update.sh`) runs before
  any Python. A Python bug in the custom app, even in `control.py`/`controlhandler.py`, which the forced calibration
  imports, can't stop the next USB update, including a revert.
- Don't use Qu-Bit's public `FirmwareUpdates/v_2_1_2/neb_update.zip` to revert this unit.
  - It is Pi 3-era: its `startup.sh` writes Pi 3 clock settings into `/boot/config.txt` on every boot.
  - The Pi 4 image may differ from it.
  - Revert with **your unit's own backup** (below).

## What the SD image showed (2026-11-09)
Read offline from `SDImage/nebulae_stock_pi4.img` with WSL `debugfs` (read-only).
- **System:**
  - Arch Linux ARM, 32-bit (`linux-rpi 5.15.43`, `kernel7.img`), glibc 2.35, 280 packages, from mid-2022;
  - **Pd 0.52.2**, Csound 6.11.0, Python 2.7.18;
  - jack2 1.9.21 and liblo are installed. SuperCollider is not.
- **The unit's firmware tree is not GitHub's v2.1.2.** Qu-Bit's Pi 4 port (2022) changed five files, all marked
  `VERSION=v2_1_2`:
  - `shiftregister.py`: a 10 µs sleep between bit reads, presumably because the Pi 4 is too fast for the button
    shift register;
  - `digitaldata.py`: the incremental value is updated in one step, so another thread can't read it half-done;
  - `nebulae.py` / `controlhandler.py`: an `initial_startup` flag, passed around but its use commented out (no effect);
  - `localfiles/nebulae.service`: `User=root`.

  `firmware/base` is now this tree (`firmware/device_image/neb_update.zip`, packed from the image with the unit's
  modes and owners). uf1 was rebased onto it with a three-way merge, which kept all five changes. A uf1 built on
  GitHub's tree would have dropped them.
- **`/home/alarm/checkfirmware.sh`** (run by `nebulae.service` at every boot, outside the firmware tree) has its own
  revert:
  - if any file in `/home/alarm/mandatory_files.txt` is missing or empty under `Code/`, or the stick root holds a
    file named **`revert_to_factory_firmware`**, it deletes `QB_Nebulae_V2/` and unpacks
    `/home/alarm/neb_factory_fw.zip`;
  - that factory tree is **v1.0.0 (2018)**, older than the Pi 4 port, so it may not run properly on this unit. Use
    it only if nothing else works, then install v2.1.2 again from USB;
  - `fwbuild` refuses any build that lacks one of the mandatory files.
- **Qu-Bit's official "Nebulae v2 Pi 4 Disk Image"** (free download, qubitelectronix.com/alternate-firmware) is
  `SDImage/nebulae_6gb_11_15.img`, dated 2022-11-15, 6,211,764,224 bytes, SHA256
  `A64E1F20DBEC814CA9888B1C52C543F06AE122159D4B635C8DB30E0BD056046F`. Compared read-only with the owner's card:
  - same master: identical partition table, same ext4 filesystem (same creation time), same 280 packages, same
    `checkfirmware.sh`, mandatory list, service file and factory v1.0.0 package. The "errors seen" ext4 flag is in
    Qu-Bit's image too;
  - **the firmware code is identical**, so `firmware/base` is Qu-Bit's official Pi 4 build. Only the runtime files
    differ;
  - Qu-Bit's image carries another unit's calibration, which is why their page says to recalibrate V/oct after
    flashing. It also holds Qu-Bit's bench leftovers (a test patch, a test instrument and a few large test
    recordings) instead of the owner's files;
  - so the owner's own image is the one to restore. Qu-Bit's is an independent fallback (recalibrate after it).
- `/home/alarm/backup/new/neb_update.zip` is the update Qu-Bit installed on 2022-06-02. It differs from GitHub only in
  `digitaldata.py` and `nebulae.service`; the other three Pi 4 changes were made in place afterwards.

## Stage 0 results (module run, 2026-11-10)
- `fw_backup.instr` worked: `system_i` runs shell commands on this Csound. `firmware/device/` holds its output.
  Its `neb_update.zip` has the same code as `firmware/device_image/neb_update.zip`; only `bootinstr.txt` differs.
- **Inventory:**
  - hardware and system: Raspberry Pi 4 Model B Rev 1.5 (BCM2711, 4 GB), 32-bit armv7l, governor `performance`;
  - **CPU clock: 1200 MHz** (`arm_freq=1200`);
  - software: Pd 0.52.2, Csound 6.11 (double), Python 2.7.18, jackd present, no SuperCollider;
  - space: root 951 MB free (82 % used), `/dev/shm` 128 MB, stick 960 MB.
- **No real clock.** The Pi has no RTC and no network, so every boot starts at about 2022-06-11 12:13 UTC.
  Nothing may rely on file times:
  - `ufmigrate` no longer uses them;
  - `fwbuild` stamps files 2022-05-01, because 2026 dates were "in the future" for tar on the unit.
- **uf1 precheck:**
  - `PY2_COMPILE_OK` for every uf1 file (build `802db7e1…`).
  - The self-test then stopped on a bug in the test line itself: Python 2 refuses an unbound method called with
    `None`. Fixed with `im_func`.
  - Since then, `ufmigrate.py` changed, so the next run checks again.
  - The result sounds now include the precheck, so three beeps mean it passed.
- **Pitch log** (`tools/pitchlog.py firmware/device/neb_pitchlog_220611_121645.txt`):
  - **Poll pass: 5.3 ms mean** (median 5.5, 4–8 ms), one `pitch` message per pass.
  - **The Pitch filter steps twice per pass.** `ui.set_pitch_amount()` calls `setValue("pitch", …)` every pass,
    and that reads the ADC and filters again. So stock is effectively 1 − 0.67² = 0.55 per pass.
  - The capture hit the 1.30 clip (1.00 ↔ 1.30), so rising edges look instant. Falling edges are clean:
    **90 % in ~4 passes (~21 ms), settled in ~7 (~37 ms)**. That is the glide 08_resonator shows.
  - With 0.95 (twice per pass) a jump should settle in about 1 pass (~5 ms).
  - For the uf1 comparison, use an in-range step: Pitch clicked to centre, CV 0 V ↔ 1 V.

## Stage 0 — back up, measure, prove the revert path
Do these in order. Nothing on the module changes until step 5, and step 5 reinstalls exactly what is already
there.

**1. Image the SD card (last-resort restore).**
1. Power the case off and take the microSD card out of the Pi 4 on the back of the module.
2. Windows can read only the small boot partition, not the ext4 system partition. **Never accept "Format" or
   "Scan and fix".**
3. Run Win32 Disk Imager as administrator and pick the card's boot-partition letter as Device. It reads the whole
   card anyway. Tick "Read Only Allocated Partitions" and click **Read**.
4. Put the card back.

To restore later, use **Write** with the same image (any card of 8 GB or more).

**Done 2026-11-09:** `SDImage/nebulae_stock_pi4.img` (gitignored; keep a second copy off this PC).
- 6,211,764,224 bytes, SHA256 `BE1766FA3675FD8FF6B7B37C9C0C778F148D6637925E7BCDD07739BD75AC0C56`.
- Card layout (29.7 GB card): MBR, p1 200 MB FAT16 `/boot`, p2 6.0 GB ext4 root (4.7 GB used, 1.3 GB free); the
  rest of the card is unpartitioned. The ext4 superblock carries the "errors seen" flag (state 3), which is common
  after power-off without shutdown; the image is a faithful copy either way.
- Facts read from `/boot`:
  - 32-bit kernel only (`kernel7.img`, no `kernel8.img`), so the userland is presumably armv7h. The inventory will
    confirm.
  - `config.txt` is byte-for-byte the Pi 3-era `Code/localfiles/config.txt` (`arm_freq=1200`, `gpu_freq=75`,
    `core_freq=400`). So this Pi 4 runs underclocked from its 1500 MHz default. Left as is (see "Deliberately not
    fixed").
  - `cmdline.txt`: `root=/dev/mmcblk0p2 rw rootwait …`.

**2. Measure the stock Pitch response (`patches/99_pitchlog.pd`).**
1. Copy `99_pitchlog.pd` to the stick's root and boot.
2. Select it in the Pd bank (hold Speed 1.5 s, …).
3. Patch a stepped V/oct into the **Pitch CV jack**: a square LFO or a sequencer, about 1 Hz, 0 V ↔ 3 V or more. Leave the Pitch encoder alone.
4. Press **Reset**. You'll hear a high beep and the raw pitch as a sine tone.
5. Wait for the 20 s capture to end (two higher beeps).

The log sits in RAM (`/dev/shm`), so **don't power off** before step 3. Another Reset starts a new capture and replaces the old one.

**3. Back up and inventory (`instr/fw_backup.instr`).**
1. Copy `fw_backup.instr` to the stick's root, re-insert the stick, and select it in the **user** bank. Audio passes through.
2. Wait for the result. It repeats every 4 s:
   - **three short high beeps** = done and verified;
   - **one long low tone** = something failed: send me the `inventory_*.txt`;
   - **nothing after 2 minutes** = `system_i` is missing on this Csound build.
3. Power off and copy the stick's **`neb_fwbackup/`** folder to `firmware/device/` in this repo, and to a second place. It contains:
   - `neb_update.zip` — **your revert package** (your unit's exact firmware tree). It is made only on the first run and later runs never overwrite it;
   - `inventory_*.txt` — OS, CPU and clocks, Pd/Csound/Python versions, packages, libraries, disk, `checkfirmware.sh`, `/boot/config.txt`;
   - `code_sha256_*.txt`, `checkfirmware.sh`, `boot_config.txt`, `nebulae.service`, `backup_old.tgz` (the previous tree, if any);
   - `neb_pitchlog_*.txt` — the capture from step 2;
   - with `neb_candidate.tgz` on the stick: the inventory's "uf1 precheck" section holds the module's own
     `python2 -m py_compile` of every uf1 file and a short self-test.
4. Analyse the capture with `python tools/pitchlog.py firmware/device/neb_pitchlog_*.txt`.

**4. Leave the stick's `neb_fwbackup/` folder in place.** `update.sh` only looks at `neb_update.zip` in the **root**, so it is ignored where it is.

**5. Revert drill (proves the USB path on this Pi 4 before anything is changed).**
1. Copy `neb_fwbackup/neb_update.zip` (or `firmware/device_image/neb_update.zip`, the same code from the SD image) to
   the stick **root**.
2. **Unplug every cable from the module's CV/gate jacks** (forced recalibration), then power on.
3. Expect:
   - green cycling LEDs (installing);
   - a reboot;
   - "Firmware updated to: v2_1_2" in `neb_log.txt`;
   - the zip gone from the root.
4. Play a few instruments.

## Reverting from a custom build (any time)
In order of preference:
1. **Swap cards:** put the STOCK card back in the Pi 4. Seconds, nothing to install.
2. **USB:** put `neb_fwbackup/neb_update.zip` or `firmware/device_image/neb_update.zip` in the stick root, unplug all
   CV/gate cables, and power on.
3. **SD image:** write `SDImage/nebulae_stock_pi4.img` to a card (Win32 Disk Imager **Write**, or Raspberry Pi
   Imager "Use custom" with OS customisation off). If that is lost, Qu-Bit's `nebulae_6gb_11_15.img` gives the same
   firmware, but V/oct must then be recalibrated (hold Pitch at power-on, nothing patched).
4. Emergency only: a file named `revert_to_factory_firmware` in the stick root makes `checkfirmware.sh` install the
   factory v1.0.0 tree (see above). Then do 2.

## Stage 1 — uf1 (`v2_1_2_uf1`)
Built from `firmware/src` by `tools/fwbuild.py`. `git diff --no-index firmware/base firmware/src` is the whole
change set. The base is the unit's own tree (from the SD image), so `fwbuild` writes an installable
`neb_update.zip`. **Hold it until the on-module Python 2 precheck passes** (Stage 0 step 3 with `neb_candidate.tgz`).

### What changes for the player
- **Instrument selector** (hold Speed 1.5 s, as stock):

  | Control | Action |
  |---|---|
  | Speed turn | Bank, as stock: CCW = your Csound instruments, middle = factory, CW = Pd patches (each sorted alphabetically) |
  | **Pitch turn** | Page of five: 1–5, 6–10, 11–15, … One detent per page (`sel_page_steps`), stops at the first and last page |
  | **Pitch LEDs** | Page colour: white, orange, yellow, blue, green (the octave colours); uf2_5: purple for page 6, then the six again blinking slowly (7–12), then blinking fast (13+) |
  | **The five buttons** | Left to right = the five patches on the page. A press **loads that patch at once** |
  | Pitch or Speed click | Leave without loading |

  - Button LEDs: lit = a patch is there, bright = the one running now, off = empty slot (a press does nothing).
  - The selector opens on the running instrument's page.
  - Decided by the owner (2026-11-10), replacing the first uf1 design (File = page, Pitch = cursor, Reset = load).
  - Up to 25 files per bank are reachable (uf1–uf2_4); uf2_5 has no limit.
  - File lists are re-read each time the selector opens, so new files on the stick show up without a reboot.
- **Alt layer reset on every Pd patch load** (including a reload and the patch at boot). Every `*_alt` goes back to
  `defaultnebsettings.txt`: 0, except input gain `speed_alt` = 23 (0 dB). Alt knobs then need to move before they
  take over again, as after Source + Pitch click.
  - Stock did this only for Csound instrument changes.
  - Pd patches got whatever the last Csound instrument had saved, because Pd mode never saves alt values.
- **Pitch CV:** the firmware's one-pole goes from 0.33 to **0.95** per filter step. The filter steps twice per
  5.3 ms poll pass, so a jump should settle in about 1 pass (~5 ms) instead of ~7 (~37 ms, measured on stock).
  Steady CV is still held by the hysteresis and stability gate (±1 LSB noise gives 0 output changes in both).
- **`neb_options.txt`** in the stick root (optional, copied at each instrument load, kept when the stick has none):
  ```
  pitch_coeff = 0.95     # 0.05-1.0 per filter step (2 per poll pass); 0.33 = stock glide
  sel_page_steps = 4     # 1-16 Pitch encoder steps per selector page (4 = one detent, usually)
  pd_alts_at_load = 0    # 1 = also send the (default) alt values once when a Pd patch connects
  ```
- **Pd externals:** `.pd_linux`, `.l_arm` and `.l_arm64` files in the stick root are copied next to the patches, so
  `[clds~]`-style objects load (as in Technobear's firmware).
- **Hidden helper patches:** `.pd` files starting with `_` are copied but not listed (use them as abstractions).
- **After a firmware update:** the first start restores calibration, last instrument, alt settings and
  `neb_options.txt` from the replaced tree (`/home/alarm/backup/old`).
  - The calibration is restored only if the old file is valid.
  - It runs on the first start of a new tree only, whatever the time says (the clock is not real). Holding Pitch
    at power-on on that one boot is overridden by the restore. Recalibrate on any later boot.
  - The first uf1 install still runs stock's forced calibration: unplug all CV/gate cables for it.

### Fixes (no behaviour change otherwise)
- Hold Pitch at power-on now also resets the settings, as the code intended: `check_calibration.py` was missing
  `import neb_globals` and crashed after calibrating.
- The selector showed and reselected files 6+ wrongly after boot (`idx % 5` with offset `idx / 5`).
- Name matching was by substring of the path, so `drone` matched `01_drone`. It is now exact.
- `FileHandler(dir, ".pd")` iterated the string's characters, so it globbed `*.`, `*p` and `*d`. Any file ending in
  "d" was listed. It now uses real extension lists.
- `ui.py` referred to `puredatainstr_fhandle`, which doesn't exist (a crash in an edit function).
- `getNewInstr` crashed on an out-of-range index, and "reload current" crashed when the file was gone.
- **Pd connection:** stock tried to connect once, 2 s after launching Pd. A slow-loading patch then got no controls
  for the whole session. uf1 retries every 250 ms, also after a lost connection.
- Each pass's messages now go out in one `sendall`, giving the same bytes as the stock stream. Real Pd received
  750/750 messages in order.
- The main loop no longer recurses on every instrument change. Stock's stack grew per switch until a crash after a
  few hundred switches.
- Switching away from Pd waits up to 2 s for Pd to exit before the next engine opens the audio device.

### Developer workflow
```bash
python firmware/tests/test_firmware.py   # 28 logic tests: stock modules via firmware/tests/py2shim.py, hardware stubbed
python firmware/tests/test_fwbuild.py    # 15: base repack == unit tree, Pi 4 changes kept, guards, --import-device
python tools/fwbuild.py --check          # guards only
python tools/fwbuild.py                  # -> firmware/dist/v2_1_2_uf1/ (+ neb_candidate.* for the on-module check)
python tools/fwbuild.py --from base      # the base, repacked (a revert zip for the base)
python tools/fwbuild.py --import-device firmware/device_image/neb_update.zip --source-name sd-image-2026-11-09
```
- `--import-device` makes a unit tree the base. Each file that both uf1 and the unit changed gets a three-way merge
  (`git merge-file`, previous base as ancestor):
  - clean merges are taken;
  - a conflict is written with markers to `firmware/dist/merge/<path>` and nothing else is written;
  - edit that file until no markers are left, then run the import again, which takes it.

  Runtime files and the `.pyc` files Python 2 wrote on the unit are left out.
- Edit `firmware/src` only. `firmware/base` is the reference tree.
- `firmware/` is stored without line-ending conversion (`.gitattributes`).
- The tests run with bytecode writing off, so `firmware/src` gets no new `__pycache__`.
- Desktop tests can't prove Python 2.7 compatibility. Use the on-module precheck in `fw_backup.instr`: a
  micromamba-based local Python 2.7 install was blocked by the session's permission rules.

### Hardware test (owner, after the installable build)
1. Unplug all CV/gate cables. Put `neb_update.zip` in the stick root and boot. Expect the update animation and
   reboots, and "Firmware updated to: v2_1_2_uf1" in `neb_log.txt`.
2. The last instrument and calibration should be back (the restore). V/oct should track as before. Play a Pd patch
   and a Csound instrument.
3. Selector (your Pd bank has 11 files = 3 pages):
   - Speed CCW/middle/CW gives user Csound / factory / Pd;
   - Pitch turn steps through the pages, one detent each, and the Pitch LED colour shows the page. If it feels too
     fast or slow, put `sel_page_steps = 8` (or 2) in `neb_options.txt`;
   - lit buttons = patches on that page, bright = the running one; pressing a lit button loads it at once, a dark
     one does nothing;
   - Pitch or Speed click leaves without loading;
   - power off and on while on a file of page 2 or 3: the selector should open on that page.
4. `99_pitchlog` again: Pitch clicked to centre, a 0 V ↔ 1 V square into Pitch CV, press Reset, wait for the end
   beeps. Then 08_resonator by ear on big V/oct jumps.
5. Revert drill: the Stage 0 backup zip goes back to v2_1_2. Then reinstall uf1. (The STOCK card is the faster
   way back, but this proves the USB path from uf1.)

## Stage 2 — SuperCollider (`uf2`), planned
**Decided (owner, 2026-11-10):**
- **Binaries:** take SuperCollider and sc3-plugins from Technobear's 2.2.2 firmware zip (patchstorage, 2020). Build
  our own headless SC 3.13 only if that build can't run on this unit.
- **Selector:** SC is a 4th Speed position, past Pd:
  - CCW = user Csound, middle = factory, CW = Pd, CW again = SC;
  - the Speed lights tell Pd and SC apart (e.g. right light green = Pd, blue = SC);
  - Pitch = group of five and the buttons load, as for the other banks.
- **Protocol:** Technobear-compatible. OSC `/neb/<name> <value>` to UDP 3000, so his `sc/*.scd` patches
  (`external/NebulaePatches/sc/`) run unchanged.

**Phases:**
1. **Probe, with no firmware change.**
   - The owner downloads Technobear's zip to `external/technobear_fw/`, **not** onto the Nebulae stick, where it
     would install his firmware.
   - I unpack it offline, take SC + sc3-plugins, and check their libraries against the card image
     (`SDImage/`, read with debugfs), adding what is missing.
   - A probe `.instr` (`system_i`, like `fw_backup`) unpacks the bundle from the stick into `/tmp`, starts jackd +
     sclang with a test tone, and logs to the stick.
2. **uf2 firmware.**
   - The SC bank and an OSC sender, both Technobear-compatible.
   - jackd/sclang/scsynth started and stopped cleanly on every switch.
   - On an SC failure, fall back to a safe instrument, never a boot loop.
   - The runtime goes outside the firmware tree (installed once from the stick into `/home/alarm/sc_runtime`), so
     firmware updates stay small and the revert path is unchanged.
3. **Patches.** A template and our own instruments, tested offline with SuperCollider for Windows (NRT renders).

### Phase 1 findings (offline, 2026-11-10)
- **Source.** Technobear's zip (`external/technobear_fw/`, sha256 `b7e37e11…`) contains `Code/packages/`:
  - `supercollider-3.10.4-2-armv7h.pkg.tar.xz` (built 2020-03-22);
  - `sc3-plugins-3.10.0-3-armv7h.pkg.tar.xz`;
  - its `update.sh` installs them with `pacman -U`, which we don't do.
- **Headless.** `sclang` doesn't link Qt.
- **Versions.** It needs at most GLIBC 2.9 and GLIBCXX 3.4.22; the card has glibc 2.35 and gcc-libs 12.
- **Libraries the card lacks:**
  - `libreadline.so.7`: the card has readline 8.1. `sclang` uses 12 readline functions, all present in 8. The bundle
    links `.so.7` to the card's `/usr/lib/libreadline.so.8`.
  - `libavahi-client.so.3` and `libavahi-common.so.3`: needed by `libscsynth`, which binds all symbols at load
    (`FLAGS_1 NOW`), so it can't start without them. They come from Debian 11 armhf
    (`libavahi-{client,common}3 0.8-5+deb11u2`, `external/avahi_deb/`):
    - the `.deb` sha256s were checked against the archive's `Packages.xz`, and `Packages.xz` against `InRelease`,
      over HTTPS;
    - the PGP signature was **not** checked, because WSL has no Debian keyring;
    - they need only `libdbus-1.so.3`, which the card has;
    - with no avahi daemon on the module, scsynth should only log a warning.
  - `libstk-4.5.1.so`: the card has stk 4.6.2. The two Stk plugins (`StkInst`, `StkUGens`) are left out.
- **Offline link check.** Every undefined symbol of `sclang`, `scsynth`, `libscsynth`, the avahi libraries and 193
  plugins resolves against the bundle plus the card's own libraries, copied read-only from the SD image: 0
  unresolved. The card libraries' own dependencies (FLAC, ogg, vorbis, opus, libdb, libsystemd) are all on the card.
- **Technobear's settings, reused:**
  - `jackd -R -P75 -dalsa -dhw:0 -p512 -n3 -s -r48000`;
  - server options: memSize 16 × 8192, blockSize 64, 2 in / 2 out.

### Phase 1 probe (owner, on hardware)
Built by `python tools/scbundle.py` → `firmware/dist/sc_probe/`:
- `000_sc_probe.instr` (from `instr/sc_probe.instr`);
- `neb_scprobe/`: `sc_runtime.tgz` (6.3 MB), plus `run.sh`, `probe_nrt.scd` and `probe_rt.scd` (from `sc/probe/`).

Steps:
1. Copy both to the stick root.
2. Load `000_sc_probe` from the user bank (page 1, second button).
3. Audio passes through. After about a minute the module goes quiet for ~20 s, you hear a short SuperCollider
   arpeggio, and the module restarts into the probe.
4. Every 4 s after that: **three beeps** = SuperCollider works (offline render and live audio); **low tone** = it
   failed.
5. Bring back `neb_scprobe/` (`RESULT.txt`, `log.txt`, `rt.txt`, `jackd.txt`, `probe_nrt.wav`).

How it works:
- The instrument starts `run.sh` with `systemd-run`, outside `nebulae.service`, so the script survives stage 2,
  where it stops the app to free the audio device.
- Its EXIT trap always starts the app again.
- Nothing is installed: SuperCollider runs from `/tmp/sc`.
- It runs once. `neb_scprobe/started` blocks a rerun; delete it and `RESULT.txt` to run again.
- **PC test bench:** SC 3.10.4 + sc3-plugins 3.10.0 for Windows are installed. `tools/sctest.py check|run`.
  - `probe_nrt.scd` renders on the PC exactly as on the module: same frames, the sine within 1 LSB.
  - All our and Technobear's `.scd` files pass the syntax check.
- **Run 1 (2026-11-10, `firmware/device/scprobe1/`):** `unpack=1 libs=1 nrt=1 rt=no`.
  - `ldd` found every library.
  - sclang 3.10.4 compiled 445 class files, including sc3-plugins.
  - The NRT render is correct: left a clean 440 Hz sine at 0.30, right DFM1-filtered noise (so sc3-plugins load).
  - Realtime failed. jackd 1.9.21 tries to reserve the card through the D-Bus *session* bus, which the module
    doesn't have, and stops with "Audio device hw:0 cannot be acquired". scsynth then found no JACK server.
  - Fix: `JACK_NO_AUDIO_RESERVATION=1`.
  - Also changed: `run.sh` logs any process still holding `/dev/snd`, checks that jackd is still running (the card
    has no `jack_lsp`), and gives each sclang run a fresh copy of its config, because sclang rewrites the file on
    exit.
- **Run 2 (2026-11-10, `firmware/device/scprobe2/`): `OK`** (`unpack=1 libs=1 nrt=1 rt=1`). The owner heard the
  arpeggio. **SuperCollider runs live on this Pi 4.**
  - jackd opened hw:0 at 48 kHz, 32-bit, period 512 × 3, once `JACK_NO_AUDIO_RESERVATION=1` was set. Nothing else
    held `/dev/snd` after `systemctl stop nebulae`.
  - scsynth connected `system:capture_1/2` → `in_1/2` and `out_1/2` → `system:playback_1/2`.
  - "SuperCollider 3 server ready", **max output latency 32.0 ms**. That comes from Technobear's `-p512 -n3`; uf2
    should try `-p256 -n2` or lower (~10 ms) for playable instruments.
  - The app restarted cleanly and the probe reported OK.
  - The NRT sine is bit-identical to run 1; only the random noise channel differs.
  - sclang still lists the default `/usr/share/SuperCollider` paths, despite `excludeDefaultPaths`. They don't exist
    on the card, so this is harmless.
- Tested offline: `bash -n run.sh`; the instrument compiles and runs in Csound 6.09.1 with `system_i` stubbed (OK
  beeps); `system_i` itself already worked on the module with `fw_backup`. The `.scd` scripts can only be tested on
  the module, because SuperCollider isn't installed on the PC.

### Phase 2: uf2 (`v2_1_2_uf2`, 2026-11-10)
**What changes for the player:**
- **SuperCollider bank:** `.scd` files in the stick root are copied to `/home/alarm/sc` (like `.pd`). In the selector:
  - Speed one step clockwise past Pd shows SC, with the right Speed light **blue** (Pd stays green);
  - Pitch = group of five, and a lit button loads, as for every bank;
  - `_`-prefixed `.scd` files are hidden (helpers);
  - loading a patch: jackd and sclang start, and the module is quiet for ~5–10 s until the patch boots its server.
- **Controls:** every control goes to the patch as OSC `/neb/<name> <float>` on UDP 3000, Technobear-compatible.
  - Values are sent on change, and all again once a second; reset and reset_alt only on change.
  - Alt values are sent while Source is held, as for Pd.
  - The alt layer resets to defaults at each SC load, as for Pd.
- **Latency:** jackd runs at `-p256 -n2` (~10.7 ms), against the probe's 512 × 3 (32 ms). `neb_options.txt`:
  `sc_period` (64–1024) and `sc_nperiods` (2–4).
- **Runtime:** `sc_runtime.tgz` (`tools/scbundle.py`) in the stick root is installed once into
  `/home/alarm/sc_runtime`, outside the firmware tree, and updated whenever the stick's copy changes (sha256 stamp).
  A stock revert leaves it unused.
- **Failures, for every engine.** Every failure lands on **factory/a_granularlooper** (owner's choice) and adds a
  `uf2: …` line to the stick's `neb_log.txt`.
  - **Csound:** an orchestra that doesn't compile, or Csound stopping by itself. Stock ran on silently or exited,
    and the module stayed silent until a power cycle.
  - **Pd:** the Pd process exiting (a crash, or a patch that won't load).
  - **SuperCollider:**
    - no runtime;
    - jackd or sclang exiting;
    - no server boot within 30 s.

    The SC log tail goes to the stick as `neb_error.txt`.
  - **Boot guard (`bootguard.py`):** two app starts in a row without an instrument running 20 s, e.g. a Csound
    crash with systemd restarting the app (the GENDYN loop), mean the next start loads the safe instrument.
  - If the safe instrument itself fails, the app stops, as stock did. No endless reloading.

**How it works:**
- `scsender.ScSend` has the same interface as `pdsender.PdSend`. `controlhandler` picks it for the SC bank, and SC
  runs in the Pd control mode, so the UI, alt layer and selector behave exactly as for Pd.
- `scengine.ScEngine`:
  - writes the startup file: Technobear's server options, the runtime's plugin path, `openUDPPort(3000)` and a
    `ServerBoot` action that writes `/tmp/neb_sc/ready`;
  - writes the sclang config;
  - starts jackd (with `JACK_NO_AUDIO_RESERVATION=1`) and waits until it has stayed up 3 s;
  - starts `sclang -D -l conf patch`;
  - `poll()` reports starting / ready / failed;
  - `stop()` stops sclang, scsynth and jackd, waiting up to 2 s each.

**Tested offline:**
- 47 logic tests: OSC bytes, UDP delivery, change/resend rules, boot guard, the engine with fake processes
  (commands, env, files, ready from file or log, crash, timeout, jackd failure, runtime install, update and
  incomplete bundle), and failover through the real main loop.
- 15 build tests.
- On the PC with SC 3.10.4:
  - the firmware's startup file boots a server, writes the ready file and opens port 3000;
  - `ScSend` → `sc/01_sctest.scd`: the patch received every control.
- `tools/sctest.py check` passes for `sc/01_sctest.scd` and Technobear's patches.

### uf2 hardware test (owner)
1. After the install:
   - `neb_log.txt` says "Firmware updated to: v2_1_2_uf2";
   - Csound and Pd instruments work as before;
   - the selector shows four Speed positions, with blue for SC.
2. **SC bank:** load `01_sctest`. After ~5–10 s:
   - Reset (button or gate) plucks a saw note;
   - Pitch + V/oct play it in tune;
   - Size = brightness, Density = decay length, Freeze = drone on/off, Blend = level.
3. Load `31-simple` (Technobear's): a saw drone, with Pitch sweeping 440–880 Hz. **Turn the output down first: it
   plays at full level.**
4. Switch SC → Pd → Csound → SC a few times. Every switch should work and leave no silence.
5. **Fallback:** put a deliberately broken `zz_broken.scd` on the stick, containing just the word `oops`, and load
   it. After at most ~30 s the module should load the factory granular looper, and `neb_error.txt` + `neb_log.txt`
   say why.
6. SC instruments `02_sc_drift`, `03_sc_strike`, `04_sc_cloud`: see `sc/README.md` for their controls.
   Latency feel: play 01_sctest or 03_sc_strike from a sequencer. If it crackles, put `sc_period = 512` in `neb_options.txt`.
7. **Pearls (Beads).** The first instrument load after the install checks and installs the plugin; that load takes a
   few seconds longer, once. `neb_log.txt` should say "uf2: Csound plugin libpearls.so installed" (uf2_1 writes it
   there; uf2 printed it only to the journal). The full test list is `docs/PEARLS_GUIDE.md`.
   - Load `pearls` from the user (Csound) bank. It's a granular processor: patch audio in.
   - Freeze/Reset gates, File cycles the quality (the encoder LEDs show the colour), the EOL output gives grain
     gates.
   - Source + File loads a sample from the stick, Source + Reset saves the buffer.
   - Other Csound instruments behave as before.

## Status
- 2026-11-09: Stage 0 tools written and offline-tested. **Not yet run on hardware.**
  - `fw_backup.instr` was tested in Csound 6.09.1 with `system_i` stubbed (silent / ok beeps / fail tone). Its shell script ran in a fake module tree: backup and layout correct, no overwrite on a 2nd run, a corrupt backup gives the fail tone.
  - `99_pitchlog` was tested with a simulated firmware stream. At 4 ms polls, 90 % of a jump takes 6 polls at coefficient 0.33 and 1 poll at 0.95.
- 2026-11-09: uf1 written on the provisional GitHub base.
  - 26 logic tests and 10 build tests pass. The batched FUDI stream was checked against real Pd 0.57.
  - `fw_backup.instr` gained the on-module Python 2 precheck (its shell path is tested here; python2 itself runs only
    on the module).
  - **Not compiled with Python 2 yet. Not installed.**
- 2026-11-09: SD imaged (Stage 0 step 1) and read offline. The unit's tree, which includes Qu-Bit's Pi 4 changes, is
  now the base. uf1 was rebased with a three-way merge.
  - 27 logic tests and 15 build tests pass.
  - `pdsender.connect()` now closes a failed socket. On Windows, a timed-out attempt could otherwise connect later,
    which made the retry test fail.
  - Installable `neb_update.zip` sha256 `802db7e19d695a891b75b45b210bc0e6e38fcbde547c3451fcb9928da7c4682d`.
  - **Still not compiled with Python 2. Not installed.**
- 2026-11-10: Stage 0 run on the module (results above). Clock-free `ufmigrate`, past file dates in `fwbuild`,
  `fw_backup` beeps include the precheck (shell logic tested in WSL in 4 scenarios).
  - 28 logic tests and 15 build tests pass.
  - uf1 `neb_update.zip` sha256 `1b761767d1a4dfedfbf978c5c3b4d42d7b14d6820ff0d4d4043db2abe0c3b81d`.
  - **Not installed yet.**
- 2026-11-10: selector redesigned to the owner's spec (Pitch = page, a button loads its patch at once, Pitch or Speed
  click leaves). 30 logic tests and 15 build tests pass.
- 2026-11-10: **first uf1 install on hardware** (the build before the selector redesign). The module's reports
  (`firmware/device/inventory_220611_1216*`, `…122146`) show:
  - `VERSION=v2_1_2_uf1`;
  - `uf_migrated`: "restored calibration from the previous tree", plus bootinstr and nebsettings. The calibration
    values are identical to stock's, so the clock-free restore works;
  - `PRECHECK_OK` in every run.
  - The owner found that selector confusing, which led to the redesign. The redesigned build `1b761767…` is on the
    stick, waiting for the install boot.
- 2026-11-10: **uf2** (SuperCollider bank, failure fallback for all engines, boot guard).
  - 47 logic tests and 15 build tests pass; the PC SC tests pass (see Phase 2).
  - `neb_update.zip` sha256 `b0f6c04ba8c9ffc359c9bef3ca0b68a69d6203078f52d5deb727cf51b48c16ba`.
  - **Not installed yet.**
- 2026-11-10: **Pearls (Beads) added to uf2** (`docs/PEARLS.md`): the verified plugin, a private plugin folder via
  `OPCODE6DIR64` (Csound's own folder is never written), Pearls' firmware hooks.
  - 55 logic tests and 15 build tests; the plugin check was run with real Csound.
  - `neb_update.zip` sha256 `52d1b3a1280538c9475dc51abe4bbeefbeb762b27b5ddc022eb9642aed42e044`.
  - **Not installed yet.**
- 2026-11-10: uf2 was installed on hardware (`Firmware updated to: v2_1_2_uf2`).
  - The owner's "Pd → stock → Pd loaded a different patch": most likely the selector, where uf2 puts the SC bank one
    Speed step past Pd, so an extra turn lands on SC (blue light) and a press loads an SC patch. Owner to confirm.
- 2026-11-10: **uf2_1**:
  - `fileloader` also writes the SC-runtime and plugin install results to the stick's `neb_log.txt`;
  - three SC instruments (`sc/02_sc_drift`, `03_sc_strike`, `04_sc_cloud`), tested offline in SC 3.10.4 by
    `tools/sc_nrt_tests.py` (pitch within 3 cents, the controls, freeze, no clicks between events);
  - the Pearls guide is `docs/PEARLS_GUIDE.md`;
  - 55 logic tests and 15 build tests pass;
  - `neb_update.zip` sha256 `261db5258e0d88b54091800f0cfc407745e22c530577ebf4191e06035d5032d0`.
- 2026-11-11: hardware: SC patches load, 02_sc_drift drones, but the knobs and buttons did nothing.
  - Cause: 02-04 stored the synth as `~neb.synth`, which runs Event's built-in `synth` method, so `.set` failed
    ("Non Boolean in test") on every control. The firmware's OSC was fine (proved on the PC with `scsender.py`).
  - Fixed: `~nebSynth`. New `tools/sc_osc_tests.py` runs each patch live and reads every control back from the
    synth: 01-04 all OK. No firmware change: copy the three .scd files to the stick again.
- 2026-11-16: **uf2_2: knob pickup.** The owner, on Veil: moving a knob after leaving the alt layer jumps; it
  should be a soft pickup, both ways.
  - Cause (stock `control.py` `AdcData.getPot`): after a layer change a knob kept its old value until the knob
    moved 0.1 from where it was at the change, then jumped to the knob. The same in both directions and on every
    engine. Going in, it was rarely heard because most alt knobs act slowly or only on a button.
  - Now the value is held until the smoothed knob comes within 0.01 of it or passes through it (a sign change
    between two polls, so a fast turn can't skip over it). On the first read after the change the knob's filter
    restarts from the knob: an alt channel isn't read outside the alt layer, so its filter is stale.
  - Also: `AdcData` started at the minimum, so each knob's first read (each alt knob on the first Source hold
    after a load) sent 0 for one poll. It starts from the stored value now.
  - `neb_options.txt` `knob_pickup=0` = stock. A Pd patch load resets the alt layer to the defaults (uf1), so an
    alt knob there now acts once it passes its default.
  - Test `TestKnobPickup`: stock and `knob_pickup=0` jump 0.3 (in) and 0.5 (out); uf2_2's biggest step is 0.02 /
    0.005 / 0.01 on a slow turn and within a normal fast turn's steps on a fast one. 58 logic tests and 15 build
    tests pass.
  - `neb_update.zip` sha256 `8a7a34d183f6f53b17a3804a0bb15f8224bb06dd57747c0e8c95a6f6dd79e479`.
  - **Installed 2026-11-16; the owner: "works".** So it runs under the module's Python 2 as well.
- 2026-11-19: **uf2_3: the pickup guide on the button LEDs** (the owner's design: "It'd stop me having to guess
  where the old value was, or having to sweep all the way through").
  - While a held knob is turned (either layer), one LED blinks at about 8 Hz: Record = held value much lower than
    the knob, File = lower, Reset = higher, Freeze = much higher; "much" = more than 15 % of the turn (owner's
    pick). Source is left alone. At the pickup all four flash for 0.2 s (owner's pick), then the normal LEDs.
    The guide shows for the knob turned last, until 1 s after it stops.
  - `control.py`: `AdcData` notes when the pot last moved (more than 0.006, above the noise), when it picked up,
    and `pickupState()`; a layer change forgets earlier turns, so an alt knob's turn doesn't light the guide for
    its main value when Source is let go. `pickupguide.py` (pure: `choose`, `leds`) decides; `controlhandler`
    `pickupGuide()` reads the layer's six pots; `ui.py` shows it only in the default LED branches (the restore,
    edit and buffer animations keep priority), after the Pearls LEDs.
  - `neb_options.txt` `pickup_leds=0` = off (also off with `knob_pickup=0`).
  - Tests: `TestPickupGuide` (zones, 15 % edges, blink, flash, hold), `TestPickupState`, `TestPickupLeds` (real
    controlhandler + ui in Pd and alt mode, scripted knob states: Record blinks with the rest dark, the latest
    knob wins, the flash, normal LEDs after; off with the option). 64 logic tests and 15 build tests pass.
  - A knob left alone in the other layer is still on its value, so it picks up on the first read after the
    change and shows nothing (the owner asked, 2026-11-19); only a pickup you turned to flashes (stops a
    spurious flash when such a knob is turned within 0.2 s). Test `test_untouched_knob_shows_nothing`.
    65 logic tests and 15 build tests pass.
  - `neb_update.zip` sha256 `9543760a16a37cd3d4555e8f91647e64f6c39adeff89ef9943eb7fee3a2717e4`.
  - **Installed 2026-11-19; the owner: "That work great".**
- 2026-11-30: **uf2_4: the stick's `radio/` folder** (see the top of this page). Installed and working.
- 2026-12-06: **uf2_5: no 25-instrument limit per bank.** The Csound user bank was full (25/25: tangle took the
  slot of a parked instrument). The owner asked to remove the limit and picked the page lights from three options
  (purple, then blinking; a second lap on one light; or just 30 with purple).
  - The cap was `instrpager.MAX_FILES = 25`, nothing else: one instrument is compiled per orchestra
    (`conductor.generate_orc`), `filehandler` lists every file, and the stored index is absolute.
  - `instrpager.pageLight(page)` gives (colour, blink): colour = page % 6 in the octave order (`ui.py`
    `colororder`), blink = steady / slow / fast for laps 1 / 2 / 3+. `blinkOn()` gives 1 Hz and 4 Hz, half on.
  - `tools/stick_manifest.py` prints the same lights and notes that past 25 needs uf2_5.
  - 89 tests pass; `neb_update.zip` sha256 `9c503704edbda95d425bd9daac717c87ca0d54c66ec12e54eae8a5ce5ce49ccc`.
