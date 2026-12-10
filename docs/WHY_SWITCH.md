# Why switch from the stock firmware?

Nebulae Unbound's custom firmware (**uf2_8**) is Qu-Bit's own Pi 4 firmware (v2.1.2) with a set of changes on top.
Everything you have now keeps working:
- the factory instruments;
- your Csound and Pure Data files;
- the panel.

What changes is how the module feels to play. This page walks through each difference, with pictures.

**In short:**

| | Stock v2.1.2 | Custom firmware uf2_8 |
|---|---|---|
| **Choosing an instrument** | Pitch slides along one instrument at a time; pick, then click Speed | Pitch turns whole pages, the light shows which page, and a press loads at once |
| **Banks** | Csound · factory · Pure Data | Csound · factory · Pure Data · **SuperCollider** |
| **How many instruments** | Every one, but only by scrolling one at a time | Every one, five at a time, by page colour |
| **V/oct jumps** | Glide in over ~37 ms (measured) | Arrive in about one control pass, ~5 ms (calculated) |
| **Knobs after the ALT layer** | Jump to wherever the knob is | **Pick up** where you left them |
| **Finding a held value** | Guess, or sweep the knob end to end | The buttons blink the way to turn |
| **A screen** | None | An optional **HDMI companion display** |
| **An instrument that crashes** | Can boot-loop the module | Falls back to the granular looper |

