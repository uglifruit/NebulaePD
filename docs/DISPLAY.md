# Companion display: feasibility assessment (HDMI screen for the selector, help, parameters, visualiser)

Written 2026-12-08. **The firmware is unchanged.** Only the help and mapping files exist (§5.4). This page answers the owner's brief:
an optional external HDMI screen with its own power and optional USB touch. It would show:
- the instrument selector;
- per-instrument help;
- live knob, alt-layer and CV values;
- instrument state;
- a visualiser.

It must not cost any audio performance or any panel control, and must not break anything when absent.

It builds on [`HDMI_KEYBOARD.md`](HDMI_KEYBOARD.md) (2026-11-12: HDMI basics, keyboard, tracker, live coding) and
corrects one point it missed (§2.2).

**Labels:**
- *(verified)*: read in our firmware source (`firmware/src/QB_Nebulae_V2/Code/…`, shortened to `Code/…` below),
  in the unit's inventory (`firmware/device/inventory_220611_132939.txt`), or in the boot line the module logged.
- *(to test)*: needs the module.
- Everything else is design.

## 0. Status (2026-12-09): built and working on the owner's module
- **Hardware:** the owner's portable TV over micro-HDMI; firmware **uf2_8** installed (uf2_6 and uf2_7 before it).
  Owner: "Looks great", "navigation of menu is excellent", "it's good".
