#!/usr/bin/env python2
# Nebulae companion display (docs/DISPLAY.md). Python 2.7 on the module (numpy 1.14), 3 for the PC tests.
#
# A separate, lowest-priority process: started with systemd-run (Nice=19, CPUSchedulingPolicy=idle, one core) by
# sc/14_display.scd today, by the firmware later. It never touches the audio or the controls:
#   - it follows the running instrument through bootinstr.txt, and the firmware's status packets when they exist;
#   - it shows the knob page (labels from display/info/<name>.map.txt; live values once the firmware sends them),
#     the selector page while Speed is held, and the quick-reference card when Source is held still for 2 s;
#   - it draws only what changed, from pre-rendered tiles;
#   - it logs to log.txt next to itself (in RAM, /dev/shm/nebdisplay on the module), with its own CPU use every
#     minute.
from __future__ import division, print_function

import io
import os
import select
import signal
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import infofiles     # noqa: E402
import nd_canvas     # noqa: E402
import nd_font       # noqa: E402
import nd_pages      # noqa: E402
import nd_status     # noqa: E402

LOG = os.path.join(HERE, "log.txt")
QUICKREF_HOLD = 2.0          # Source held this long with nothing turned: the quick-reference card


def log(msg):
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200000:
            os.rename(LOG, LOG + ".old")
        with io.open(LOG, "a", encoding="utf-8") as f:
            f.write(u"%s %s\n" % (time.strftime("%H:%M:%S"), msg))
    except Exception:
        pass


