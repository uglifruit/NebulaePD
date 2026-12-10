#!/usr/bin/env python3
"""Figures for docs/WHY_SWITCH.md (why move from the stock firmware): SVGs in docs/img/why/.

  python tools/why_figures.py

- voct.svg: an 18-semitone V/oct drop arriving, stock (measured on the module with 99_pitchlog,
  firmware/device/neb_pitchlog_220611_121645.txt) against the custom firmware (calculated: its one-pole at 0.95,
  two steps per 5.3 ms poll pass).
- selector.svg: choosing an instrument, stock against the custom firmware.
- pickup.svg: a knob after leaving the alt layer, stock (jumps) against the custom firmware (picks up).
- pickup_leds.svg: the pickup guide on the button LEDs.
- display_pickup.png: the companion display's pickup ball (cropped from docs/img/display_tangle.png).

Colours: the dataviz reference palette (slot 1 blue = custom firmware, slot 2 orange = stock; validated as a pair),
light and dark surfaces through prefers-color-scheme. The LED colours in selector.svg are the panel's own.
"""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "docs", "img", "why")
LOG = os.path.join(REPO, "firmware", "device", "neb_pitchlog_220611_121645.txt")
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

STYLE = """<style>
  .bg{fill:#fcfcfb} .ink{fill:#0b0b0b} .ink2{fill:#52514e} .mute{fill:#898781}
  .grid{stroke:#e1e0d9} .axis{stroke:#898781} .ring{stroke:#fcfcfb}
  .new{stroke:#2a78d6} .newf{fill:#2a78d6} .old{stroke:#eb6834} .oldf{fill:#eb6834}
  .knob{stroke:#898781} .panel{fill:#f1f0ec} .btn{fill:#e6e5df;stroke:#b9b8b1} .btnlit{fill:#fff6cf;stroke:#d9a400}
  .blab{fill:#52514e} .blablit{fill:#52514e}
  .ray{stroke:#d9a400} .tile{fill:#ffffff;stroke:#b9b8b1} .tilerun{fill:#ffffff;stroke:#0b0b0b}
  .win{stroke:#eb6834;fill:none} .pg{stroke:#2a78d6;fill:none}
  text{font-family:%s}
  @media (prefers-color-scheme: dark){
    .bg{fill:#1a1a19} .ink{fill:#f0efec} .ink2{fill:#c3c2b7} .grid{stroke:#2c2c2a} .ring{stroke:#1a1a19}
    .new{stroke:#3987e5} .newf{fill:#3987e5} .old{stroke:#d95926} .oldf{fill:#d95926}
    .panel{fill:#242423} .btn{fill:#3a3a38;stroke:#57564f} .btnlit{fill:#fff6cf;stroke:#ffd34d} .ray{stroke:#ffd34d}
    .blab{fill:#c3c2b7}
    .tile{fill:#2c2c2a;stroke:#57564f} .tilerun{fill:#2c2c2a;stroke:#f0efec}
    .win{stroke:#d95926} .pg{stroke:#3987e5}
  }
</style>""" % FONT


def svg(w, h, body, title, desc):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" '
            'aria-labelledby="t d">\n<title id="t">%s</title>\n<desc id="d">%s</desc>\n%s\n'
            '<rect class="bg" x="0" y="0" width="%d" height="%d" rx="10"/>\n%s\n</svg>\n'
            % (w, h, w, h, title, desc, STYLE, w, h, body))


def t(x, y, s, cls="ink", size=13, anchor="start", weight="normal"):
    return ('<text class="%s" x="%.1f" y="%.1f" font-size="%d" text-anchor="%s" font-weight="%s">%s</text>'
            % (cls, x, y, size, anchor, weight, s))


def line(x1, y1, x2, y2, cls, w=1, dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<line class="%s" x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke-width="%s" stroke-linecap="round"%s/>'
            % (cls, x1, y1, x2, y2, w, d))


def path(pts, cls, w=2, dash=None):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    p = "M" + " L".join("%.1f %.1f" % q for q in pts)
    return ('<path class="%s" d="%s" fill="none" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round"%s/>'
            % (cls, p, w, d))


def dot(x, y, cls, r=4.5):
    return '<circle class="%s ring" cx="%.1f" cy="%.1f" r="%.1f" stroke-width="2"/>' % (cls, x, y, r)


# ---------------------------------------------------------------- V/oct
def measured_drop():
    """The first clean 1.3 -> 1.0 drop in the stock capture: fraction arrived per poll, with times from the last
    unchanged poll."""
    rows = []
    with open(LOG) as f:
        next(f)
        for ln in f:
            a = ln.strip().rstrip(";").split()
            rows.append((float(a[1]), float(a[2])))
    for i in range(1, len(rows)):
        if rows[i - 1][1] == 1.3 and rows[i][1] < 1.3 and rows[i][0] > 3000:
            t0 = rows[i - 1][0]
            out = [(0.0, 0.0)]
            for tm, v in rows[i:i + 9]:
                out.append((tm - t0, (1.3 - v) / 0.3 * 100))
            return out
    raise SystemExit("no drop found")