- **What it shows:** the knob page (nickname, CS-5-4, live rings, CV arcs, pickup ball, alt values or "alt not
  used", lit buttons), the alt view on Source, the quick-reference card on a still 2 s Source hold, the selector page
  on Speed with one-liners. The owner's guide is `docs/manual/00_u_display.md` (in the manual).
- **Parts:** `display/` on the stick (program, fonts, help/map files from `tools/nebinfo.py`, `nicknames.txt`,
  `start.sh`); firmware `displaysender.py` (status OSC to 127.0.0.1:3100, starts the display at boot);
  `sc/14_display.scd` restarts it.
- **Rules kept:** patch-agnostic (no instrument changed, §5.5); lowest priority on its own core (measured 0.3–1.1 %
  of one core); nothing written to the SD card; the firmware imports the sender guarded, so it can't stop the module;
  `display = 0` turns it off.
- **Not done:** a touchscreen (pages could switch by touch), a control-history visualiser, the factory instruments'
  file names on File, the CV-output bridge (§9).
- The sections below are the feasibility study (2026-12-08) and the build log, kept as written.

## 1. Verdict
**Feasible, and most of it needs no change to any instrument.**
- **What the firmware already knows**, for all three engines:
  - every control's knob position, held (pickup) value, value after CV, and CV amount;
  - main and alt layers;
  - the selector's bank, page and file list;
  - the running instrument;
  - the audio file the Csound instruments' File index points at.
- **What it lacks:** a way to tell anyone. There is no outbound status channel.
- **The smallest firmware change that unlocks it:** one uf build adding two small, one-way pieces:
  - a launcher for a separate display program;
  - a status sender (one UDP packet 10 times a second).
- **Everything else stays outside the firmware:** the display program, its font and the help files travel on the
  stick and update without a firmware update.
- **Worth the effort, in this order:**
  1. selector helper;
  2. help pages;
  3. knob labels and values.

  These three are cheap and need nothing from the instruments.
- **The expensive part:** instrument state feedback and the audio visualiser. They need per-instrument work, so
  decide on them after living with the first three.
- **Touch is optional.** The pages can switch by themselves:
  - selector open → instrument list;
  - Source held → alt layer;
  - a knob moved → knobs;
  - idle → help.

  That suits playing, and with no USB cable the screen has no electrical path into the module except HDMI.

## 2. The constraints that shape everything
### 2.1 The Pi's display settings can't be changed
- *(verified)* `Code/scripts/startup.sh:20-23` rewrites `/boot/config.txt` from `Code/localfiles/config.txt` on
  **every boot**, so a line added to the card's `config.txt` is gone after the next start.
- Changing the firmware's own copy breaks the rule in [`FIRMWARE.md`](FIRMWARE.md): `Code/localfiles/` is never
  changed. A bad `config.txt` can stop the Pi booting, and then no USB update can revert it.
- So these are out:
  - `hdmi_force_hotplug`: drive HDMI with no screen present at power-on;
  - `hdmi_group`/`hdmi_mode`/`hdmi_cvt`: custom modes such as 1024×600;
  - overscan settings;
  - the KMS overlay (`dtoverlay=vc4-kms-v3d`): GPU acceleration, SDL's kmsdrm.
- **Consequences:**
  - The screen must work from its own EDID alone (see §8).
  - It must be **switched on before the module**.
  - Drawing is done by the CPU into the legacy framebuffer.
- *(verified)* `config.txt` holds `gpu_mem=16`, `gpu_freq=75`, `core_freq=400` and `arm_freq=1200`, with no KMS
  overlay. That means the legacy firmware framebuffer: `/dev/fb0`, 16-bit (`framebuffer_depth=16` in the
  `vcgencmd` dump).

### 2.2 HDMI is switched off during boot
- *(verified)* `Code/scripts/sys_opt.sh:42` runs `/opt/vc/bin/tvservice -o`, called from `startup.sh` before the
  app starts.
- `HDMI_KEYBOARD.md` §1 predicted boot text and then a login prompt. More likely, the boot text appears and then
  **the screen goes dark** (or says "No signal") partway through boot. *(to test, D0)*
- `sys_opt.sh` is in `Code/scripts/` (never changed). So the display program must run `tvservice -p` itself and then
  set the framebuffer mode again (the classic `fbset -depth 8; fbset -depth 16` trick, done with the
  `FBIOPUT_VSCREENINFO` ioctl, because the card has no `fbset`). *(to test, D1)*

### 2.3 Other facts
| Fact | Source |
|---|---|
| Root filesystem is read-write during play (`remount_fs = False`) | *(verified)* `Code/nebulae/neb_globals.py`, `/proc/mounts` in the inventory |
| The stick is mounted only while an instrument loads, then unmounted. A display program can't read it | *(verified)* `fileloader.reload` (`Code/nebulae/fileloader.py:45`) |
| The kernel console is on tty1 with a login prompt, drawing on the same framebuffer | *(verified)* boot line `console=tty1`, `getty@tty1` (HDMI_KEYBOARD §1) |
| 4 cores at 1.2 GHz, governor `performance`; 3.4 GB RAM free; ~930 MB free on the card | *(verified)* inventory |
| Pd runs `pd -rt` (real-time priority). Csound is started without `--sched`. The Python control loop polls without pause on one core (Pd mode sleeps 1 ms per pass) | *(verified)* `nebulae.py:292`, `nebulae.py:183`, `controlhandler.updateAll` |
| `systemd-run` works on this unit, even with dbus stopped by `sys_opt.sh` | *(verified)* `instr/sc_probe.instr:34` ran on hardware |

## 3. Answers to the 15 questions
| # | Question | Answer |
|---|---|---|
| 1 | How instruments are discovered, selected, launched | *(verified)* Banks: `factory` (`Code/instr/*.instr`) and `user` (`/home/alarm/instr/*.instr`), both Csound; `puredata` (`/home/alarm/pd/*.pd`); `supercollider` (`/home/alarm/sc/*.scd`). Lists come from `filehandler.FileHandler` (sorted, `_` files hidden for Pd/SC), rebuilt each time the selector opens (`ui.refreshFileHandlers`, `ui.py:192`). The paged selector is `instrpager.py` plus `ui.handleInstrSelButtons`/`displayInstrSel` (`ui.py:233`, `:255`). Launch: the flat loop at `nebulae.py:426` calls `start`/`run` (Csound via ctcsound), `start_puredata` (a `pd -rt` process) or `start_supercollider` (`scengine`: jackd + sclang). The last instrument is stored in `Code/config/bootinstr.txt` (`writeBootInstr`, `nebulae.py:258`) |
| 2 | `.instr` parsing and metadata | *(verified)* `instrparser.parse` (`instrparser.py:8`): the text between `nebconfigbegin` and `nebconfigend` becomes `key,val,val` entries; the rest is the orchestra. The keys are engine and behaviour settings only (`-B`, `-b`, `ksmps`, `sr`, button modes, `ignoregate`, `ignorealtgate`, `eol`, `ui,pearls`). **No name, description or labels**, and Pd/SC have no equivalent. So a separate help file (§5.4) fits better than extending `.instr` |
| 3 | Where knobs, buttons and CV are read | *(verified)* `control.py`: `AdcData.getPot`/`getCV` read the MCP3208 over SPI; buttons come from the shift register plus gate GPIOs (`shiftregister.py`, `switch.py`); the encoders run in their own threads (`encoder.py`). `controlhandler.updateAll` (`controlhandler.py:463`) runs every pass (~5.3 ms, measured) |
| 4 | Main and alt layers | *(verified)* `controlhandler.control_mode` is `normal`, `puredata`, `secondary controls` (Source held 175 ms) or `instr selector`. `channels` and `altchannels` are separate lists of `ControlChannel` (`controlhandler.py:89`, `:105`). Pickup on layer change: `AdcData` (uf2_2), with the LED guide from uf2_3 |
| 5 | Where current values are stored | *(verified)* In each `ControlChannel`, as cached reads: `getValue()` = effective value (knob + CV, after pickup and hysteresis), `getPotValue()` = smoothed knob position, `getCVValue()` = CV, `getStaticVal()` = the encoder part of Pitch/Speed, `pickupState()` = held vs. knob (`control.py:527-569`). **None of these reads the ADC**, so a display sender adds no ADC traffic. (`AdcData.getValue` *does* read the ADC: never call that.) Alt values persist in `nebsettings.txt` (`settings.py`) |
| 6 | How parameters reach Pd, Csound, SC | *(verified)* Csound: in-process channel pointers, written by `ControlChannel.update`. Pd: TCP to `localhost:3000`, FUDI `name value;`, every primary control on every pass, plus alts while Source is held (`pdsender.py`, [`PROTOCOL.md`](PROTOCOL.md)). SC: OSC `/neb/<name> <float>` over UDP to :3000, sent on change plus a full resend every second (`scsender.py`). Pd and SC share the firmware's "Pd mode"; Csound uses "normal" mode. The firmware sends nothing out, and Pd's port 3001 is unused |
| 7 | WAV discovery and loading | *(verified)* At each load, `fileloader.copyType("audio")` erases `/home/alarm/audio` and copies the stick root's `.wav/.aif/.aiff/.flac` there. `FileHandler` sorts them and keeps the first 75 MB. Csound instruments load them all, and the `file` channel is an **index** into that list (incremental). So the current file name can be shown generically for Csound instruments that use File for files. In Pd, `file` defaults to a latching 0/1, so file logic lives in the patch. `stickfolders.py` (uf2_4) mirrors `radio/` for sc_radio |
| 8 | Which states are generic and which live in patches | **Generic:** running instrument and bank; selector bank, page and list; layer; every knob/CV/button value with pickup state; Csound file name; loading/fallback events. **Patch-only:** what a button *means* (algorithm, filter mode), internal sequencer/chaos state, Pd/SC file selection, freeze inside the DSP, voice counts |
| 9 | Where a display-data interface fits | At the end of `ui.update()` (`ui.py:81`). It already holds `controlhandler`, the pager and the bank handles, runs every pass in all three engine loops, and is outside the audio path. A 10 Hz throttle, one prebuilt datagram, and a non-blocking `sendto` to localhost: about 0.1 % of a core (§5.2) |
| 10 | Is HDMI enabled | *(verified)* Only at boot, and only if a screen is present at power-on (`bcm2708_fb.fbwidth=0` was logged with none attached). It is then switched off by `sys_opt.sh` (§2.2). The display program must switch it back on *(to test)* |
| 11 | Framebuffer, DRM/KMS, SDL, HID, evdev | *(verified)* Legacy framebuffer `/dev/fb0` (16-bit). `vc4.ko` is present but unused, and KMS is not loaded, so SDL2 2.24 (installed) has no usable video backend. libdrm and mesa are installed but unusable without KMS. HID drivers, `uinput` and evdev are present (HDMI_KEYBOARD §1). Whether `hid-multitouch` (most capacitive USB screens) is there: *(to test, D1)* |
| 12 | Launch at boot | The firmware starts it as a `systemd-run` transient unit (§5.3), so no permanent service file is added to the card. Alternatives rejected: a unit in `/etc/systemd` (an SD change outside the update/revert path); `startup.sh` (protected) |
| 13 | Extra packages | **None.** Python 2.7 + numpy 1.14 are on the card, plus `struct`, `fcntl`, `mmap`, `select` and `socket` from the standard library. If a C renderer is ever needed, it is a static armv7 binary built in WSL (`tools/btbuild.sh` pattern, as for `btkbd`). `pacman` installs are avoided: no network, and they would sit outside the revert path |
| 14 | Read-only filesystem, firmware updates, USB installs | *(verified)* Root is read-write in play. A firmware update replaces only `/home/alarm/QB_Nebulae_V2`. The display program would live in `/home/alarm/display/` (mirrored from the stick), so it survives updates, and a revert simply leaves it unused (the launcher is gone). The program writes nothing to the card; its log goes to `/dev/shm` |
| 15 | Working with existing instruments unchanged | Selector, help (generic or from a help file), knob labels (generic or from a help file), live values, alt layer, pickup and Csound file names all need **no instrument change**. Only internal state (§5.5) and the audio scope (§5.6) need instrument cooperation, and every instrument still works without them |

## 4. What needs what
| Feature | Firmware change | Instrument change | Files only |
|---|---|---|---|
| Running instrument and type, help page | none (D2 follows `bootinstr.txt`) | none | a help file per instrument (generated for ours) |
| Selector helper: bank, page, list, running vs. viewed | the status sender | none | — |
| Knob/CV values, alt layer auto-switch, pickup bars | the status sender | none | labels in the help file |
| Csound file name | the status sender (file list event) | none | — |
| "Loading…", fallback reason | the status sender | none | — |
| Instrument states (mode, freeze, voices, Pd/SC file name) | none (or a small Csound forwarder, §5.5) | yes: send `/display/...` messages | value names in the help file |
| CV/knob history visualiser | the status sender | none | — |
| Audio scope / attractor / grain view | none | yes: a small tap per instrument | — |
| Touch page switching and help scrolling | none | none | — |
| Touch instrument loading | yes: an inbound channel (deferred) | none | — |

## 5. Recommended architecture
```
 panel ──► firmware (Python 2, nebulae.py)                       instruments (Pd / SC / Csound)
             │  ui.update(): status sender, 10 Hz, one-way          │  optional: /display/<key> <value>
             ▼                                                       ▼
        UDP 127.0.0.1:3100  ◄──────────────────────────────────────────┘
             │
             ▼
        nebdisplay (separate process, lowest priority, core 3)
             ├── reads /home/alarm/display/info/<instrument>.txt (help + labels)
             ├── draws into /dev/fb0 (dirty rectangles only)
             └── reads the touchscreen (evdev), optional
```

### 5.1 `nebdisplay`, the display program
- **Python 2.7 + numpy**, both already on the card: no packages and no build. It can import the firmware's own
  `filehandler.py`/`instrpager.py`, so its lists can never sort differently from the selector's.
- **One loop:** `select()` over the UDP socket, the touch device (grabbed with `EVIOCGRAB`, so touches go nowhere
  else) and a timer. No threads.
- **Drawing:**
  - `mmap` of `/dev/fb0` as a numpy RGB565 array;
  - text from a bitmap font atlas made on the PC (from an open font) and shipped as a file;
  - only changed rectangles are redrawn.
- **Rates:**
  - static pages (help, selector) redraw only on change;
  - parameter bars at most 10 Hz, and only the bars that moved;
  - the visualiser at most 30 Hz, and only while its page is shown.
- **Screen setup:**
  - `tvservice -p` plus the mode re-set at start;
  - tty1 put into `KD_GRAPHICS`, so the console cursor and login prompt stop drawing;
  - text mode restored on exit.
- **No screen:** if the framebuffer is 0×0 or `tvservice` reports nothing attached, it sleeps and checks again every
  few seconds (whether hotplug can work at all is *(to test)*).
- **Budget:**
  - aim below 1 % of one core on help and parameter pages, measured in D1;
  - if numpy drawing is too slow (most likely only for the visualiser), the renderer moves to a small static C
    program built like `btkbd`, and the Python side stays as it is.

### 5.2 The status sender (firmware)
- **Hooked at the end of `ui.update()`**, throttled to 10 Hz.
- **Sends OSC to `127.0.0.1:3100`** with a non-blocking `sendto` to each port in a list (default `[3100]`). Nothing
  listening costs nothing. OSC encoding already exists in `scsender.py`; string arguments would be added.
- **The messages** (the display already understands them: `display/nd_status.py`, which also has a reference
  encoder, `message()`):

  | Message | Arguments | When |
  |---|---|---|
  | `/fw/instr` | `bank name` (strings) | at each load, and in the 1 s refresh |
  | `/fw/state` | `loading` / `running` / `failed` | on change |
  | `/fw/layer` | `main` / `alt` / `selector` | on change |
  | `/fw/main` | 24 floats: pitch speed start size density overlap window blend, each effective, knob, cv | when one changes (at most 10 Hz) |
  | `/fw/alt` | 16 floats: the same eight alt knobs, each effective, knob | when one changes |
  | `/fw/held` | the knob waiting for pickup, `""` = none | on change |
  | `/fw/leds` | 5 floats: record file source reset freeze LEDs of the layer shown | on change |

  Later: `/fw/select` (the selector's viewed bank, page and names), `/fw/files` (the Csound audio list).
- **Send changes, plus everything once a second.** Measured on the PC, reading a packet is most of the display's
  idle cost (0.18 ms of a 0.18 ms idle tick), so packets every 100 ms with nothing in them would waste it. The 1 s
  refresh lets a restarted display catch up.
- **It only reads cached values** (§3 row 5), so it adds no ADC reads, no file I/O and no blocking.
- **One-way:** the firmware never waits on, or reads from, the display.
- **The port list** lets a later consumer (the CV-output bridge, §9) subscribe without another firmware change.

### 5.3 Launch, isolation and failure
- **The firmware starts it once per boot**, at app start, only if `display = 1` is in `neb_options.txt` and
  `/home/alarm/display/nebdisplay.py` exists:
  ```
  timeout 2 systemd-run --unit=nebdisplay --collect -p Nice=19 -p CPUSchedulingPolicy=idle -p CPUAffinity=3 \
      -p MemoryMax=96M -p Restart=on-failure -p RestartSec=5 python2 /home/alarm/display/nebdisplay.py
  ```
- **The result is ignored.** The display can't delay or stop the app, and the boot guard doesn't count it.
- **`CPUSchedulingPolicy=idle`:** it runs only when a core would otherwise sit idle. Pd (real-time), Csound and the
  control loop always come first.
- **`Restart=on-failure`:** a crash restarts it after 5 s; the instrument doesn't notice.
- **To switch it off:** `display = 0` (the default) in `neb_options.txt`.
- **A firmware revert removes the launcher;** the files on the card just sit there.

### 5.4 Help files and labels (built 2026-12-08: `display/info/`)
- **Built:** 59 instruments, two files each, generated from the guides by `python tools/nebinfo.py`. The format,
  the lookup and the commands are in [`display/README.md`](../display/README.md).
  - `<key>.map.txt`: a label and a description for every knob and button, main and alt, plus `.default`, `.led`
    and `.values` (File's states, e.g. veil's six algorithms).
  - `<key>.help.txt`: the guide as plain text.
- **Format:** plain `name = value` text, so the owner can edit it, it's tolerant of mistakes, and the standard
  library reads it (no JSON). Reader: `display/infofiles.py`, Python 2/3.
- **Lookup:** the key is the name without the stick's ordering prefix or version (`015_veil` → `veil`), so
  renumbering doesn't break it. A different stick name goes in an `aliases` line (gloop is `E_echo`).
- **Where:**
  - a `display/` folder on the stick holds the program, the font and `info/`;
  - at each load it is mirrored to `/home/alarm/display/` by `stickfolders.py` (uf2_4), generalised from audio-only
    to any file;
  - nothing reads it yet, and the firmware ignores the folder.
- **No file:** generic panel names (Speed, Pitch, Start, Size, Density, Overlap, Blend, Window; the same with "alt"),
  live values, and "no help for this instrument".
- **Third-party instruments:** work unchanged with the generic page; anyone can write a `.map.txt` without
  touching the DSP.

### 5.4b The knob page (owner's design, 2026-12-08; mock-ups only)
![knob page, tangle](img/display_tangle.png)
![the same with Source held](img/display_tangle_alt.png)

- **Top:**
  - `[NICKNAME]`, from `display/nicknames.txt` (the owner's). The owner chose (2026-12-08) to name each instrument
    after what it is modelled on, to decode the names: tangle = BENJOLIN, lattice = PLEXIPHON, veil = VHIKK X.
    Where a guide names no model, the nickname says what it is (stretch = TIME STRETCH). Other people's instruments
    keep their own names;
  - a MAIN / ALT badge;
  - the instrument and engine, small;
  - the selector position on the right, `CS-5-4` = bank, page, button.
- **Middle:** the eight knobs where they sit on the panel. Each shows:
  - the panel name, small;
  - its current meaning, large;
  - the value in a ring (0–100; Pitch in semitones from the click, Speed ± round the centre);
  - the other layer's meaning and value, small.
  - A knob waiting for pickup shows the physical knob as a dot on the ring ("turn to pick up").
  - **The CV arc** (2026-12-08): a thin green arc outside the ring shows the CV's part of the value, from where the
    knob is set (a white dot) to the value the instrument gets; nothing with no CV. Pitch and Speed measure from
    the encoder's part (Pitch's arc is semitones), a knob waiting for pickup from its held value. Main layer only
    (alt knobs take no CV). It moves at the status rate (10 Hz): slow LFOs and envelopes look smooth, faster ones
    jump but show their depth. `firmware/dist/display_sim/11_cv_arcs.png`.
- **Holding Source swaps the layers:** alt large in orange, main small in blue. The values come from the firmware's
  status sender (§5.2).
- **Bottom:** the five buttons in panel order with their current meaning, and the panel map's small print under
  it (`.note`: "hold", "on/off", "empty"). A lit button is filled (its LED state).
- **Quick reference (owner's choice, 2026-12-09): hold Source still for 2 s.** Holding Source shows the ALT view as
  usual; with nothing turned for 2 s the screen shows one card: a line about the instrument, the five buttons and
  what each does (two lines at most), then "holds, combos and resets": the instrument's own holds (from its button
  descriptions, e.g. tangle's File held 1 s = back to Classic), its alt-layer buttons as "Source + Record" etc., and
  the module's (Source + Pitch click, Source + Speed click, hold Speed). It always fits one screen; let go of Source to
  return; turning a knob during the hold keeps the ALT view. Source + Speed click was considered and not used: it
  resets the input gain. The automatic help pages (45 s idle) are gone; the full guides stay in the manual and in
  `display/info/<name>.help.txt`. `firmware/dist/display_sim/15_quickref_tangle.png`.
- **Selector one-liners:** each of the five cards has a short description above it, from the manual index's "What it
  is" column (`tagline` in the map files, made by `tools/nebinfo.py` from `docs/manual/00_stick.md`).
- **Mock-ups:** `python tools/display_mock.py <name> --pos CS-5-4 [--alt]` draws one from the real map file with
  made-up values (the module will draw the same layout in its own renderer). `docs/img/display_gloop.png` is a
  long-label test; `display_lattice.png` shows button notes and an unused knob.
- **CPU (benchmarked 2026-12-08 on the PC, scaled to the Pi):** see §6. The look costs little because nothing is
  drawn at run time: every ring value, label and button is pre-rendered once per instrument load into opaque tiles
  (the background is one flat colour, so no blending), and a change is one tile copy into the framebuffer.

### 5.5 Instrument state feedback (optional, per instrument; not planned)
**Owner's decision (2026-12-08): the display stays patch-agnostic.** Nothing may require changing an instrument.
Internal states (which algorithm, which filter mode) exist only inside a patch: our Csound instruments count File
presses themselves (`gkfilestate` edges in veil, tangle, prism, quartet), and Pd patches do the same, so the firmware
never knows them, and counting presses in the display would drift. So no instrument gets these messages. The display
keeps understanding them (inert unless something sends one), for an instrument that might opt in one day.

- **Protocol:** OSC `/display/<key> <number or string>` to UDP `127.0.0.1:3100`, sent when a state changes (and
  ideally again every second, so a restarted display catches up).
- **A number can be named by the help file:** `/display/file 2` plus `file.values = …` shows "Choir". This keeps
  strings out of the DSP code.
- **Pd:** `[oscformat]` + `[netsend -u -b]` are vanilla and in 0.52. A hidden `_display.pd` abstraction
  (`[_display mode]` with a number in) would make it one object per state, added through `tools/gen.py`.
- **SuperCollider:** `NetAddr("127.0.0.1", 3100).sendMsg('/display/mode', 2)`.
- **Csound:** `OSCsend` if Csound's OSC plugin (`libosc.so`) is on the card *(to test, D1)*. Otherwise, a config-chunk
  line `display,mode,freeze` makes the firmware forward the channels `display_mode`/`display_freeze` (numbers) in
  its status packet. This is the same mechanism as the existing Pearls status channels (`controlhandler.py:190-197`).
- **No counting of button presses anywhere.** An instrument that sends nothing shows its generic page.

### 5.6 Visualiser
- **No generic audio tap.** Every engine opens the codec (`hw:0`) for itself. A shared tap (ALSA `dsnoop`/`dshare`
  or JACK for all) means changing every engine's audio device and its latency. Not worth the risk.
- **Free and generic:** control visuals from the status sender: scrolling CV and knob history for all eight inputs,
  gate activity, alt-layer use. These come at 10 Hz; a faster rate while the page is shown can come later.
- **Per instrument:** a small tap that sends reduced data (e.g. 64 peak pairs, or 128 XY points) about 30 times a
  second:
  - Pd: an abstraction around `[tabwrite~]` + `[netsend]`;
  - SC: `SendReply`;
  - Csound: OSC.

  The display ignores it when the page is hidden, so it costs only the sender's small packet.
  - Attractor plots, grain clouds, sequencer steps and loop positions are the same idea with instrument-specific
    data.

### 5.7 Touch (optional)
- Page tabs: PATCHES, PARAMS, HELP, VIS. Swipe to scroll help. Nothing that controls sound.
- **Automatic switching** (also the default with no touch):
  - selector open → PATCHES;
  - Source held → PARAMS (alt);
  - a knob moved → PARAMS;
  - after a pause → back to the page you chose.
- **Touch loading (later):** needs the display to send a request into the firmware, the first inbound channel.
  Deferred, so the firmware stays one-way.

## 6. Risks
| Risk | Size | Handling |
|---|---|---|
| CPU taken from audio | low | `SCHED_IDLE` + core 3 + pre-rendered tiles. PC benchmark (i7-7600U) of the knob page drawn that way: an idle 10 Hz tick (packet in, nothing moved) 0.06 ms, all eight knobs moving 0.24 ms, a full redraw (Source pressed) 0.75 ms. At ~15× slower on the Pi's Python 2: about 1 % of one core idle (mostly parsing the packet, less with one compact message), 3–4 % with every knob moving, 11 ms per layer swap. D1 measures the real figure |
| Memory bandwidth (the display scanning out the framebuffer) | negligible | done by the GPU's display hardware (~70 MB/s at 1024×600×60 Hz), not the CPU |
| Display program crashes or hangs | none for audio | separate process; systemd restarts it; the firmware never waits on it |
| Status sender bug in the firmware | low | read-only on cached values, wrapped in try/except, throttled; covered by `firmware/tests` plus a timing test |
| SD card wear or corruption | none | the display writes nothing to the card (log in `/dev/shm`) |
| Screen not detected (EDID, screen off at boot) | medium | standard-mode screen, switched on first (§8); D0 settles it |
| Framebuffer won't come back after `tvservice -p` | medium | D1 tests it. Fallback: a C helper using the firmware mailbox directly *(to research)* |
| `gpu_mem=16` limits the framebuffer size | low–medium | 1024×600×16-bit is 1.2 MB; D1 tries the screen's mode. A smaller framebuffer scaled up by the GPU is the fallback |
| The console drawing over the display | low | `KD_GRAPHICS` on tty1 (standard) |
| **USB backfeed:** an externally powered touchscreen pushing 5 V into the Pi through the touch cable | **real** | no USB at all (touch optional), or a screen with a separate power input plus a data-only USB lead / VBUS blocker |
| **Hum through the HDMI earth** | possible | listen in D0. A double-insulated screen supply; no aerial or other earthed cables on the screen |
| Pi current: HDMI's 5 V pin supplies only a few mA | negligible | — |
| Python 2 + numpy too slow for the visualiser | medium | C renderer (`btkbd` toolchain) for that page only |

## 7. Phased plan
- **D0: owner, no code, 10 minutes.** Use the **portable TV**:
  - its standard 720p/1080p EDID suits the Pi, it has its own power and it needs no USB;
  - **unplug the aerial** (earth loop);
  - set the picture size to "Just Scan" / "Screen Fit" / "1:1" (TVs cut off the edges otherwise, and overscan can't
    be set in `config.txt`).

  Steps:
  1. Switch the TV on and select its HDMI input.
  2. Power the module.
  3. Expect boot text, then probably a blank screen or "No signal" (§2.2).

  Also check:
  - Can a micro-HDMI cable reach the Pi in the case (the port nearest USB-C is HDMI 0)?
  - Is a Pi USB port free besides the stick's (only matters for touch)?
  - Any hum with the TV connected?
- **D1 + D2: confirmed on hardware 2026-12-09** (the owner's portable TV; report in
  `firmware/device/display1/display_report.txt`). PY2_OK (all display code compiles in the module's Python 2.7);
  HDMI was off at launch (`state 0x2 [TV is off]`: sys_opt.sh's `tvservice -o` confirmed) and `tvservice -p` plus the
  mode request gave a 1024x600 16-bit framebuffer (was 1824x984: the firmware's default overscan border), scaled by the
  GPU to the TV's preferred 1920x1080i; it followed tangle (CS-5-4) and back; **CPU 1.1 % of one core in the minute
  with an instrument change (tile warm-up), 0.3 % in a quiet minute**; 120 MB in use. No touchscreen, `libosc.so`
  present. To check by eye: 1080i shimmer on thin text (720p, CEA 4, is available), and the overscan border.
- **D1 + D2: built 2026-12-08, no firmware change.** `sc/14_display.scd`
  (SC bank, yellow page, Source button) runs `display/start.sh`, which:
  - copies the stick's `display/` folder to RAM (`/dev/shm/nebdisplay`; nothing is written to the SD card);
  - compiles every file with the module's python2 (the PC has no Python 2.7);
  - appends a report to `display_report.txt` on the stick: `tvservice`, the framebuffer, `/proc/bus/input/devices`,
    modules, sound cards, the Csound OSC plugin, the load, and the previous run's display log;
  - starts `display/nebdisplay.py` with `systemd-run` (Nice 19, idle scheduling, core 3, 150 MB cap, restart on
    crash). Three high blips = running, one low tone = failed.

  The display then follows every instrument you load (through `bootinstr.txt`) until power-off: the knob page with
  that instrument's labels, nickname and CS-5-4 position, and, since there are no live values yet, its help pages in
  between (knob page 20 s, then up to three help pages of 10 s). Its log, in RAM, records its CPU use every minute;
  the next launch copies that to the report.
  - **Program:** `display/nebdisplay.py` with `nd_fb.py` (framebuffer: `tvservice -p`, the 8 → 16-bit re-set,
    1024x600 asked for and scaled by the GPU, tty1 in graphics mode), `nd_font.py` (bitmap fonts from
    `tools/display_fonts.py`), `nd_canvas.py` (cached tiles), `nd_pages.py` (the owner's layout), `nd_status.py`
    (bootinstr.txt, the §5.2 messages, `/display/<key>` from instruments).
  - **Tests:** `python tools/display_tests.py` (18: the module code on a fake framebuffer, the PNGs it draws in
    `firmware/dist/display_sim/`, OSC, positions, page cycling, other screen sizes, a Python 2 source scan) and
    `tools/display_launcher_test.sh` in WSL (16 checks of `start.sh` with stand-in commands).
  - **PC timings** (i7-7600U, after the ring tiles are warmed up): idle tick 0.01 ms with no packets, 0.18 ms with
    one; two knobs turning 0.4 ms; all sixteen values changing 1.0 ms. The Pi will be several times slower; the log
    measures it.
  - **Owner's test:**
    1. Switch the TV on (aerial unplugged), select its HDMI input, power the module.
    2. Load `14_display` (SC bank, yellow page, Source button). After the SC start (~10 s), listen for three blips.
    3. The screen shows "Waiting for an instrument" or the 14_display page. Load another instrument, for example
       tangle: within a second the screen shows [BENJOLIN] CS-5-4 with its labels, then its help pages.
    4. Play for a few minutes; listen for anything different in the audio.
    5. Bring back `display_report.txt` from the stick (load `14_display` once more first, so the report includes
       the display's log and CPU figures).
- **D3 on hardware 2026-12-09: uf2_6 installed, "looks great"; navigation "excellent".** The owner's notes and the fixes
  (display files on the stick; firmware uf2_7, `docs/FIRMWARE.md`):
  1. alt knobs showed ~100 % ("5 o'clock") after a load: their reading is stale until Source is held. uf2_7 showed
     "-" for a waiting alt knob (`/fw/wait`); the owner wanted the real value, which the firmware knows (the LED
     guide uses it), so uf2_8 sends the held value and the display shows the ring there with the ball at the knob;
  2. back from ALT a held knob showed a green CV arc, and the arc left marks when it went: the arc now measures from
     the held value when the knob waits (and only appears when the firmware reads CV on that jack), and an empty
     band also clears the knob dot;
  3. topo (and spectral) showed no alt meanings: their guides write the alt layer as a bold line plus a plain-name
     table, or one paragraph; `tools/nebinfo.py` now reads both (no guide changed);
  4. a short tap on File / Reset didn't always show: uf2_7 remembers a press between packets;
  5. a lit button was a bright white block (a clock on Reset strobed): now a soft blue-grey face with a blue edge.
  6. bruxa (cauldron) "isn't showing alt meanings or values on the main page": it uses only alt Window and alt Blend
     (and the input gain); the others now say "alt not used" (grey "(not used)" in the ALT view) instead of
     "alt -" or the panel name. An instrument with a map file lists every knob it uses, so a missing one is unused;
     no map file = generic names. The values were the uf2_7 "-" (gone with uf2_8). A long one-word button name
     (WOW&FLUTTER) now steps down a font size before it is cut short.
- **D3: firmware uf2_6, built 2026-12-08** (install and test: `docs/FIRMWARE.md`, "To do").
  - `displaysender.py`: the §5.2 messages from `ui.update()` (changes at most every 0.1 s, everything every 1 s,
    cached values only), load events from `nebulae.py`, and the launcher in `fileloader.reload` (runs
    `display/start.sh` once per boot if the stick has it and the display isn't running). `display = 0` = off.
  - The display program's side: live rings and pickup dot, the ALT view on Source, lit buttons, "loading" /
    "failed" in the header, the **selector page** while Speed is held (the bank by pages in the Pitch lights'
    colours, the running one marked, the current page's five instruments where their buttons are;
    `firmware/dist/display_sim/9_selector.png`), and the help pages after 45 s without a change on the panel
    (any change returns to the knob page).
  - Tests: 16 new firmware tests, including the real controlhandler + ui + sender driving the real display
    program; `tools/display_tests.py` 21.
  - Not done yet: `/fw/files` (the Csound audio file names on File).
- **D4: state feedback: dropped** (the owner wants the display patch-agnostic, §5.5). Patch-agnostic instead: a
  CV arc on each knob ring (the firmware already sends each knob's CV), a control-history page, and the factory
  instruments' file names (they use the firmware's own File index).
- **D5: visualiser.** Control history first (free), then audio taps for chosen instruments.
- **D6: touch.** Tabs and scrolling; touch loading only if it's still wanted.

Each phase is usable on its own, and the owner can stop after any of them.

## 8. Choosing a screen
- **Why it matters:** the Pi asks the screen for its mode (EDID) at power-on.
  - Standard modes (1280×720, 1920×1080, 1024×768, 1280×800) always work.
  - 1024×600, the usual cheap 7" Pi screen, has no standard code. It works only if the screen describes it correctly.
  - Waveshare's own wiki for the 7" (C) tells Pi users to add `hdmi_cvt 1024 600 …`, which we can't (§2.1).
- **Wanted:**
  - 5–7", IPS (the rack is seen at an angle);
  - a standard native mode, or proven to work with an untouched `config.txt`;
  - its **own power input**, separate from any touch USB;
  - full-size HDMI in;
  - fully working with the USB unplugged.
- **Candidates:**
  - a Waveshare 7" (H) with case ("driver free", 1024×600, IPS, toughened glass), which probably matches the
    Amazon listing the owner found. "Driver free" probably means a correct EDID, but not certainly;
  - a 7" camera field monitor (mains or battery powered, standard-mode inputs, a stand mount, no USB);
  - the portable TV itself, if its size suits.
- **Buy with returns and run D0 first:** clear boot text at the right size means the screen will work.

## 9. Later: CV outputs over USB
A USB microcontroller with DACs (a separate project) can reuse this design without complicating it:
- it subscribes to the status sender by adding its port to the list (§5.2);
- instruments address it in their own OSC namespace (`/cv/<n> <volts>`) on its own port, through a small bridge
  process with the same launch and isolation as `nebdisplay`.

The display program doesn't route CV, and the firmware stays one-way.

## 10. Sources read
`Code/nebulae/`: `nebulae.py`, `controlhandler.py`, `control.py`, `ui.py`, `instrparser.py`, `instrpager.py`,
`fileloader.py`, `filehandler.py`, `stickfolders.py`, `pdsender.py`, `scsender.py`, `neb_globals.py`, `nebopts.py`.
`Code/scripts/`: `startup.sh`, `sys_opt.sh`, `mountfs.sh`. Also `Code/localfiles/config.txt`,
`Code/localfiles/nebulae.service`, `firmware/device/inventory_220611_132939.txt`, `instr/sc_probe.instr`,
`docs/HDMI_KEYBOARD.md`, `docs/FIRMWARE.md`, `docs/PROTOCOL.md`, `docs/manual/17h_veil.md` (guide shape).
Screen notes: [Waveshare 7" HDMI LCD (C) wiki](https://waveshare.com/wiki/7inch_HDMI_LCD_(C)),
[Waveshare 7" HDMI LCD (H) with case](https://www.waveshare.com/product/7inch-hdmi-lcd-h-with-case.htm),
[Core Electronics forum: Pi 4 at the wrong resolution with the config lines](https://forum.core-electronics.com.au/t/waveshare-7inch-lcd-ips-1024x600/13226).
