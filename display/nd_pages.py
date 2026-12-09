# Companion display: the pages (docs/DISPLAY.md 5.4b, the owner's layout). Python 2.7 / 3.
#
# KnobPage  [NICKNAME] badge  name . engine          CS-5-4
#           the eight knobs where they sit on the panel: panel name, meaning (large), value ring, the other layer
#           (small); Source held swaps main and alt. Five buttons along the bottom, lit = filled.
# HelpPage  the instrument's help text, one screenful per page.
# draw() paints everything; update() repaints only what changed (values, LEDs) and returns quickly otherwise.
from __future__ import division

import re

import infofiles

BG = (14, 17, 21)
BAR = (27, 32, 39)
TRACK = (44, 50, 58)
TEXT = (238, 240, 242)
DIM = (128, 136, 146)
FAINT = (88, 95, 104)
MAIN = (62, 196, 255)
ALT = (255, 167, 51)
CV = (120, 230, 120)       # the CV's part of a knob's value (the outer arc)
CV_MIN = 0.015             # a smaller CV part is noise: no arc
EDGE = (66, 74, 84)
LIT = (46, 74, 98)         # a lit button: a soft blue-grey, so a clock on Reset doesn't strobe the screen
LIT_EDGE = (62, 196, 255)
W, H = 1024, 600
HEADER = 58
RING = 36
# (knob, ring centre x, ring centre y, label width): the panel's arrangement, three columns
KNOBS = [("speed", 430, 108, 230),
         ("start", 52, 190, 220), ("size", 770, 190, 190),
         ("density", 52, 300, 220), ("pitch", 430, 300, 230), ("overlap", 770, 300, 190),
         ("blend", 240, 410, 220), ("window", 600, 410, 300)]
BUTTONS = ("record", "file", "source", "reset", "freeze")
BTN_TOP = 492
NOT_USED = u"(not used)"


def value_text(knob, v, layer):
    if v is None:
        return u"\u2013"
    if layer == "alt":
        return u"%d" % int(round(v * (32 if knob == "speed" else 100)))   # alt Speed = input gain 0..32
    if knob == "pitch":
        st = int(round((v - 0.6) * 60))                                     # 5 octaves over 0..1, click 0.6
        return u"%+d" % st if st else u"0"
    if knob == "speed":
        return u"%+d" % int(round((v - 0.5) * 200))
    return u"%d" % int(round(v * 100))


class Info(object):
    """What the pages show about the running instrument (from its map file, or generic)."""

    def __init__(self, bank, instr, mp=None, help_text=None, pos=""):
        self.bank, self.instr, self.pos = bank, instr, pos
        self.known = mp is not None        # a map file: a control it doesn't list is one the instrument doesn't use
        self.map = mp or {"main": {}, "alt": {}, "extra_main": {}, "extra_alt": {}}
        self.nick = self.map.get("nickname") or infofiles.key_of(instr or u"").upper().replace(u"_", u" ")
        self.name = self.map.get("name") or instr or u""
        self.engine = self.map.get("engine") or u""
        self.help = help_text

    def label(self, layer, control):
        lab = self.map[layer].get(control, (u"", u""))[0]
        if lab.lower() in (u"not used", u"(not used)"):
            return NOT_USED
        if not lab and self.known and control in [k for k, _, _, _ in KNOBS]:
            return NOT_USED                  # the guide lists every knob the instrument uses (cauldron: two alts)
        return lab

    def button(self, layer, b, inst):
        lab = self.map[layer].get(b, (u"", u""))[0]
        if not lab and layer == "alt":
            lab = self.map["main"].get(b, (u"", u""))[0]
        # an instrument that reports a state names it: /display/file 2 + file.values -> the third value
        v = inst.get(b) if inst else None
        if v is not None:
            values = self.map["extra_main"].get(b + ".values")
            if values and isinstance(v, (int, float)):
                names = [n.strip() for n in values.split(u",")]
                i = int(v)
                if 0 <= i < len(names):
                    return u"%s: %s" % (lab, names[i]) if lab else names[i]
            elif not isinstance(v, (int, float)):
                return u"%s: %s" % (lab, v) if lab else v
        return lab

    def note(self, layer, b):
        if layer == "alt" and b in self.map["alt"]:
            return u""
        return self.map["extra_main"].get(b + ".note", u"")