def voct():
    stock = measured_drop()
    poll = sum(stock[k + 1][0] - stock[k][0] for k in range(len(stock) - 1)) / (len(stock) - 1)
    new = [(0.0, 0.0)]
    rem = 1.0
    for k in range(1, len(stock)):
        rem *= (1 - 0.95) ** 2          # two filter steps per poll pass
        new.append((k * poll, (1 - rem) * 100))
    W, H, L, R, T, B = 720, 390, 64, 24, 104, 340
    xmax = 45.0
    stock = [q for q in stock if q[0] <= xmax]
    new = [q for q in new if q[0] <= xmax]
    X = lambda ms: L + (W - L - R) * ms / xmax
    Y = lambda p: B - (B - T) * p / 100
    b = [t(24, 34, "How fast a V/oct jump arrives", size=17, weight="600"),
         t(24, 56, "An 18-semitone drop on Pitch CV. Each step is one control pass (~5.5 ms) of the firmware.",
           "ink2", 13)]
    # legend
    b += [line(24, 78, 44, 78, "new", 2), t(50, 82, "custom firmware (calculated)", "ink2", 12),
          line(250, 78, 270, 78, "old", 2), t(276, 82, "stock firmware (measured on the module)", "ink2", 12)]
    for p in (0, 50, 90, 100):
        b.append(line(L, Y(p), W - R, Y(p), "grid", 1))
        b.append(t(L - 8, Y(p) + 4, "%d%%" % p, "mute", 11, "end"))
    for ms in range(0, 46, 5):
        b.append(t(X(ms), B + 18, "%d" % ms, "mute", 11, "middle"))
    b.append(t((L + W - R) / 2, B + 40, "milliseconds after the CV changes", "mute", 12, "middle"))
    b.append(line(L, B, W - R, B, "axis", 1))

    def steps(pts):
        out = [(X(pts[0][0]), Y(pts[0][1]))]
        for k in range(1, len(pts)):
            out.append((X(pts[k][0]), Y(pts[k - 1][1])))
            out.append((X(pts[k][0]), Y(pts[k][1])))
        out.append((X(xmax), Y(pts[-1][1])))
        return out
    b.append(path(steps(stock), "old", 2))
    b.append(path(steps(new), "new", 2))
    for ms, p in stock[1:8]:
        b.append(dot(X(ms), Y(p), "oldf"))
    b.append(dot(X(new[1][0]), Y(new[1][1]), "newf"))
    # annotations (from the analyser over all 15 drops: 90 % after ~21 ms, settled after ~37 ms)
    b.append(t(X(new[1][0]) + 12, Y(100) + 20, "custom: one pass, ~5 ms", "ink", 12))
    b.append(line(X(21), Y(90) + 6, X(21), Y(70), "axis", 1, "3 3"))
    b.append(t(X(21) + 6, Y(70) + 4, "stock: 90% after ~21 ms", "ink", 12))
    b.append(line(X(37), Y(100) + 6, X(37), Y(55), "axis", 1, "3 3"))
    b.append(t(X(37) - 6, Y(55) + 16, "settled after ~37 ms", "ink", 12, "end"))
    return svg(W, H, "\n".join(b), "How fast a V/oct jump arrives",
               "Stock firmware, measured: 46 percent of an 18-semitone drop arrives after one 5.5 ms pass, 90 "
               "percent after about 21 ms, settled after about 37 ms. Custom firmware, calculated: 99.75 percent "
               "after one pass.")


# ---------------------------------------------------------------- selector
LEDS = [("white", "#ffffff"), ("orange", "#ff9a1f"), ("yellow", "#ffe12e"), ("blue", "#2f7dff"),
        ("green", "#22c55e"), ("purple", "#a855f7")]


