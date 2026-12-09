# Companion display: drawing. Python 2.7 / 3, numpy 1.14.
#
# Everything is drawn into a 1024x600 RGB565 back buffer from tiles made once and cached: text (font alpha blended
# onto a flat background colour), value rings (anti-aliased, one per value and colour), dots. The background is
# one flat colour per area, so tiles are opaque and drawing is a plain copy. Changed rectangles are collected and
# sent to the screen by present().
from __future__ import division

import math

import numpy as np

W, H = 1024, 600
STEPS = 100            # ring resolution: one tile per whole percent


def rgb565(c):
    r, g, b = c
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def blend(alpha, fg, bg):
    """alpha (uint8 array) -> RGB565 tile: fg over a flat bg."""
    a = alpha.astype(np.float32) / 255.0
    ch = []
    for f, b in zip(fg, bg):
        ch.append((b + (f - b) * a).astype(np.uint16))
    r, g, b = ch
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


class Canvas(object):
    def __init__(self, fonts):
        self.fonts = fonts
        self.back = np.zeros((H, W), dtype=np.uint16)
        self.dirty = []
        self.cache = {}
        self.grids = {}
        self.arcs = {}             # CV arcs (bounded)
        self.bands = {}

    # ---- basic
    def fill(self, x, y, w, h, colour):
        x, y, w, h = int(x), int(y), int(w), int(h)
        self.back[max(0, y):min(H, y + h), max(0, x):min(W, x + w)] = rgb565(colour)
        self.mark(x, y, w, h)

    def blit(self, tile, x, y):
        x, y = int(x), int(y)
        th, tw = tile.shape
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + tw), min(H, y + th)
        if x1 <= x0 or y1 <= y0:
            return
        self.back[y0:y1, x0:x1] = tile[y0 - y:y1 - y, x0 - x:x1 - x]
        self.mark(x0, y0, x1 - x0, y1 - y0)

    def blit_masked(self, tile, mask, x, y):
        """Copy only the pixels where mask is True (a ring band over a square tile that overlaps it)."""
        x, y = int(x), int(y)
        th, tw = tile.shape
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + tw), min(H, y + th)
        if x1 <= x0 or y1 <= y0:
            return
        np.copyto(self.back[y0:y1, x0:x1], tile[y0 - y:y1 - y, x0 - x:x1 - x], where=mask[y0 - y:y1 - y, x0 - x:x1 - x])
        self.mark(x0, y0, x1 - x0, y1 - y0)

    def mark(self, x, y, w, h):
        self.dirty.append((max(0, int(x)), max(0, int(y)), int(w), int(h)))

    def present(self, fb):
        if not self.dirty:
            return 0
        rects = self.dirty
        self.dirty = []
        if len(rects) > 80:                                  # very many small changes: one bounding box
            x0 = min(r[0] for r in rects)
            y0 = min(r[1] for r in rects)
            x1 = max(r[0] + r[2] for r in rects)
            y1 = max(r[1] + r[3] for r in rects)
            rects = [(x0, y0, x1 - x0, y1 - y0)]
        for x, y, w, h in rects:
            w, h = min(w, W - x), min(h, H - y)
            if w > 0 and h > 0:
                fb.present(self.back, x, y, w, h)
        return len(rects)

    # ---- text
    def text_tile(self, font, text, fg, bg):
        key = ("t", font, text, fg, bg)
        t = self.cache.get(key)
        if t is None:
            t = blend(self.fonts[font].render(text), fg, bg)
            self.cache[key] = t
        return t

    def text(self, font, text, x, y, fg, bg):
        t = self.text_tile(font, text, fg, bg)
        self.blit(t, x, y)
        return t.shape[1]

    def width(self, font, text):
        return self.fonts[font].width(text)

    # ---- rings
    def _grid(self, radius):
        g = self.grids.get(radius)
        if g is None:
            size = 2 * radius + 12
            c = (size - 1) / 2.0
            yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
            r = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
            ang = (np.degrees(np.arctan2(yy - c, xx - c)) - 135.0) % 360.0   # 0 at 7:30, clockwise
            g = (r, ang, size)
            self.grids[radius] = g
        return g

    def ring_tile(self, value, colour, track, bg, radius=36, width=7, bipolar=False):
        """value 0..1 (None = empty track). The 270-degree sweep starts at 7:30; bipolar fills from 12 o'clock."""
        q = None if value is None else int(round(max(0.0, min(1.0, value)) * STEPS))
        key = ("r", q, colour, track, bg, radius, width, bipolar)
        t = self.cache.get(key)
        if t is not None:
            return t
        r, ang, size = self._grid(radius)
        cov = np.clip(width / 2.0 + 0.5 - np.abs(r - radius), 0.0, 1.0)
        on_track = ang <= 270.0
        if q is None:
            lit = np.zeros(ang.shape, dtype=bool)
        elif bipolar:
            a = 135.0 + (q / float(STEPS) - 0.5) * 270.0
            lo, hi = min(135.0, a), max(135.0, a)
            lit = (ang >= lo) & (ang <= hi + 0.5)
        else:
            lit = ang <= 270.0 * q / float(STEPS)
        out = []
        for i in range(3):
            fgc = np.where(lit, colour[i], track[i]).astype(np.float32)
            v = bg[i] + (fgc - bg[i]) * (cov * on_track)
            out.append(v.astype(np.uint16))
        rr, gg, bb = out
        t = ((rr >> 3) << 11) | ((gg >> 2) << 5) | (bb >> 3)
        self.cache[key] = t
        return t

    def ring_with_text(self, value, colour, track, bg, font, text, fg, radius=36, width=7, bipolar=False):
        """A ring with its number in the middle, as one cached tile (one copy per change)."""
        q = None if value is None else int(round(max(0.0, min(1.0, value)) * STEPS))
        key = ("rt", q, colour, bg, font, text, bipolar)
        t = self.cache.get(key)
        if t is None:
            t = self.ring_tile(value, colour, track, bg, radius, width, bipolar).copy()
            n = self.text_tile(font, text, fg, bg)
            th, tw = n.shape
            size = t.shape[0]
            y0, x0 = (size - th) // 2, (size - tw) // 2
            t[y0:y0 + th, x0:x0 + tw] = n
            self.cache[key] = t
        return t

    def band_tile(self, lo, hi, colour, bg, radius=46, width=4):
        """(tile, mask): a thin arc on the ring's 270-degree sweep from value lo to hi (0..1; None = empty band), for the CV's part.
        One array operation on a precomputed angle map; tiles kept in a bounded cache (a moving LFO makes many)."""
        key = ("b", None if lo is None else int(round(lo * STEPS)), None if hi is None else int(round(hi * STEPS)),
               colour, bg, radius, width)
        t = self.arcs.get(key)
        if t is not None:
            return t
        g = self.bands.get((colour, bg, radius, width))
        if g is None:
            r, ang, size = self._grid(radius)
            cov = np.clip(width / 2.0 + 0.5 - np.abs(r - radius), 0.0, 1.0) * (ang <= 270.0)
            idx = np.where(cov > 0, np.round(ang / 270.0 * STEPS), -1).astype(np.int16)
            lit = blend((cov * 255).astype(np.uint8), colour, bg)
            # the mask is wider than the arc: drawing an empty band also clears the knob dot that sat on it
            clear = (np.abs(r - radius) <= width / 2.0 + 5) & (r > radius - 6)
            g = (idx, lit, np.uint16(rgb565(bg)), clear)
            self.bands[(colour, bg, radius, width)] = g
        idx, lit, blank, mask = g
        if lo is None or hi is None:
            t = np.zeros(idx.shape, dtype=np.uint16) + blank
        else:
            a, b = sorted((int(round(lo * STEPS)), int(round(hi * STEPS))))
            t = np.where((idx >= a) & (idx <= b), lit, blank).astype(np.uint16)
        if len(self.arcs) > 600:
            self.arcs.clear()
        t = (t, mask)
        self.arcs[key] = t
        return t

    def dot_tile(self, colour, ring_colour, bg, r=6):
        key = ("d", colour, ring_colour, bg, r)
        t = self.cache.get(key)
        if t is None:
            size = 2 * r + 3
            c = (size - 1) / 2.0
            yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
            d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
            edge = np.clip(r + 0.5 - d, 0, 1)
            inner = np.clip(r - 2 + 0.5 - d, 0, 1)
            out = []
            for i in range(3):
                v = bg[i] + (ring_colour[i] - bg[i]) * edge
                v = v + (colour[i] - v) * inner
                out.append(v.astype(np.uint16))
            rr, gg, bb = out
            t = ((rr >> 3) << 11) | ((gg >> 2) << 5) | (bb >> 3)
            self.cache[key] = t
        return t

    @staticmethod
    def on_ring(cx, cy, radius, value):
        a = math.radians(135.0 + 270.0 * max(0.0, min(1.0, value)))
        return cx + radius * math.cos(a), cy + radius * math.sin(a)