class KnobPage(object):
    def __init__(self, canvas):
        self.c = canvas
        self.shown = {}            # knob -> what its ring shows now (to skip unchanged ones)
        self.shown_small = {}
        self.small_at = {}         # knob -> where its small number goes (x, y, colour), None = no other label
        self.shown_leds = {}
        self.live = False          # set by the App before drawing

    def colours(self, layer):
        return (ALT, MAIN) if layer == "alt" else (MAIN, ALT)

    def header(self, info, layer, live, engine_state="running"):
        c = self.c
        c.fill(0, 0, W, HEADER, BAR)
        title = u"[%s]" % info.nick
        font = "bold36"
        for f in ("bold36", "bold32", "bold28", "bold24"):         # a long nickname shrinks to fit
            font = f
            if c.width(f, title) <= 430:
                break
        th = c.fonts[font].h
        x = 18 + c.text(font, title, 18, (HEADER - th) // 2, TEXT, BAR) + 16
        colour = ALT if layer == "alt" else MAIN
        badge = u"ALT  (Source held)" if layer == "alt" else u"MAIN"
        bw = c.width("bold17", badge) + 20
        c.fill(x, 17, bw, 26, colour)
        c.text("bold17", badge, x + 10, 19, BG, colour)
        sub = info.name + (u"  \u00b7  " + info.engine if info.engine else u"")
        if engine_state == "loading":
            sub += u"  \u00b7  loading\u2026"
        elif engine_state == "failed":
            sub += u"  \u00b7  FAILED (see neb_log.txt)"
        elif not live:
            sub += u"  \u00b7  labels only"
        c.fill(x + bw + 10, 14, 560 - bw, 30, BAR)
        c.text("reg17", sub, x + bw + 18, 20, ALT if engine_state == "failed" else DIM, BAR)
        if info.pos:
            pw = c.width("bold32", info.pos)
            c.text("bold32", info.pos, W - 18 - pw, (HEADER - c.fonts["bold32"].h) // 2, TEXT, BAR)

    def draw(self, info, state):
        c = self.c
        layer = "alt" if state.layer == "alt" else "main"
        c.fill(0, 0, W, H, BG)
        self.header(info, layer, self.live, state.engine_state)
        self.shown = {}
        self.shown_small = {}
        for knob, cx, cy, lw in KNOBS:
            self.knob_text(info, layer, knob, cx, cy, lw, state)
            self.knob_ring(info, layer, knob, cx, cy, state, force=True)
        self.shown_leds = {}
        self.buttons(info, layer, state, force=True)

    def update(self, info, state, changes):
        layer = "alt" if state.layer == "alt" else "main"
        if "values" in changes:
            for knob, cx, cy, lw in KNOBS:
                self.knob_ring(info, layer, knob, cx, cy, state)
                self.knob_small(info, layer, knob, state)
        if "leds" in changes or "inst" in changes:
            self.buttons(info, layer, state, force="inst" in changes)

    # ---- one knob
    def values(self, layer, knob, state):
        """(value, knob position, the other layer's value). A knob waiting for pickup shows the value it holds
        (firmware uf2_8 sends that for alt knobs, as the LED guide reckons it) with the ball at the knob."""
        big = state.alt.get(knob) if layer == "alt" else state.main.get(knob)
        small = state.main.get(knob) if layer == "alt" else state.alt.get(knob)
        return (big[0] if big else None), (big[1] if big else None), (small[0] if small else None)

    def cv_part(self, knob, layer, state):
        """(from, to) of the CV's part of a main knob's value, or None (no CV, or the alt layer: alt knobs take no CV).
        Pitch and Speed: from the encoder's own part to the value. The pots: the value minus the CV, so a knob
        waiting for pickup measures from its held value, not from where the pot is."""
        if layer != "main":
            return None
        m = state.main.get(knob)
        if not m:
            return None
        eff, pot, cv = m
        if knob in ("pitch", "speed"):
            base = pot                     # the encoder's own part
        elif abs(cv) < CV_MIN:
            return None                    # the firmware reads no CV on this jack: no arc, whatever the knob does
        elif state.wait["main"].get(knob) or state.held == knob:
            base = eff - cv                # held: the CV adds to the held value, not to where the knob is
        else:
            base = pot                     # the CV adds to the knob (measured from it, right even when clipped)
        base = max(0.0, min(1.0, base))
        top = max(0.0, min(1.0, eff))
        if abs(top - base) < CV_MIN:
            return None
        return base, top

    def knob_ring(self, info, layer, knob, cx, cy, state, force=False):
        """The ring and its number; the CV arc around it; the caption above the label when the pickup state changes."""
        c = self.c
        v, pot, _ = self.values(layer, knob, state)
        lab = info.label(layer, knob)
        colour = self.colours(layer)[0] if lab != NOT_USED else FAINT
        # waiting for pickup: the ball at the knob itself (also for an alt knob, whose value isn't shown yet)
        waiting = state.wait[layer].get(knob) and knob not in ("pitch", "speed")
        held = bool(waiting or state.held == knob) and pot is not None and             (v is None or abs(pot - v) > 0.01)
        cv = self.cv_part(knob, layer, state)
        cvq = None if cv is None else (int(round(cv[0] * 100)), int(round(cv[1] * 100)))
        key = (None if v is None else int(round(v * 100)), colour, int(round(pot * 100)) if held else None, cvq)
        old = self.shown.get(knob)
        if not force and old == key:
            return
        self.shown[knob] = key
        bipolar = knob == "speed" and layer == "main"
        tile = c.ring_with_text(v, colour, TRACK, BG, "bold19", value_text(knob, v, layer), TEXT, RING, 7, bipolar)
        size = tile.shape[0]
        c.blit(tile, cx - size // 2, cy - size // 2)
        if cv is not None or force or (old is not None and old[3] is not None):
            band, mask = c.band_tile(cv[0] if cv else None, cv[1] if cv else None, CV, BG, RING + 10, 4)
            size = band.shape[0]
            c.blit_masked(band, mask, cx - size // 2, cy - size // 2)
        if cv is not None:                                     # a tick where the knob itself is
            x, y = c.on_ring(cx, cy, RING + 10, cv[0])
            d = c.dot_tile(TEXT, TEXT, BG, 3)
            c.blit(d, x - d.shape[1] // 2, y - d.shape[0] // 2)
        if held:
            x, y = c.on_ring(cx, cy, RING, pot)
            d = c.dot_tile(BG, TEXT, BG)
            c.blit(d, x - d.shape[1] // 2, y - d.shape[0] // 2)
        was_held = old is not None and old[2] is not None
        if force or held != was_held:
            cap = knob.upper() + (u"   turn to pick up \u25c2" if held else u"")
            c.fill(cx + RING + 18, cy - 42, 260, 18, BG)
            c.text("reg14", cap, cx + RING + 18, cy - 42, TEXT if held else DIM, BG)

    def knob_text(self, info, layer, knob, cx, cy, lw, state):
        """Label (large) and the other layer's label (small): drawn once per page; numbers by knob_small."""
        c = self.c
        lab = info.label(layer, knob) or knob
        lines = c.fonts["bold22"].fit(lab, lw, 2)
        y = cy - 22
        for ln in lines:
            c.text("bold22", ln, cx + RING + 18, y, FAINT if lab == NOT_USED else TEXT, BG)
            y += 25
        y = max(y + 2, cy + 20)
        x = cx + RING + 18
        other = "main" if layer == "alt" else "alt"
        slab = info.label(other, knob)
        if slab == NOT_USED:
            c.text("reg15", other + u" not used", x, y, FAINT, BG)
            self.small_at[knob] = None
        elif slab:
            col = self.colours(layer)[1]
            x += c.text("reg15", u"%s %s \u00b7 " % (other, c.fonts["reg15"].fit(slab, lw - 60, 1)[0]), x, y, col, BG)
            self.small_at[knob] = (x, y, col)
        else:
            c.text("reg15", other + u" \u2014", x, y, FAINT, BG)
            self.small_at[knob] = None
        self.knob_small(info, layer, knob, state)

    def knob_small(self, info, layer, knob, state):
        """The other layer's number, small (the only part of the small line that changes)."""
        at = self.small_at.get(knob)
        if at is None:
            return
        other = "main" if layer == "alt" else "alt"
        _, _, sv = self.values(layer, knob, state)
        vt = value_text(knob, sv, other)
        if self.shown_small.get(knob) == vt:
            return
        self.shown_small[knob] = vt
        x, y, col = at
        self.c.fill(x, y, 44, 19, BG)
        self.c.text("reg15", vt, x, y, col, BG)

    # ---- buttons
    def buttons(self, info, layer, state, force=False):
        c = self.c
        bw = (W - 18 * 2 - 12 * 4) // 5
        for i, b in enumerate(BUTTONS):
            on = state.leds.get(b, 0) >= 0.5
            if not force and self.shown_leds.get(b) == on:
                continue
            self.shown_leds[b] = on
            x0 = 18 + i * (bw + 12)
            lab = info.button(layer, b, state.inst)
            note = info.note(layer, b)
            face = LIT if on else BAR
            c.fill(x0, BTN_TOP, bw, H - 14 - BTN_TOP, LIT_EDGE if on else EDGE)
            c.fill(x0 + 2, BTN_TOP + 2, bw - 4, H - 18 - BTN_TOP, face)
            c.text("reg14", b.upper(), x0 + 12, BTN_TOP + 7, LIT_EDGE if on else DIM, face)
            # a long single word (WOW&FLUTTER) steps down a size or two before it is cut short
            bf = "bold21"
            for bf in ("bold21", "bold19", "bold17"):
                if all(c.width(bf, w) <= bw - 24 for w in (lab or u"\u2014").split()):
                    break
            lines = c.fonts[bf].fit(lab or u"\u2014", bw - 24, 1 if note else 2)
            y = BTN_TOP + 28 if (len(lines) == 2 or note) else BTN_TOP + 38
            for ln in lines:
                c.text(bf, ln, x0 + 12, y, TEXT if lab else FAINT, face)
                y += 25
            if note:
                c.text("reg15", c.fonts["reg15"].fit(note, bw - 24, 1)[0], x0 + 12, y + 2, DIM, face)


class HelpPage(object):
    LINES = 25

    def __init__(self, canvas):
        self.c = canvas
        self.live = False

    def pages(self, info):
        if not info.help:
            return 1
        n = len(info.help.split(u"\n"))
        return max(1, -(-n // self.LINES))

    def draw(self, info, state, page=0):
        c = self.c
        c.fill(0, 0, W, H, BG)
        KnobPage(c).header(info, "main", self.live)
        total = self.pages(info)
        tag = u"HELP %d/%d" % (page + 1, total)
        c.text("bold17", tag, W - 18 - c.width("bold17", tag), HEADER + 8, DIM, BG)
        if not info.help:
            c.text("bold22", u"No help file for this instrument.", 40, 120, DIM, BG)
            c.text("reg17", u"Help files are made from the guides by tools/nebinfo.py (display/info/).", 40, 160,
                   FAINT, BG)
            return
        lines = info.help.split(u"\n")[page * self.LINES:(page + 1) * self.LINES]
        y = HEADER + 10
        for ln in lines:
            if ln.strip():
                c.text("mono16", ln.rstrip()[:110], 24, y, TEXT, BG)
            y += 21


def warm_list():
    """Every ring tile the knob page can need, to make while idle (so a turning knob never waits for one)."""
    out = []
    for q in range(0, 101):
        v = q / 100.0
        out.append((v, MAIN, False))
        out.append((v, ALT, False))
        out.append((v, MAIN, True))
        out.append((v, FAINT, False))
    return out


# ------------------------------------------------------------------------------------------------ the selector
# The Pitch lights' page colours (firmware instrpager.pageLight): white orange yellow blue green purple, then the same
# six blinking slowly (pages 7-12), then blinking fast (13 on).
PAGE_COLOURS = [(236, 236, 236), (255, 146, 30), (255, 214, 0), (60, 120, 255), (46, 200, 80), (160, 80, 255)]
BANK_TITLES = {"user": u"Csound  \u00b7  user bank", "factory": u"Qu-Bit factory", "puredata": u"Pure Data",
               "supercollider": u"SuperCollider"}
ROW_H = 46


def page_light(page):
    blink = [u"", u"blinking slowly", u"blinking fast"][min(page // 6, 2)]
    return PAGE_COLOURS[page % 6], blink


class SelectorPage(object):
    """While the selector is open (Speed held): the bank's instruments by page, in the Pitch lights' colours, the
    current page's five across the bottom where the five buttons are that load them. Running = filled."""

    def __init__(self, canvas, nickname, tagline=None):
        self.c = canvas
        self.nickname = nickname          # name -> NICKNAME (from the map files)
        self.tagline = tagline or (lambda name: u"")     # name -> one short line (the manual index)

    def draw(self, select, code):
        c = self.c
        bank, page, running, names = select
        c.fill(0, 0, W, H, BG)
        c.fill(0, 0, W, HEADER, BAR)
        bw = c.width("bold17", u"SELECT") + 20
        c.fill(18, 17, bw, 26, TEXT)
        c.text("bold17", u"SELECT", 28, 19, BG, TEXT)
        c.text("bold28", BANK_TITLES.get(bank, bank), 18 + bw + 16, 11, TEXT, BAR)
        pages = max(1, -(-len(names) // 5))
        colour, blink = page_light(page)
        tag = u"page %d of %d" % (page + 1, pages)
        tw = c.width("bold24", tag)
        c.text("bold24", tag, W - 18 - tw, 15, TEXT, BAR)
        c.fill(W - 18 - tw - 34, 19, 22, 22, colour)
        if not names:
            c.text("bold22", u"No instruments in this bank.", 40, 120, DIM, BG)
            return
        # the page rows: a window of up to 8 rows around the current page
        first = max(0, min(page - 3, pages - 8))
        y = HEADER + 10
        colw = (W - 70) // 5
        for p in range(first, min(pages, first + 8)):
            col, bl = page_light(p)
            cur = p == page
            if cur:
                c.fill(10, y - 3, W - 20, ROW_H - 4, BAR)
            c.fill(18, y + 6, 18, 18, col)
            if bl:
                c.fill(18, y + 6 + 8, 18, 2, BG)          # a gap marks a blinking page light
            for i in range(5):
                n = p * 5 + i
                if n >= len(names):
                    break
                nick = self.nickname(names[n])
                x = 52 + i * colw
                font = "bold19" if cur else "reg17"
                fg = TEXT if cur else DIM
                if n == running:
                    fg = MAIN
                    nick = u"\u25b8 " + nick
                c.text(font, c.fonts[font].fit(nick, colw - 10, 1)[0], x, y + 4, fg, BAR if cur else BG)
            y += ROW_H
        # the five buttons: the current page, each with its one-line description above it
        bwid = (W - 18 * 2 - 12 * 4) // 5
        for i, b in enumerate(BUTTONS):
            n = page * 5 + i
            x0 = 18 + i * (bwid + 12)
            if n < len(names):
                tag = self.tagline(names[n])
                if tag:
                    for j, ln in enumerate(c.fonts["reg14"].fit(tag, bwid - 6, 3)):
                        c.text("reg14", ln, x0 + 3, BTN_TOP - 50 + j * 15, MAIN if n == running else DIM, BG)
            on = n == running
            face = LIT if on else BAR
            c.fill(x0, BTN_TOP, bwid, H - 14 - BTN_TOP, LIT_EDGE if on else EDGE)
            c.fill(x0 + 2, BTN_TOP + 2, bwid - 4, H - 18 - BTN_TOP, face)
            c.text("reg14", b.upper(), x0 + 12, BTN_TOP + 7, LIT_EDGE if on else DIM, face)
            if n < len(names):
                c.text("bold21", c.fonts["bold21"].fit(self.nickname(names[n]), bwid - 24, 1)[0], x0 + 12,
                       BTN_TOP + 28, TEXT, face)
                c.text("reg15", c.fonts["reg15"].fit(names[n], bwid - 24, 1)[0], x0 + 12, BTN_TOP + 56,
                       DIM, face)
            else:
                c.text("bold21", u"\u2014", x0 + 12, BTN_TOP + 38, FAINT, face)


# ------------------------------------------------------------------------------------------------ the quick reference
# Hold Source still for 2 s (turn nothing): one card, never more than one screen. The full guide stays in the manual.
MODULE_COMBOS = [(u"Hold Source 2 s", u"this card (let go of Source to return)"),
                 (u"Source + Pitch click", u"every alt setting back to its default"),
                 (u"Source + Speed click", u"input gain back to 0 dB"),
                 (u"Hold Speed 1.5 s", u"choose an instrument")]


def holds(info):
    """The instrument's own holds and Source combos, from its map file: [(key, text)].
    Holds: the parts of a button's description that mention holding it ("held 1 s = back to Classic").
    Combos: every alt-layer button meaning ("Source + Record": CLEAR ...)."""
    out = []
    for b in BUTTONS:
        lab, desc = info.map["main"].get(b, (u"", u""))
        for seg in re.split(u" / |; |[.] ", desc):
            low = seg.lower().strip()
            if "held" in low or low.startswith("hold "):
                out.append((b.capitalize(), seg.strip().rstrip(".")))
    for b in BUTTONS:
        lab, desc = info.map["alt"].get(b, (u"", u""))
        if lab:
            text = lab
            if desc and desc.lower() != lab.lower():
                text = desc if desc.lower().startswith(lab.lower()) else lab + u": " + desc
            out.append((u"Source + " + b.capitalize(), text))
    return out


class QuickRefPage(object):
    def __init__(self, canvas):
        self.c = canvas
        self.live = False

    def draw(self, info, state):
        c = self.c
        c.fill(0, 0, W, H, BG)
        c.fill(0, 0, W, HEADER, BAR)
        title = u"[%s]" % info.nick
        font = "bold36"
        for f in ("bold36", "bold32", "bold28", "bold24"):
            font = f
            if c.width(f, title) <= 380:
                break
        x = 18 + c.text(font, title, 18, (HEADER - c.fonts[font].h) // 2, TEXT, BAR) + 16
        badge = u"QUICK REFERENCE"
        bw = c.width("bold17", badge) + 20
        c.fill(x, 17, bw, 26, TEXT)
        c.text("bold17", badge, x + 10, 19, BG, TEXT)
        sub = info.name + (u"  \u00b7  " + info.engine if info.engine else u"")
        c.text("reg17", c.fonts["reg17"].fit(sub, 330, 1)[0], x + bw + 18, 20, DIM, BAR)
        if info.pos:
            pw = c.width("bold32", info.pos)
            c.text("bold32", info.pos, W - 18 - pw, (HEADER - c.fonts["bold32"].h) // 2, TEXT, BAR)
        y = HEADER + 12
        about = info.map.get("about", u"")
        if about:
            for ln in c.fonts["reg17"].fit(about, W - 36, 2):
                c.text("reg17", ln, 18, y, DIM, BG)
                y += 22
            y += 6
        c.text("bold17", u"BUTTONS", 18, y, MAIN, BG)
        y += 24
        for b in BUTTONS:
            lab, desc = info.map["main"].get(b, (u"", u""))
            c.text("reg14", b.upper(), 18, y + 2, DIM, BG)
            c.text("bold19", c.fonts["bold19"].fit(lab or u"\u2014", 150, 1)[0], 96, y - 2, TEXT if lab else FAINT, BG)
            lines = c.fonts["reg15"].fit(desc, W - 260 - 18, 2) if desc else [u""]
            for i, ln in enumerate(lines):
                c.text("reg15", ln, 260, y + i * 19, TEXT, BG)
            y += max(40, 19 * len(lines) + 6)
        y += 4
        c.text("bold17", u"HOLDS, COMBOS AND RESETS", 18, y, ALT, BG)
        y += 24
        items = holds(info) + MODULE_COMBOS
        bottom = H - 30
        for n, (key, text) in enumerate(items):
            if y + 24 > bottom:
                c.text("reg15", u"\u2026 %d more in the guide" % (len(items) - n), 18, y, FAINT, BG)
                break
            c.text("bold17", c.fonts["bold17"].fit(key, 232, 1)[0], 18, y, TEXT, BG)
            c.text("reg15", c.fonts["reg15"].fit(text, W - 260 - 18, 1)[0], 260, y + 1, TEXT, BG)
            y += 25
        c.text("reg14", u"Let go of Source to return  \u00b7  the full guide is in the manual", 18, H - 24, FAINT, BG)