def selector():
    W, H = 900, 470
    b = [t(24, 34, "Choosing an instrument", size=17, weight="600")]
    colx = (24, 470)
    heads = ("Stock firmware", "Custom firmware")
    for cx, hd in zip(colx, heads):
        b.append('<rect class="panel" x="%d" y="52" width="406" height="400" rx="8"/>' % cx)
        b.append(t(cx + 16, 78, hd, "ink", 15, weight="600"))
    # stock: a sliding window of five over 14 tiles
    sx, sy, tw = colx[0] + 16, 120, 25
    b.append(t(sx, 104, "Turn Pitch: the five buttons slide along ONE instrument per click", "ink2", 12))
    for i in range(14):
        b.append('<rect class="tile" x="%d" y="%d" width="%d" height="26" rx="4"/>' % (sx + i * (tw + 2), sy, tw))
        b.append(t(sx + i * (tw + 2) + tw / 2, sy + 17, str(i + 1), "mute", 10, "middle"))
    b.append('<rect class="win" x="%d" y="%d" width="%d" height="34" rx="6" stroke-width="2.5"/>'
             % (sx + 6 * (tw + 2) - 3, sy - 4, 5 * (tw + 2) + 4))
    b.append(t(sx + 6 * (tw + 2) + 2.5 * (tw + 2), sy + 50, "the five buttons now show 7-11", "ink2", 11, "middle"))
    b.append(t(sx + 2, sy + 50, "← 1 click →", "mute", 11))
    rows = [("Pitch light", "always green: it never says where you are"),
            ("Banks", "3: Csound · factory · Pure Data"),
            ("To load", "press a button to pick it, then click Speed"),
            ("Where you are", "an end button blinks if there are more beyond it"),
            ("After a reboot", "instruments past the fifth could show in the wrong place")]
    for k, (a, c) in enumerate(rows):
        y = 238 + k * 43
        b.append(t(sx, y, a, "ink", 13, weight="600"))
        b.append(t(sx, y + 18, c, "ink2", 12))
    # custom: pages with their lights
    nx, ny = colx[1] + 16, 120
    b.append(t(nx, 104, "Turn Pitch: one whole PAGE of five per click", "ink2", 12))
    pw = 58
    for pi, (name, col) in enumerate(LEDS):
        px = nx + pi * (pw + 4)
        for j in range(5):
            cls = "tilerun" if (pi == 2 and j == 1) else "tile"
            b.append('<rect class="%s" x="%.1f" y="%d" width="9" height="26" rx="2"/>' % (cls, px + j * 11.2, ny))
        b.append('<circle cx="%.1f" cy="%d" r="7" fill="%s" stroke="#898781" stroke-width="1"/>'
                 % (px + pw / 2 - 2, ny + 44, col))
        b.append(t(px + pw / 2 - 2, ny + 66, "%d-%d" % (pi * 5 + 1, pi * 5 + 5), "mute", 10, "middle"))
    b.append(t(nx, ny + 86, "then the six colours again, blinking slowly (31-60), then fast (61 on)", "ink2", 11))
    rows = [("Pitch light", "shows the page: white, orange, yellow, blue, green, purple"),
            ("Banks", "4: Csound · factory · Pure Data · SuperCollider (blue)"),
            ("To load", "press a lit button: it loads at once (bright = playing)"),
            ("Where you are", "it opens on the page that is playing"),
            ("How many", "no limit: every file in a bank is reachable")]
    for k, (a, c) in enumerate(rows):
        y = 238 + k * 43
        b.append(t(nx, y, a, "ink", 13, weight="600"))
        b.append(t(nx, y + 18, c, "ink2", 12))
    return svg(W, H, "\n".join(b), "Choosing an instrument: stock against the custom firmware",
               "Stock: Pitch slides a five-instrument window one instrument at a time with a green light that "
               "never shows the position, three banks, pick then click Speed to load. Custom: Pitch moves a whole "
               "page of five, the Pitch light colour shows the page, four banks including SuperCollider, a lit "
               "button loads at once, no limit.")


# ---------------------------------------------------------------- pickup
def pickup():
    W, H = 900, 400
    b = [t(24, 34, "Letting go of Source: a knob whose value was left behind", size=17, weight="600"),
         t(24, 56, "Before ALT the knob set a value of 60%. You moved it to 20% while holding Source. "
                   "Now you let go and turn it up.", "ink2", 13),
         line(24, 78, 44, 78, "knob", 2, "5 4"), t(50, 82, "where the knob is", "ink2", 12),
         line(190, 78, 210, 78, "old", 2), t(216, 82, "what the instrument gets, stock", "ink2", 12),
         line(440, 78, 460, 78, "new", 2), t(466, 82, "what the instrument gets, custom firmware", "ink2", 12)]
    panels = ((24, "Stock: it JUMPS", "old"), (470, "Custom firmware: it PICKS UP", "new"))
    for px, head, cls in panels:
        L, R, T, B = px + 44, px + 400, 130, 340
        X = lambda f: L + (R - L) * f
        Y = lambda p: B - (B - T) * p / 100
        b.append(t(px + 16, 112, head, "ink", 15, weight="600"))
        for p in (0, 50, 100):
            b.append(line(L, Y(p), R, Y(p), "grid", 1))
            b.append(t(L - 8, Y(p) + 4, "%d%%" % p, "mute", 11, "end"))
        b.append(line(L, B, R, B, "axis", 1))
        b.append(t((L + R) / 2, B + 22, "you turn the knob up →", "mute", 12, "middle"))
        knob = lambda f: 20 + 70 * f            # 20 % -> 90 %
        b.append(path([(X(0), Y(knob(0))), (X(1), Y(knob(1)))], "knob", 2, "5 4"))
        if cls == "old":
            fj = 10 / 70.0                       # stock: the knob moves 0.1, then the value jumps to it
            b.append(path([(X(0), Y(60)), (X(fj), Y(60)), (X(fj), Y(knob(fj))), (X(1), Y(knob(1)))], "old", 2))
            b.append(dot(X(fj), Y(knob(fj)), "oldf"))
            b.append(t(X(fj) + 14, Y(18), "jumps from 60% to 30%", "ink", 12))
            b.append(t(X(fj) + 14, Y(18) + 16, "as soon as the knob moves", "ink2", 12))
        else:
            fp = 40 / 70.0                       # custom: held until the knob reaches 60 %
            b.append(path([(X(0), Y(60)), (X(fp), Y(60)), (X(1), Y(knob(1)))], "new", 2))
            b.append(dot(X(fp), Y(60), "newf"))
            b.append(t(X(fp) - 4, Y(60) - 14, "picks up here", "ink", 12, "end"))
            b.append(t(X(0) + 4, Y(60) + 20, "held at 60% until the knob gets there", "ink2", 12))
    return svg(W, H, "\n".join(b), "Knob pickup after the alt layer: stock against the custom firmware",
               "Stock: after letting go of Source, the value stays at 60 percent until the knob moves a little, "
               "then jumps to the knob at 30 percent. Custom firmware: the value stays at 60 percent until the "
               "knob reaches 60 percent, then follows it smoothly.")


