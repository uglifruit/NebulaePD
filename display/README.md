# display/: the companion display (program, fonts, help files)

The HDMI companion display ([`docs/DISPLAY.md`](../docs/DISPLAY.md)) shows the running instrument's knobs, buttons
and guide. This folder goes on the stick as it is (`display/` in the stick root, without `__pycache__`), with
`sc/14_display.scd` in the stick root: that SC patch runs `start.sh`, which copies the folder to RAM and starts
`nebdisplay.py` (DISPLAY.md §7, D1 + D2). The firmware itself ignores the folder.

| File | What it is |
|---|---|
| `start.sh` | The launcher: copy to RAM, python2 check, report to `display_report.txt` on the stick, start at idle priority |
| `nebdisplay.py` | The display program (Python 2.7 + numpy on the module) |
| `nd_fb.py`, `nd_font.py`, `nd_canvas.py`, `nd_pages.py`, `nd_status.py` | Its screen, fonts, drawing, pages, and what it listens to |
| `infofiles.py` | Reads the help and mapping files below |
| `fonts/` | Bitmap fonts made by `tools/display_fonts.py` from DejaVu (free licence, `fonts/LICENSE.txt`) |
| `info/` | Help and mapping files, generated from the guides |
| `nicknames.txt` | Yours: the titles on screen |

Tests: `python tools/display_tests.py`, and `tools/display_launcher_test.sh` in WSL.

## info/: one pair of files per instrument (59 so far)
| File | What it is |
|---|---|
| `<key>.map.txt` | The mapping: a short label and the full description for every knob and button, main and alt layer, plus defaults, LED meanings and File's states (`file.values`) where the guide gives them |
| `<key>.help.txt` | The whole guide as plain text (UTF-8, wrapped at 76 columns, panel maps kept as drawn) |

They are **generated** from the guides (`docs/manual/*.md`, `patches/*_README.md`, `docs/STORYTELLER.md`):
```
python tools/nebinfo.py            # rewrite display/info/
python tools/nebinfo.py --check    # are they up to date?
python tools/nebinfo.py --show veil
python tools/nebinfo_tests.py
```
Edit the guide, not the generated file. A new instrument gets a line in `INSTRUMENTS` in `tools/nebinfo.py`.

**Instruments without a pair:**
- `01_sctest`, the test patches and the utilities (no guide);
- third-party instruments that you add later.

The display shows the generic panel names for these. Anyone can write a `.map.txt` by hand in the same format.

## The key and finding a file
- `<key>` is the instrument's name without the stick's ordering prefix or a version (`infofiles.key_of`):
  - `015_veil` → `veil`;
  - `J_resonator` → `resonator`;
  - `005_realms_v1.0` → `realms`;
  - `02_sc_drift` → `sc_drift`.
- The factory names (`a_granularlooper`, …) start with a lower-case letter and are kept whole.
- So renumbering the stick doesn't break the lookup.
- An instrument with a different name on the stick lists it in its map file's `aliases` line. For example, gloop is
  `E_echo` on the stick, so `gloop.map.txt` has `aliases = echo`. `infofiles.Index(folder).find(name)` tries the
  name, its key, then the aliases.

## Nicknames
`display/nicknames.txt` is yours to edit (`tangle = BENJOLIN`). Run `python tools/nebinfo.py` afterwards; the
nickname goes into the map file and becomes the title on the knob page (mock-ups: `tools/display_mock.py`).

## Map file format
```
name = veil
nickname = VEIL                     the title on screen: display/nicknames.txt (yours), else the name
engine = Csound                     Csound | Pd | SuperCollider
bank = user                         factory | user | puredata | supercollider
title = veil: a drone voice with six algorithms, formants, overtones and motion
about = A Csound drone voice and effect. ...

[main]
start = OVERTONES | Overtones: the timbre scan (see the table)
file = ALGORITHM | Next algorithm (six go round); the old one fades out
file.values = Swarm, Choir, Overtone stack, FM pair, Ring, Resonant noise
freeze = HOLD | Hold: the motion and the glide stop exactly where they are
freeze.led = on = held

[alt]
start = Stereo width | Stereo width
start.default = medium
```
- Controls: `pitch speed start size density overlap window blend record file source reset freeze`, plus `eol`.
- `label | description`. The label is the panel map's name where the guide has one, otherwise the start of the
  description.
- Extras: `.note` (the small print under a button in the panel map: "hold", "on/off"), `.default`, `.led`,
  `.values`. The values give names to the numbers an instrument sends back
  (`/display/file 2` = Overtone stack, DISPLAY.md §5.5).
- `#` starts a comment.
- `display/infofiles.py` reads it. It is plain Python 2/3 for the module, and keeps unknown keys, so the format can
  grow.
