# The companion display: a screen for the Nebulae

An HDMI screen beside the case shows what the panel is doing on whatever instrument is loaded:
- what each knob and button does on this instrument;
- where every knob is, its CV, and the alt layer;
- a quick-reference card;
- the bank while you choose an instrument.

It never changes an instrument and never takes a control away from the panel. It's an extra, and the module works
exactly as before without it.

## What you need
- **A screen with an HDMI input** and its own power, and a **micro-HDMI** to HDMI cable or adaptor for the Pi
  (micro, not mini). A TV works well.
  - Unplug a TV's aerial: it can bring hum.
  - Choose a screen that works without any settings on the Pi. The Pi's display settings can't be changed on the
    Nebulae, so standard resolutions (720p, 1080p) are safest.
  - **Switch the screen on before the module.** The Pi only drives a screen it finds at power-on.
- **The display folder** in the stick's root, and **14_display** in the SuperCollider bank.
- **Firmware uf2_8** (or later) for the live values.
  - With older firmware the screen shows the labels and the help only, and says "labels only".

## Starting it
- **With uf2_8 it starts by itself** at the first instrument load after power-on. That one load takes a few seconds
  longer, and `neb_log.txt` on the stick says "uf2: display: started".
- **To restart it,** for example after copying new display files to the stick, load **14_display** (SuperCollider
  bank). Audio passes through it, and you hear:
  - **three high blips** = the display is running;
  - **one low tone** = it failed: `display_report.txt` on the stick says why.

  Then load any instrument: the display follows it.
- **To turn it off:** `display = 0` in `neb_options.txt` on the stick.

## The knob page
```
 [BENJOLIN]  MAIN   tangle . Csound                           CS-5-4
               (o) SPEED   OSC2
                   alt Input gain . 17
 (o) START   REG -> OSC1                  (o) SIZE   LENGTH
     alt Filter response . 67                 alt Stereo spread . 76
 (o) DENSITY REG -> OSC2    (o) PITCH  OSC1   (o) OVERLAP RESONANCE
          (o) BLEND  REG -> FILTER     (o) WINDOW  CUTOFF
 [ INPUT ]  [ MODE ]  [ XOR ]  [ EXT CLOCK ]  [ LOCK ]
```
- **The top line:**
  - the **nickname**: what the instrument is modelled on (BENJOLIN for tangle, PLEXIPHON for lattice), or what it is
    where it has no model;
  - **MAIN** or **ALT**;
  - the instrument's real name and engine;
  - its place in the selector: **CS-5-4** = Csound bank, page 5, button 4 (QB = factory, PD = Pure Data,
    SC = SuperCollider).
- **The eight knobs** sit where they are on the panel. Each shows:
  - its panel name, small;
  - what it does on this instrument, large;
  - **a ring with the value**: 0–100, Pitch in semitones from its click, Speed ± round its centre;
  - **the other layer**, small: "alt Stereo spread · 76". **"alt not used"** = that alt knob does nothing on this
    instrument.
- **The green arc** outside a ring is the CV: how far the CV jack is moving that knob's value, from where the knob is
  set (**white dot**) to what the instrument gets. No CV patched, no arc. It moves about ten times a second, so slow
  LFOs and envelopes look smooth and fast ones jump.
- **The ball and "turn to pick up"** mark a knob whose value is being held after a layer change: the ring shows the
  held value, the **ball shows where your knob is**. Turn the knob to the ball's value and it takes over. The button
  LEDs show the same thing.
- **The five buttons** along the bottom, left to right as on the panel: what each does here, with any small print
  ("hold", "on/off"). **A lit button** (soft blue) follows its LED; a short tap or a clock on its jack shows too.

## Holding Source: the alt layer
Hold Source and the page swaps: the alt meanings in orange, large, and the main ones small. Alt knobs pick up the
same way: after loading an instrument, each alt knob is held until you turn it to its pickup point (the ball shows the
way).

## Holding Source still: the quick-reference card
Hold Source **and turn nothing for 2 seconds**: the screen shows one card for this instrument:
- a line about it;
- the five buttons and what each does;
- **holds, combos and resets**: the instrument's own (for example tangle's File held 1 s = back to Classic), its
  Source + button functions, and the module's:
  - **Source + Pitch click**: every alt setting back to its default;
  - **Source + Speed click**: input gain back to 0 dB;
  - **hold Speed**: choose an instrument.

Let go of Source to return. Turning a knob while you hold Source keeps the alt view instead, so adjusting the alt
layer is never interrupted. The full guide stays in this manual.

## Holding Speed: choosing an instrument
While the selector is open, the screen shows the whole bank:
- **one row per page**, with a square in that page's Pitch-light colour (a gap in the square = the light blinks);
- the **running instrument** marked in blue;
- **the current page's five instruments across the bottom**, in the same order as the five buttons that load them:
  nickname, file name, and a one-line description above each.

Turn Pitch and the rows follow. Press a button to load, as usual.

## Nicknames
The nicknames are listed in `display/nicknames.txt` (in the project, `name = NICKNAME`), chosen to decode the names:
what each instrument is modelled on. After a change the display's help files are rebuilt and copied to the stick.

## What it costs
- It runs as its own program at the **lowest priority** on a core of its own: the audio and the controls always come
  first. Measured on the module: **0.3–1.1 % of one core**.
- It works from memory and writes nothing to the SD card. Power-off clears it.
- If it fails, only the screen stops: the instrument carries on.

## If something's wrong
| You see | Try |
|---|---|
| Nothing on the screen | Switch the screen on, choose its HDMI input, then power the module again (the Pi only drives a screen it finds at power-on). Or load `14_display` and read `display_report.txt` |
| The picture inside a black border | Normal: the Pi leaves a margin |
| "labels only" in the top line, rings empty | The firmware is older than uf2_6: install uf2_8 |
| A knob shows a value you didn't set | It's held after a layer change: the ball shows where your knob is. Turn to it |
| You don't want it | `display = 0` in `neb_options.txt` |
