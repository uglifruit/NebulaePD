# Companion display: the screen. Python 2.7 (module) and 3 (PC tests), standard library + numpy 1.14.
#
# LinuxFB  the module's legacy firmware framebuffer /dev/fb0: switches HDMI back on (sys_opt.sh turns it off at
#          boot), asks for a 1024x600 16-bit mode (the GPU scales it to whatever the screen is), mmaps it, and puts
#          tty1 into graphics mode so the console stops drawing over it. Restores text mode on close.
# ArrayFB  the same interface on a numpy array (PC tests, any size).
# Both take RGB565 rectangles from a 1024x600 back buffer: present(back, x, y, w, h). If the real mode isn't
# 1024x600 (the request refused) the rectangle is scaled (nearest neighbour); 32-bit modes are converted.
from __future__ import division, print_function

import os
import struct
import subprocess

import numpy as np

W, H = 1024, 600
FBIOGET_VSCREENINFO = 0x4600
FBIOPUT_VSCREENINFO = 0x4601
FBIOGET_FSCREENINFO = 0x4602
KDSETMODE = 0x4B3A
KD_TEXT, KD_GRAPHICS = 0, 1
VINFO = "40I"                      # struct fb_var_screeninfo: 40 x u32
FINFO = "@16sLIIIIHHHILIIHHH"      # struct fb_fix_screeninfo (native alignment: 68 bytes on 32-bit ARM)
TVSERVICE = "/opt/vc/bin/tvservice"


def run(cmd):
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.communicate()[0]
        return p.returncode, out.decode("ascii", "replace").strip()
    except Exception as e:
        return -1, str(e)


class Scaled(object):
    """present() for a target of another size: each target pixel takes the nearest back-buffer pixel."""

    def __init__(self, tw, th):
        self.tw, self.th = tw, th
        self.ix = np.minimum((np.arange(tw) * W) // tw, W - 1)
        self.iy = np.minimum((np.arange(th) * H) // th, H - 1)

    def target_rect(self, x, y, w, h):
        x0 = (x * self.tw) // W
        y0 = (y * self.th) // H
        x1 = min(self.tw, -(-(x + w) * self.tw // W))
        y1 = min(self.th, -(-(y + h) * self.th // H))
        return x0, y0, x1, y1


def to32(px):
    px = px.astype(np.uint32)
    r = ((px >> 11) & 31) * 255 // 31
    g = ((px >> 5) & 63) * 255 // 63
    b = (px & 31) * 255 // 31
    return (r << 16) | (g << 8) | b


class ArrayFB(object):
    def __init__(self, width=W, height=H, bpp=16):
        self.width, self.height, self.bpp = width, height, bpp
        self.pixels = np.zeros((height, width), dtype=np.uint16 if bpp == 16 else np.uint32)
        self.scale = None if (width, height) == (W, H) else Scaled(width, height)
        self.log = []

    def present(self, back, x, y, w, h):
        if self.scale is None:
            src = back[y:y + h, x:x + w]
            self.pixels[y:y + h, x:x + w] = src if self.bpp == 16 else to32(src)
            return
        s = self.scale
        x0, y0, x1, y1 = s.target_rect(x, y, w, h)
        if x1 <= x0 or y1 <= y0:
            return
        src = back[s.iy[y0:y1]][:, s.ix[x0:x1]]
        self.pixels[y0:y1, x0:x1] = src if self.bpp == 16 else to32(src)

    def close(self):
        pass


class LinuxFB(ArrayFB):
    def __init__(self, dev="/dev/fb0", tty="/dev/tty1", log=print):
        import fcntl
        import mmap
        self.fcntl = fcntl
        self.log = log
        self.tty = None
        woke = self.hdmi_on()
        self.fd = os.open(dev, os.O_RDWR)
        vinfo = list(struct.unpack(VINFO, fcntl.ioctl(self.fd, FBIOGET_VSCREENINFO, b"\0" * 160)))
        log("fb: was %dx%d %d bpp" % (vinfo[0], vinfo[1], vinfo[6]))
        want = list(vinfo)
        want[0], want[1], want[2], want[3], want[4], want[5], want[6] = W, H, W, H, 0, 0, 16
        want[24] = 0                                      # activate = FB_ACTIVATE_NOW
        # after tvservice -p the framebuffer must be reallocated: change the depth and back (the fbset -depth 8,
        # fbset -depth 16 trick; the card has no fbset)
        for bpp in ((8, 16) if woke else (16,)):
            want[6] = bpp
            try:
                fcntl.ioctl(self.fd, FBIOPUT_VSCREENINFO, struct.pack(VINFO, *want))
            except Exception as e:
                log("fb: %d bpp mode request refused (%s)" % (bpp, e))
        vinfo = struct.unpack(VINFO, fcntl.ioctl(self.fd, FBIOGET_VSCREENINFO, b"\0" * 160))
        finfo = struct.unpack(FINFO, fcntl.ioctl(self.fd, FBIOGET_FSCREENINFO, b"\0" * struct.calcsize(FINFO)))
        self.width, self.height, self.bpp = vinfo[0], vinfo[1], vinfo[6]
        stride = finfo[9]
        if self.width == 0 or self.height == 0 or self.bpp not in (16, 32):
            raise IOError("no usable framebuffer: %dx%d %d bpp" % (self.width, self.height, self.bpp))
        log("fb: now %dx%d %d bpp, stride %d" % (self.width, self.height, self.bpp, stride))
        self.mm = mmap.mmap(self.fd, stride * self.height, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
        dt = np.uint16 if self.bpp == 16 else np.uint32
        per_row = stride // np.dtype(dt).itemsize
        full = np.ndarray((self.height, per_row), dtype=dt, buffer=self.mm)
        self.pixels = full[:, :self.width]
        self.scale = None if (self.width, self.height) == (W, H) else Scaled(self.width, self.height)
        self.pixels[:] = 0
        try:
            self.tty = os.open(tty, os.O_RDWR)
            fcntl.ioctl(self.tty, KDSETMODE, KD_GRAPHICS)
        except Exception as e:
            log("tty: graphics mode not set (%s)" % e)

    def hdmi_on(self):
        """sys_opt.sh turns HDMI off at boot (tvservice -o): turn it back on. True if it was off."""
        code, out = run([TVSERVICE, "-s"])
        self.log("tvservice -s: " + out)
        if code == 0 and ("TV is off" in out or "0x120002" in out):
            code, out = run([TVSERVICE, "-p"])
            self.log("tvservice -p: %s" % out)
            return True
        return False

    def close(self):
        try:
            if self.tty is not None:
                self.fcntl.ioctl(self.tty, KDSETMODE, KD_TEXT)
                os.close(self.tty)
        except Exception:
            pass
