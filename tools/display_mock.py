#!/usr/bin/env python3
"""Mock-up of the companion display's knob page (docs/DISPLAY.md), drawn on the PC from the real map files.

  python tools/display_mock.py tangle --pos CS-5-4 [--alt] [--nick NAME] [--out file.png]

Layout (1024 x 600, the panel's own arrangement):
  top        [NICKNAME] (display/nicknames.txt, else the name)  layer badge          instrument, engine          bank-page-button (CS-5-4)
  middle     the eight knobs where they sit on the panel: panel name, current meaning (large), value ring
             (number inside), the other layer's meaning and value (small). Source held = alt large, main small.
  bottom     the five buttons, left to right, with their current meaning; a lit button is filled.
The values here are made up (--seed). Pitch shows semitones from the click (5 octaves = 0..1, click = 0.6).
Font: DejaVu Sans Condensed (free licence, so the module can carry the same font).
"""
import argparse
import os
import random
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "display"))
import infofiles  # noqa: E402

W, H = 1024, 600
FONTDIR = "C:/Windows/Fonts/"
BG = (14, 17, 21)
BAR = (27, 32, 39)
TRACK = (44, 50, 58)
TEXT = (238, 240, 242)
DIM = (128, 136, 146)
FAINT = (88, 95, 104)
MAIN = (62, 196, 255)     # main-layer colour
ALT = (255, 167, 51)      # alt-layer colour (Source held)
BUTTON_EDGE = (66, 74, 84)

# knob tiles: (control, centre x of the ring, centre y): the panel's arrangement
# (control, ring x, ring y, label width): three columns, so a long label never reaches the next ring
KNOBS = [("speed", 430, 100, 230),
         ("start", 52, 190, 220), ("size", 770, 190, 190),
         ("density", 52, 300, 220), ("pitch", 430, 300, 230), ("overlap", 770, 300, 190),
         ("blend", 240, 410, 220), ("window", 600, 410, 300)]
BUTTONS = ["record", "file", "source", "reset", "freeze"]
RING = 36


def font(name, size):
    return ImageFont.truetype(FONTDIR + name, size)


F_NICK = font("DejaVuSansCondensed-Bold.ttf", 36)
F_POS = font("DejaVuSansCondensed-Bold.ttf", 32)
F_SUB = font("DejaVuSansCondensed.ttf", 17)
F_BADGE = font("DejaVuSansCondensed-Bold.ttf", 17)
F_CAP = font("DejaVuSansCondensed.ttf", 14)
F_LABEL = font("DejaVuSansCondensed-Bold.ttf", 22)
F_VAL = font("DejaVuSansCondensed-Bold.ttf", 19)
F_SMALL = font("DejaVuSansCondensed.ttf", 15)
F_BTN = font("DejaVuSansCondensed-Bold.ttf", 21)


def fit_lines(d, text, f, width, lines):
    """Wrap to at most `lines` lines of `width` px; ellipsis on the last if it doesn't fit."""
    words = text.split()
    out = []
    while words and len(out) < lines:
        line = words.pop(0)
        while words and d.textlength(line + " " + words[0], font=f) <= width:
            line += " " + words.pop(0)
        out.append(line)
    if words or (out and d.textlength(out[-1], font=f) > width):
        last = out[-1]
        while last and d.textlength(last + "…", font=f) > width:
            last = last[:-1]
        out[-1] = last.rstrip() + "…"
    return out


def value_text(control, v, layer="main"):
    if layer == "alt":
        return "%d" % round(v * (32 if control == "speed" else 100))   # alt Speed = input gain, 0..32 (23 = 0 dB)
    if control == "pitch":
        st = round((v - 0.6) * 60)
        return "%+d" % st if st else "0"
    if control == "speed":
        return "%+d" % round((v - 0.5) * 200)
    return "%d" % round(v * 100)


def ring(d, cx, cy, v, colour, bipolar=False, knob=None):
    box = (cx - RING, cy - RING, cx + RING, cy + RING)
    d.arc(box, 135, 405, fill=TRACK, width=7)
    if bipolar:
        a = 270 + (v - 0.5) * 270
        d.arc(box, min(270, a), max(270, a) + 0.1, fill=colour, width=7)
    elif v > 0.002:
        d.arc(box, 135, 135 + 270 * v, fill=colour, width=7)
    if knob is not None:               # the physical knob, while the value waits for it (pickup)
        import math
        a = math.radians(135 + 270 * knob)
        x, y = cx + RING * math.cos(a), cy + RING * math.sin(a)
        d.ellipse((x - 6, y - 6, x + 6, y + 6), outline=TEXT, width=2, fill=BG)