# ---------------------------------------------------------------- pickup LEDs
BTN = ["RECORD", "FILE", "SOURCE", "RESET", "FREEZE"]


def buttons(x, y, lit, b):
    for i, name in enumerate(BTN):
        bx = x + i * 74
        on = i in lit
        if on:
            for dx, dy in ((-10, -10), (66, -10), (-10, 34), (66, 34), (28, -14), (28, 38)):
                cx, cy = bx + 28, y + 12
                b.append(line(cx + (dx - 28) * 0.62, cy + (dy - 12) * 0.62, cx + (dx - 28) * 0.84,
                              cy + (dy - 12) * 0.84, "ray", 2))
        b.append('<rect class="%s" x="%d" y="%d" width="56" height="24" rx="6" stroke-width="1.5"/>'
                 % ("btnlit" if on else "btn", bx, y))
        b.append(t(bx + 28, y + 16, name, "blablit" if on else "blab", 9, "middle", "600"))


def pickup_leds():
    W, H = 900, 540
    b = [t(24, 34, "The pickup guide: the buttons point the way", size=17, weight="600"),
         t(24, 56, "While you turn a knob that is waiting to pick up, one button blinks. Left to right they read "
                   "like a meter.", "ink2", 13)]
    rows = [((0,), "Record blinks", "the held value is MUCH LOWER than the knob", "turn anticlockwise, a long way"),
            ((1,), "File blinks", "the held value is a little lower", "turn anticlockwise, nearly there"),
            ((3,), "Reset blinks", "the held value is a little higher", "turn clockwise, nearly there"),
            ((4,), "Freeze blinks", "the held value is MUCH HIGHER than the knob", "turn clockwise, a long way"),
            ((0, 1, 3, 4), "All four flash", "picked up: the knob is in control again", "the normal lights come back")]
    for k, (lit, a, c, d) in enumerate(rows):
        y = 84 + k * 88
        b.append('<rect class="panel" x="24" y="%d" width="852" height="76" rx="8"/>' % y)
        b.append(t(44, y + 28, a, "ink", 14, weight="600"))
        b.append(t(44, y + 48, c, "ink2", 12))
        b.append(t(44, y + 65, d, "ink2", 12))
        buttons(500, y + 18, lit, b)
    b.append(t(24, H - 12, "“Much” = more than 15% of the knob's turn. The guide goes away 1 s after you "
                           "stop turning. Source is never used by the guide.", "mute", 12))
    return svg(W, H, "\n".join(b), "The pickup guide on the button LEDs",
               "Record blinks when the held value is much lower than the knob, File when a little lower, Reset "
               "when a little higher, Freeze when much higher. All four flash once when the knob picks up.")


def display_crop():
    from PIL import Image
    im = Image.open(os.path.join(REPO, "docs", "img", "display_tangle.png"))
    im.crop((700, 140, 1024, 240)).save(os.path.join(OUT, "display_pickup.png"), optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (("voct.svg", voct), ("selector.svg", selector), ("pickup.svg", pickup),
                     ("pickup_leds.svg", pickup_leds)):
        with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(fn())
        print("wrote docs/img/why/" + name)
    display_crop()
    print("wrote docs/img/why/display_pickup.png")


if __name__ == "__main__":
    main()