class App(object):
    def __init__(self, fb, folder=HERE, running=None, listener=None, dirs=None):
        self.fb = fb
        self.folder = folder
        self.fonts = nd_font.load_all(os.path.join(folder, "fonts"))
        self.canvas = nd_canvas.Canvas(self.fonts)
        self.knobs = nd_pages.KnobPage(self.canvas)
        self.help = nd_pages.HelpPage(self.canvas)
        self.index = infofiles.Index(os.path.join(folder, "info"))
        self.selector = nd_pages.SelectorPage(self.canvas, self.nickname, self.tagline)
        self.quickref = nd_pages.QuickRefPage(self.canvas)
        self.nicks = {}
        self.tags = {}
        self.hold_at = None            # when Source was pressed (the alt layer shown), for the quick reference
        self.hold_ref = {}
        self.hold_touched = False
        self.state = nd_status.State()
        self.running = running if running is not None else nd_status.Running()
        self.listener = listener
        self.dirs = dirs
        self.info = None
        self.page = ("knob", 0)
        self.page_since = 0.0
        self.last_check = -10.0
        self.was_live = False
        self.drawn_once = False
        self.warm = nd_pages.warm_list()

    def load_info(self, bank, instr):
        key = self.index.find(instr or "")
        mp = help_text = None
        if key:
            try:
                mp = infofiles.read_map(self.index.map_path(key))
            except Exception as e:
                log("map %s: %s" % (key, e))
            try:
                help_text = infofiles.read_help(self.index.help_path(key))
            except Exception:
                pass
        if mp is not None and not mp.get("engine"):
            mp["engine"] = nd_status.ENGINES.get(bank, "")
        info = nd_pages.Info(bank, instr, mp, help_text, nd_status.position(bank, instr, self.dirs))
        if not info.engine:
            info.engine = nd_status.ENGINES.get(bank, u"")
        log("instrument %s/%s -> %s (%s)" % (bank, instr, key or "no map file", info.pos))
        return info

    def nickname(self, name):
        """The title an instrument has on screen (its map file's nickname, else its name in capitals)."""
        n = self.nicks.get(name)
        if n is None:
            key = self.index.find(name)
            if key:
                try:
                    n = infofiles.read_map(self.index.map_path(key)).get("nickname")
                except Exception:
                    n = None
            n = n or infofiles.key_of(name).upper().replace(u"_", u" ")
            self.nicks[name] = n
        return n

    def tagline(self, name):
        """One short line about an instrument (its map file's tagline), or ""."""
        t = self.tags.get(name)
        if t is None:
            key = self.index.find(name)
            t = u""
            if key:
                try:
                    t = infofiles.read_map(self.index.map_path(key)).get("tagline", u"")
                except Exception:
                    t = u""
            self.tags[name] = t
        return t

    def alt_moved(self):
        """A knob turned since Source was pressed: an alt pot moved, or an alt encoder (no CV on the alt layer)."""
        for k, now_v in self.state.alt.items():
            ref = self.hold_ref.get(k)
            if ref is None:
                continue
            if k in ("pitch", "speed"):
                if abs(now_v[0] - ref[0]) > 0.004:
                    return True
            elif abs(now_v[1] - ref[1]) > 0.03:
                return True
        return False

    def show(self, page, now):
        self.knobs.live = self.help.live = self.state.live(now)
        self.page = page
        self.page_since = now
        if self.info is None:
            c = self.canvas
            c.fill(0, 0, nd_canvas.W, nd_canvas.H, nd_pages.BG)
            c.text("bold28", u"Nebulae", 40, 40, nd_pages.TEXT, nd_pages.BG)
            c.text("reg17", u"Waiting for an instrument to load\u2026", 40, 90, nd_pages.DIM, nd_pages.BG)
        elif page[0] == "select":
            self.selector.draw(self.state.select, None)
        elif page[0] == "quickref":
            self.quickref.draw(self.info, self.state)
        elif page[0] == "knob":
            self.knobs.draw(self.info, self.state)
        else:
            self.help.draw(self.info, self.state, page[1])

    def step(self, now):
        self.state.now = now
        if self.listener is not None:
            self.listener.drain(self.state)
        if now - self.last_check >= 1.0:
            self.last_check = now
            r = self.running.check()
            if r is not None and r != (self.state.bank, self.state.instr):
                self.state.bank, self.state.instr = r
                self.state.inst = {}
                self.state.changed.add("instr")
        changes = self.state.take_changes()
        live = self.state.live(now)
        selecting = live and self.state.layer == "selector" and self.state.select is not None
        if "instr" in changes or not self.drawn_once:
            self.drawn_once = True
            self.info = self.load_info(self.state.bank, self.state.instr) if self.state.instr else None
            self.show(("select", 0) if selecting else ("knob", 0), now)
        elif selecting:
            if self.page[0] != "select" or "select" in changes:
                self.show(("select", 0), now)
        elif self.page[0] == "select":
            self.show(("knob", 0), now)                       # the selector closed
        elif live != self.was_live or ("layer" in changes and self.page[0] == "knob"):
            self.show(("knob", 0), now)
        elif self.page[0] == "knob" and self.info is not None:
            if "state" in changes:
                self.knobs.header(self.info, "alt" if self.state.layer == "alt" else "main", live,
                                  self.state.engine_state)
            self.knobs.update(self.info, self.state, changes)
        self.was_live = live
        # the quick reference: Source held still (nothing turned) for QUICKREF_HOLD seconds; let go = back
        if live and self.state.layer == "alt" and self.info is not None:
            if self.hold_at is None:
                self.hold_at, self.hold_touched = now, False
                self.hold_ref = dict(self.state.alt)
            elif not self.hold_touched and self.alt_moved():
                self.hold_touched = True
                if self.page[0] == "quickref":
                    self.show(("knob", 0), now)
            if not self.hold_touched and self.page[0] == "knob" and now - self.hold_at >= QUICKREF_HOLD:
                self.show(("quickref", 0), now)
        else:
            self.hold_at = None
            if self.page[0] == "quickref":
                self.show(("knob", 0), now)
        n = self.canvas.present(self.fb)
        if not n and not changes and self.warm:
            for v, colour, bipolar in self.warm[:6]:
                self.canvas.ring_tile(v, colour, nd_pages.TRACK, nd_pages.BG, nd_pages.RING, 7, bipolar)
            del self.warm[:6]
        return n

    def run(self):
        last_cpu = time.time()
        cpu0 = sum(os.times()[:2])
        errors = 0
        while True:
            try:
                fds = [self.listener] if self.listener is not None else []
                select.select(fds, [], [], 0.1)
                self.step(time.time())
            except (KeyboardInterrupt, SystemExit):
                raise
            except Exception:
                errors += 1
                if errors <= 20:
                    log("error: " + traceback.format_exc().replace("\n", " | "))
                time.sleep(0.5)
            now = time.time()
            if now - last_cpu >= 60.0:
                cpu = sum(os.times()[:2])
                log("cpu %.2f %% of one core over the last minute" % (100.0 * (cpu - cpu0) / (now - last_cpu)))
                cpu0, last_cpu = cpu, now


def main():
    import nd_fb
    log("start, pid %d" % os.getpid())

    def stop(signum, frame):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    fb = None
    while fb is None:
        try:
            fb = nd_fb.LinuxFB(log=log)
        except Exception as e:
            log("no screen yet: %s" % e)
            time.sleep(10)
    listener = None
    try:
        listener = nd_status.Listener()
    except Exception as e:
        log("no status port: %s" % e)
    try:
        t = time.time()
        app = App(fb, listener=listener)
        log("ready in %.2f s" % (time.time() - t))
        app.run()
    finally:
        fb.close()
        log("stop")


if __name__ == "__main__":
    main()