Each change can be switched back to stock behaviour (see [Your choice](#your-choice-every-change-has-an-off-switch)).
**The firmware is for Pi 4 units only** (see [What it costs](#what-it-costs)).

## 1. Choosing an instrument

![Stock: Pitch slides a window of five along one instrument per click, the light stays green. Custom: Pitch moves a whole page of five, the light's colour shows the page, a lit button loads at once.](img/why/selector.svg)

**Stock:**
- Hold Speed and turn it to choose a bank.
- Pitch moves the five buttons along the list **one instrument per click**.
- The Pitch light stays green, so it never tells you where you are. Only an end button blinks when there are more
  instruments beyond it.
- To load, press a button to pick the instrument, then click Speed.

**Custom firmware:**
- **Pitch turns a whole page of five per click**, and the Pitch light's colour says which page you're on:
  white 1-5, orange 6-10, yellow 11-15, blue 16-20, green 21-25, purple 26-30. After that the same six colours
  come round again, blinking slowly (31-60), then blinking fast (61 on).
- **A lit button loads its instrument straight away**, and the bright one is what's playing.
- The selector opens on the page that is playing.
- A Pitch or Speed click leaves without loading.

Your instrument is always "the green page, third button", so you can go straight to it without counting.

**No limit, and the right file every time:**
- A bank can hold any number of instruments, and every one of them is reachable by page.
- Some stock bugs are fixed:
  - files past the fifth could show in the wrong place after a reboot;
  - the Pure Data bank listed any file whose name ended in "d";
  - a name like `drone` could match `01_drone`.
- `.pd` files whose names start with `_` are hidden from the list, so helper patches don't take up a slot.

## 2. V/oct notes arrive on time

Stock firmware smooths the Pitch CV with a filter that glides into every new note. We measured it on a module with
a logging patch, using a square wave into Pitch CV. An 18-semitone drop arrives like this:

![A chart: stock firmware (measured) reaches 46% of the jump after one 5.5 ms control pass, 90% after about 21 ms and settles after about 37 ms. Custom firmware (calculated) arrives after one pass, about 5 ms.](img/why/voct.svg)

| ms after the CV changes | 5.5 | 9.7 | 15.2 | 20.7 | 26.2 | 31.7 | 37.2 |
|---|---|---|---|---|---|---|---|
| Stock, measured: % of the jump arrived | 46 | 76 | 89 | 95 | 98 | 99.2 | 100 |
| Custom, calculated | 99.75 | 100 | 100 | 100 | 100 | 100 | 100 |

**Why it matters:** with a sequencer into V/oct, every new note on stock scoops into pitch over 20-40 ms. On a
plucked or struck sound (a resonator, a string, a low-pass gate) the attack happens before the pitch has arrived,
and you hear a smear. The custom firmware's filter takes the new value in a single control pass. A steady CV is
still held steady: the same noise gate that stops pitch wobble is still there.

The custom firmware's figure is calculated from its filter setting. It hasn't been re-measured on the module yet.

Like the glide? Put `pitch_coeff = 0.33` in `neb_options.txt` on the stick, and you have stock's back.

## 3. The ALT layer: knobs pick up where you left them

Every Nebulae instrument has a second layer of controls. **Hold Source and turn a knob** to reach its alt function,
then let go of Source to return. One physical knob now controls two values, so after a layer change the knob is
usually somewhere else than the value it controls.

### What stock does: it jumps
![Two charts. Stock: after letting go of Source the value stays at 60% until the knob moves a little, then jumps to the knob at 30%. Custom: the value stays at 60% until the knob reaches 60%, then follows it.](img/why/pickup.svg)

On stock, the held value stays put only until you nudge the knob. It then **jumps** to wherever the knob is. The
jump happens going into ALT and coming out of it, on every instrument. You hear it as a sudden change of filter,
decay or level the moment you touch a knob.

### What the custom firmware does: it picks up
The value stays exactly where you left it until **the knob reaches it** (or passes through it), then the knob takes
over smoothly. A fast turn can't skip over the pickup point. Nothing jumps, in either direction.

### The pickup guide: the buttons point the way
"Turn it until it picks up" only helps if you know which way to turn. So while you turn a knob that is waiting to
pick up, **one button blinks**, and the four buttons read left to right like a meter:

![The pickup guide: Record blinks when the held value is much lower than the knob (turn anticlockwise a long way), File when a little lower, Reset when a little higher, Freeze when much higher. All four flash once at the pickup.](img/why/pickup_leds.svg)

- **Record** blinks: the held value is much lower. Turn anticlockwise, a long way.
- **File** blinks: a little lower. Turn anticlockwise, nearly there.
- **Reset** blinks: a little higher. Turn clockwise, nearly there.
- **Freeze** blinks: much higher. Turn clockwise, a long way.
- **All four flash once:** picked up. The normal lights come back.

"Much" means more than 15% of the knob's turn. A knob you haven't touched since the layer change shows nothing.

With the companion display connected, the screen shows the same thing. The ring is the held value, the **ball** is
where your knob is, and the label says "turn to pick up" with an arrow:

![The companion display: the Size knob's ring at the held value, a ball where the knob is, and the hint "turn to pick up".](img/why/display_pickup.png)

### And a clean start for Pure Data patches
- **Stock:** a Pd patch started with whatever alt values the last Csound instrument had left behind, because Pd
  mode never saves its own.
- **Custom firmware:** every Pd patch starts with its alt layer at the defaults.

## 4. The HDMI companion display (optional)

![The Nebulae in a rack with a small HDMI screen above it, showing tangle's knob page](img/nebulae_display.jpg)

Plug a screen (a small TV works) into the Pi's micro-HDMI port and it shows what the panel is doing on whatever
instrument is loaded:
- **what each knob and button does** on this instrument, with its alt function underneath;
- **live knob positions**, with any CV shown as an arc;
- the **pickup ball** while a knob is waiting;
- the **alt layer** while you hold Source (below), and which buttons are lit;
- **the whole bank, with a line about each instrument,** while you choose;
- a **quick-reference card**: hold Source still for 2 s.

![Holding Source on the Nebulae: the screen switches to the alt layer, showing each knob's alt function](img/nebulae_display_alt.jpg)

It's entirely optional:
- the module works exactly as before without a screen;
- the display never changes an instrument;
- it runs at idle priority, so the audio comes first.

What you need, and how to start it, is in [the display guide](manual/00_u_display.md).

## 5. And more
- **SuperCollider:** a third engine, with 12 instruments here (drones, a sequencer, a harmoniser, a radio, a
  west-coast voice…). Patches written for Technobear's firmware run unchanged.
- **Safer loading:**
  - **Stock:** an instrument that crashed at load restarted the module into the same instrument, over and over. The
    way out was to overwrite the file on the stick.
  - **Custom firmware:** a failed load falls back to the granular looper, and a boot guard stops the loop.
- **Pure Data that keeps its controls:**
  - **Stock:** a slow-loading patch could miss the control connection and get no knobs for the whole session.
  - **Custom firmware:** the connection is retried until the patch answers.
  - Pd externals (`.pd_linux`) copied to the stick load with your patches.
- **Your settings survive an update.** The custom firmware brings back your calibration, last instrument and alt
  settings after a firmware update.
- **Hold Pitch at power-on** now really resets the settings. On stock a bug stopped it after calibrating.
- **Pearls** (Mutable Instruments Beads, ported by XponentOneAudio) gets the plugin folder it needs.
- **sc_radio's stations** come from a `radio/` folder on the stick.

## Your choice: every change has an off switch
A text file `neb_options.txt` in the stick root (optional) turns things back to stock:

| Line | Default | Stock behaviour |
|---|---|---|
| `pitch_coeff = 0.95` | 0.95 (fast) | `0.33` = stock's glide |
| `knob_pickup = 1` | pickup on | `0` = jump, as stock |
| `pickup_leds = 1` | the button guide on | `0` = off |
| `display = 1` | the display starts when its folder is on the stick | `0` = never |
| `sel_page_steps = 4` | one Pitch detent per page | 1-16 encoder steps per page |

## What it costs
- **Pi 4 units only.** Look at the Raspberry Pi on the back of the module:
  - a Pi 4 has a **USB-C** power socket and **two micro-HDMI** sockets;
  - a Pi 3 has micro-USB power and one full-size HDMI socket, and must not install this firmware.
- **It's unofficial.** It isn't made or supported by Qu-Bit Electronix. It has been played on one Pi 4 module so far.
- **Installing recalibrates the CV inputs,** so unplug every CV and gate cable first, as for any Nebulae update.
- **Going back is one update away.** The download includes a backup instrument to run first, and Qu-Bit's stock
  firmware to go back with.

## Get it
Download **uf2_8** from the [Releases page](https://github.com/uglifruit/nebulae-unbound/releases). Read
`READ_ME_FIRST.txt` in the download before installing. [The firmware notes](FIRMWARE.md) have the full technical
history.