def render(key, nick, pos, alt_held, seed, lit, pickup):
    m = infofiles.read_map(os.path.join(ROOT, "display", "info", key + ".map.txt"))
    rnd = random.Random(seed)
    vals = {c: rnd.random() for c, _, _, _ in KNOBS}
    avals = {c: rnd.random() for c, _, _, _ in KNOBS}
    vals["pitch"], avals["pitch"] = 0.6 + 7 / 60.0, 0.5
    vals["speed"] = 0.62
    big, small = ("alt", "main") if alt_held else ("main", "alt")
    bigvals, smallvals = (avals, vals) if alt_held else (vals, avals)
    colour, other = (ALT, MAIN) if alt_held else (MAIN, ALT)

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # header
    d.rectangle((0, 0, W, 58), fill=BAR)
    title = "[%s]" % nick
    fn = F_NICK
    for size in (36, 32, 28, 24):             # a long nickname shrinks to fit the header
        fn = font("DejaVuSansCondensed-Bold.ttf", size)
        if d.textlength(title, font=fn) <= 430:
            break
    d.text((18, 29 - size * 0.6), title, font=fn, fill=TEXT)
    bx = 18 + d.textlength(title, font=fn) + 16
    badge = "ALT  (Source held)" if alt_held else "MAIN"
    bw = d.textlength(badge, font=F_BADGE) + 20
    d.rounded_rectangle((bx, 17, bx + bw, 43), radius=12, fill=colour)
    d.text((bx + 10, 19), badge, font=F_BADGE, fill=BG)
    sub = "%s  ·  %s" % (m.get("name", key), m.get("engine", ""))
    d.text((bx + bw + 18, 20), sub, font=F_SUB, fill=DIM)
    pw = d.textlength(pos, font=F_POS)
    d.text((W - 18 - pw, 10), pos, font=F_POS, fill=TEXT)

    # knobs
    for c, cx, cy, lw in KNOBS:
        lab, _ = m[big].get(c, ("", ""))
        if not lab:
            lab = "(not used)" if c in m[small] or m[big] else c
        if lab.lower() in ("not used", "(not used)"):
            lab = "(not used)"
        slab = m[small].get(c, ("—", ""))[0]
        held = pickup == c
        ring(d, cx, cy, bigvals[c], colour if lab != "(not used)" else FAINT, bipolar=(c == "speed" and big == "main"),
             knob=(bigvals[c] + 0.28) % 1 if held else None)
        vt = value_text(c, bigvals[c], big)
        tw = d.textlength(vt, font=F_VAL)
        d.text((cx - tw / 2, cy - 12), vt, font=F_VAL, fill=TEXT)
        tx = cx + RING + 14
        d.text((tx, cy - 40), c.upper() + ("   turn to pick up ◂" if held else ""), font=F_CAP,
               fill=TEXT if held else DIM)
        lines = fit_lines(d, lab, F_LABEL, lw, 2)
        y = cy - 22
        for ln in lines:
            d.text((tx, y), ln, font=F_LABEL, fill=TEXT if lab != "(not used)" else FAINT)
            y += 25
        stext = "%s %s · %s" % ("main" if alt_held else "alt", fit_lines(d, slab, F_SMALL, lw - 60, 1)[0],
                                 value_text(c, smallvals[c], small)) if slab != "—" else ("main" if alt_held else "alt") + " —"
        d.text((tx, max(y + 2, cy + 20)), stext, font=F_SMALL, fill=other if slab != "—" else FAINT)

    # buttons: five boxes across the bottom, in panel order
    top = 492
    bw = (W - 18 * 2 - 12 * 4) / 5.0
    for i, b in enumerate(BUTTONS):
        x0 = 18 + i * (bw + 12)
        lab = m[big].get(b, ("", ""))[0] or (m["main"].get(b, ("", ""))[0] if alt_held else "")
        on = b in lit
        d.rounded_rectangle((x0, top, x0 + bw, H - 14), radius=10,
                            fill=TEXT if on else BAR, outline=BUTTON_EDGE, width=2)
        d.text((x0 + 12, top + 7), b.upper(), font=F_CAP, fill=BG if on else DIM)
        note = m["extra_main"].get(b + ".note", "") if not alt_held or b not in m["alt"] else ""
        lines = fit_lines(d, lab or "—", F_BTN, bw - 24, 1 if note else 2)
        y = top + 28 if len(lines) == 2 or note else top + 38
        for ln in lines:
            d.text((x0 + 12, y), ln, font=F_BTN, fill=BG if on else (TEXT if lab else FAINT))
            y += 25
        if note:
            d.text((x0 + 12, y + 2), fit_lines(d, note, F_SMALL, bw - 24, 1)[0], font=F_SMALL,
                   fill=BG if on else DIM)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("key")
    ap.add_argument("--nick")
    ap.add_argument("--pos", default="CS-1-1")
    ap.add_argument("--alt", action="store_true", help="draw it with Source held")
    ap.add_argument("--lit", default="freeze", help="comma list of lit buttons")
    ap.add_argument("--pickup", default="size", help="a knob waiting for pickup ('' = none)")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--out")
    a = ap.parse_args()
    m = infofiles.read_map(os.path.join(ROOT, "display", "info", a.key + ".map.txt"))
    img = render(a.key, a.nick or m.get("nickname") or a.key.upper().replace("_", " "), a.pos, a.alt, a.seed,
                 [x for x in a.lit.split(",") if x], a.pickup)
    out = a.out or os.path.join(ROOT, "docs", "img", "display_%s%s.png" % (a.key, "_alt" if a.alt else ""))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out)
    print(out)


if __name__ == "__main__":
    main()
