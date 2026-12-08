# Companion display: bitmap fonts made by tools/display_fonts.py (display/fonts/<name>.bin + .txt).
# Python 2.7 / 3, numpy 1.14. Text in, an 8-bit alpha strip (height x width) out.
from __future__ import division

import io
import os

import numpy as np


class Font(object):
    def __init__(self, folder, name):
        self.name = name
        with io.open(os.path.join(folder, name + ".txt"), "r", encoding="ascii") as f:
            lines = f.read().split("\n")
        self.h = int(lines[0])
        with open(os.path.join(folder, name + ".bin"), "rb") as f:
            data = f.read()
        self.glyphs = {}
        for ln in lines[1:]:
            if not ln.strip():
                continue
            cp, off, w = [int(v) for v in ln.split()]
            self.glyphs[cp] = np.frombuffer(data, dtype=np.uint8, count=self.h * w, offset=off).reshape(self.h, w)
        self.missing = self.glyphs.get(ord(u"?"))
        self.widths = {}
        self.fits = {}

    def glyph(self, ch):
        return self.glyphs.get(ord(ch), self.missing)

    def width(self, text):
        w = self.widths.get(text)
        if w is None:
            w = sum(self.glyph(c).shape[1] for c in text)
            if len(self.widths) < 5000:
                self.widths[text] = w
        return w

    def render(self, text):
        if not text:
            return np.zeros((self.h, 1), dtype=np.uint8)
        return np.hstack([self.glyph(c) for c in text])

    def fit(self, text, width, lines):
        """Word-wrap to at most `lines` lines of `width` px; an ellipsis ends a last line that doesn't fit."""
        key = (text, width, lines)
        if key in self.fits:
            return self.fits[key]
        words = text.split()
        out = []
        while words and len(out) < lines:
            line = words.pop(0)
            while words and self.width(line + u" " + words[0]) <= width:
                line += u" " + words.pop(0)
            out.append(line)
        if out and (words or self.width(out[-1]) > width):
            last = out[-1]
            while last and self.width(last + u"\u2026") > width:
                last = last[:-1]
            out[-1] = last.rstrip() + u"\u2026"
        out = out or [u""]
        if len(self.fits) < 2000:
            self.fits[key] = out
        return out


def load_all(folder):
    fonts = {}
    for fn in sorted(os.listdir(folder)):
        if fn.endswith(".bin"):
            name = fn[:-4]
            fonts[name] = Font(folder, name)
    return fonts
