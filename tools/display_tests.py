#!/usr/bin/env python3
"""Tests of the companion display program (display/nebdisplay.py and its nd_*.py modules), on the PC.

  python tools/display_tests.py            # tests; pictures of what it drew go to firmware/dist/display_sim/

The module code runs unchanged against a fake framebuffer (nd_fb.ArrayFB), a fake bootinstr.txt, fake bank folders
and real OSC packets. Python 2.7 itself isn't available on the PC: test_python2_source scans the code for things
2.7 can't run, and the launcher (display/start.sh) compiles every file with the module's python2 and reports it.
"""
import ast
import glob
import os
import random
import shutil
import sys
import tempfile
import time
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISPLAY = os.path.join(ROOT, "display")
OUT = os.path.join(ROOT, "firmware", "dist", "display_sim")
sys.path.insert(0, DISPLAY)
import nd_canvas   # noqa: E402
import nd_fb       # noqa: E402
import nd_pages    # noqa: E402
import nd_status   # noqa: E402
import nebdisplay  # noqa: E402

TMP = tempfile.mkdtemp(prefix="nd_test_")
nebdisplay.LOG = os.path.join(TMP, "log.txt")

# the Csound bank as on the stick (2026-12-08), so tangle is CS-5-4
USER = ["002_avalon", "003_bowed_drone", "004_mars_affects", "005_realms_v1.0", "006_stretch", "007_morph",
        "008_scan", "009_pulsar", "010_tanpura", "011_chorale", "012_radiate", "013_gurdy", "014_plates",
        "015_veil", "016_register", "017_hex", "018_cauldron", "019_quartet", "020_somnus", "021_avalanche",
        "022_lattice", "023_horizon", "024_prism", "025_tangle", "pearls"]
PD = ["A_durm", "B_Plasma_Membrane", "C_ReconetC", "D_rhythmic_chords", "E_echo", "_helper"]


def bank_dirs():
    d = os.path.join(TMP, "banks")
    if not os.path.isdir(d):
        for sub, names, ext in (("instr", USER, ".instr"), ("pd", PD, ".pd")):
            os.makedirs(os.path.join(d, sub))
            for n in names:
                open(os.path.join(d, sub, n + ext), "w").close()
    return {"user": (os.path.join(d, "instr") + "/", ".instr", False),
            "puredata": (os.path.join(d, "pd") + "/", ".pd", True)}


class FakeRunning(object):
    def __init__(self, value=None):
        self.value = value

    def check(self):
        v, self.value = self.value, None
        return v


def save(fb, name):
    from PIL import Image
    p = fb.pixels.astype(np.uint32)
    if fb.bpp == 16:
        rgb = np.dstack([((p >> 11) & 31) * 255 // 31, ((p >> 5) & 63) * 255 // 63, (p & 31) * 255 // 31])
    else:
        rgb = np.dstack([(p >> 16) & 255, (p >> 8) & 255, p & 255])
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    Image.fromarray(rgb.astype(np.uint8)).save(os.path.join(OUT, name))


def packets(state, now, layer="main", seed=3, held="size", leds=(0, 0, 0, 0, 1), instr=("user", "025_tangle")):
    rnd = random.Random(seed)
    msgs = [nd_status.message("/fw/instr", *instr), nd_status.message("/fw/layer", layer),
            nd_status.message("/fw/main", *[float(x) for _ in nd_status.KNOBS
                                            for x in (rnd.random(), rnd.random(), 0.0)]),
            nd_status.message("/fw/alt", *[float(x) for _ in nd_status.KNOBS for x in (rnd.random(), rnd.random())]),
            nd_status.message("/fw/held", held), nd_status.message("/fw/leds", *[float(v) for v in leds])]
    for m in msgs:
        state.apply(nd_status.parse(m), now=now)


def app_for(instr=("user", "025_tangle"), fb=None):
    fb = fb or nd_fb.ArrayFB()
    return nebdisplay.App(fb, running=FakeRunning(instr), dirs=bank_dirs()), fb


def pixel(fb, x, y):
    return int(fb.pixels[y, x])


class TestStatus(unittest.TestCase):
    def test_osc_round_trip(self):
        m = nd_status.message("/fw/instr", "user", "025_tangle")
        self.assertEqual(nd_status.parse(m), [("/fw/instr", ["user", "025_tangle"])])
        m = nd_status.message("/display/file", 2)
        self.assertEqual(nd_status.parse(m), [("/display/file", [2])])
        a, args = nd_status.parse(nd_status.message("/fw/leds", 0.0, 1.0, 0.5, 0.0, 1.0))[0]
        self.assertEqual(args, [0.0, 1.0, 0.5, 0.0, 1.0])

    def test_bundle(self):
        import struct
        parts = [nd_status.message("/fw/layer", "alt"), nd_status.message("/display/mode", "Bandpass")]
        b = b"#bundle\0" + struct.pack(">Q", 1) + b"".join(struct.pack(">i", len(p)) + p for p in parts)
        self.assertEqual([a for a, _ in nd_status.parse(b)], ["/fw/layer", "/display/mode"])

    def test_garbage_is_ignored(self):
        st = nd_status.State()
        with self.assertRaises(Exception):
            nd_status.parse(b"\xff\xfe nonsense")
        st.apply([("/fw/main", [0.5])])          # too short: ignored
        self.assertEqual(st.main, {})

    def test_state_changes(self):
        st = nd_status.State()
        packets(st, 100.0)
        self.assertTrue({"instr", "layer", "values", "leds"} <= st.take_changes() | {"layer"})
        self.assertTrue(st.live(101.0))
        self.assertFalse(st.live(104.0))
        packets(st, 100.5)                        # same values: no change
        self.assertEqual(st.take_changes(), set())

    def test_position(self):
        dirs = bank_dirs()
        self.assertEqual(nd_status.position("user", "025_tangle", dirs), "CS-5-4")
        self.assertEqual(nd_status.position("user", "002_avalon", dirs), "CS-1-1")
        self.assertEqual(nd_status.position("user", "pearls", dirs), "CS-5-5")
        self.assertEqual(nd_status.position("puredata", "E_echo", dirs), "PD-1-5")     # _helper hidden
        self.assertEqual(nd_status.position("puredata", "gone", dirs), "PD")

    def test_bootinstr(self):
        p = os.path.join(TMP, "bootinstr.txt")
        with open(p, "w") as f:
            f.write("bank,user\ninstr,015_veil\n")
        r = nd_status.Running(p)
        self.assertEqual(r.check(), ("user", "015_veil"))
        self.assertIsNone(r.check())              # unchanged
        time.sleep(0.05)
        with open(p, "w") as f:
            f.write("bank,puredata\ninstr,E_echo\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        self.assertEqual(r.check(), ("puredata", "E_echo"))


class TestPages(unittest.TestCase):
    def test_labels_only_page(self):
        app, fb = app_for()
        app.step(10.0)
        save(fb, "1_tangle_labels_only.png")
        self.assertEqual(app.info.nick, "BENJOLIN")
        self.assertEqual(app.info.pos, "CS-5-4")
        self.assertNotEqual(pixel(fb, 20, 20), 0)                 # something drawn in the header

    def test_live_values_and_idle(self):
        app, fb = app_for()
        app.step(10.0)
        packets(app.state, 20.0)
        app.step(20.0)
        save(fb, "2_tangle_live.png")
        packets(app.state, 20.1, seed=4)
        t = time.perf_counter()
        n = app.step(20.1)
        t_values = time.perf_counter() - t
        self.assertGreater(n, 0)
        t = time.perf_counter()
        n = app.step(20.2)                                         # nothing new: nothing drawn
        t_idle = time.perf_counter() - t
        self.assertEqual(n, 0)
        print("\n  values tick %.2f ms, idle tick %.3f ms (PC)" % (t_values * 1e3, t_idle * 1e3))

    def test_alt_layer_swaps(self):
        app, fb = app_for()
        app.step(10.0)
        packets(app.state, 20.0, layer="alt", held="start")
        app.step(20.0)
        save(fb, "3_tangle_alt.png")
        self.assertEqual(app.state.layer, "alt")

    def test_instrument_change_follows_bootinstr(self):
        app, fb = app_for()
        app.step(10.0)
        app.running.value = ("puredata", "E_echo")
        app.step(11.5)
        save(fb, "4_gloop_from_E_echo.png")
        self.assertEqual(app.info.nick, "GLOOP")
        self.assertEqual(app.info.pos, "PD-1-5")

    def test_live_stays_on_knobs(self):
        app, fb = app_for(("user", "015_veil"))
        app.step(0.0)
        for i in range(30):
            packets(app.state, i * 1.0, instr=("user", "015_veil"))
            app.step(i * 1.0)
        self.assertEqual(app.page, ("knob", 0))

    def test_unknown_instrument(self):
        app, fb = app_for(("supercollider", "14_display"))
        app.step(0.0)
        save(fb, "6_unknown_instrument.png")
        self.assertEqual(app.info.nick, "DISPLAY")

    def test_instrument_state_names_a_button(self):
        app, fb = app_for(("user", "015_veil"))
        app.step(0.0)
        app.state.apply(nd_status.parse(nd_status.message("/display/file", 1)), now=1.0)
        self.assertEqual(app.info.button("main", "file", app.state.inst), "ALGORITHM: Choir")
        app.step(1.0)
        save(fb, "7_veil_file_state.png")

    def test_selector_page(self):
        app, fb = app_for()
        app.step(0.0)
        names = USER
        msgs = [nd_status.message("/fw/instr", "user", "025_tangle"), nd_status.message("/fw/layer", "selector"),
                nd_status.message("/fw/select", "user", 4, 23, *names)]
        for m in msgs:
            app.state.apply(nd_status.parse(m), now=1.0)
        app.step(1.0)
        self.assertEqual(app.page[0], "select")
        save(fb, "9_selector.png")
        self.assertEqual(app.nickname("025_tangle"), "BENJOLIN")
        self.assertEqual(app.nickname("E_echo"), "GLOOP")
        self.assertEqual(app.nickname("14_display"), "DISPLAY")
        app.state.apply(nd_status.parse(nd_status.message("/fw/layer", "main")), now=1.5)
        app.step(1.5)
        self.assertEqual(app.page[0], "knob")                      # the selector closed

    def test_loading_and_failed_in_header(self):
        app, fb = app_for()
        app.step(0.0)
        for st in ("loading", "failed", "running"):
            app.state.apply(nd_status.parse(nd_status.message("/fw/state", st)), now=1.0)
            app.state.apply(nd_status.parse(nd_status.message("/fw/layer", "main")), now=1.0)
            app.step(1.0)
            if st == "failed":
                save(fb, "10_failed_header.png")
        self.assertEqual(app.state.engine_state, "running")

    def test_cv_arcs(self):
        app, fb = app_for()
        app.step(0.0)
        page = app.knobs
        st = app.state
        st.main = {"pitch": (0.6 + 7 / 60.0, 0.6, 7 / 60.0), "speed": (0.5, 0.5, 0.004),
                   "start": (0.65, 0.40, 0.25), "size": (0.40, 0.70, -0.30), "density": (0.302, 0.3, 0.002),
                   "overlap": (0.5, 0.9, 0.1), "window": (1.0, 0.8, 0.5), "blend": (0.5, 0.5, 0.0)}
        self.assertAlmostEqual(page.cv_part("pitch", "main", st)[0], 0.6)          # from the encoder's part
        self.assertEqual(page.cv_part("start", "main", st), (0.40, 0.65))
        self.assertEqual(page.cv_part("size", "main", st), (0.70, 0.40))            # CV taking away
        self.assertIsNone(page.cv_part("density", "main", st))                       # noise: no arc
        self.assertIsNone(page.cv_part("speed", "main", st))
        self.assertIsNone(page.cv_part("start", "alt", st))                          # alt knobs take no CV
        self.assertEqual(page.cv_part("window", "main", st), (0.8, 1.0))             # clipped at the top
        st.wait = {"main": {"overlap": True}, "alt": {}}                              # waiting for pickup:
        self.assertAlmostEqual(page.cv_part("overlap", "main", st)[0], 0.4)          # from the held value
        st.main["start"] = (0.6, 0.2, 0.0)                                           # back from ALT, no CV:
        st.wait = {"main": {"start": True}, "alt": {}}                               # held at 0.6, knob at 0.2
        self.assertIsNone(page.cv_part("start", "main", st))                         # no green: the ball instead
        packets(app.state, 2.0)
        app.step(2.0)
        args = [float(x) for k in nd_status.KNOBS for x in {"start": (0.65, 0.40, 0.25)}.get(k, (0.5, 0.5, 0.0))]
        app.state.apply(nd_status.parse(nd_status.message("/fw/main", *args)), now=2.1)
        app.step(2.1)
        save(fb, "11_cv_arcs.png")
        self.assertEqual(app.knobs.shown["start"][3], (40, 65))

    def test_waiting_knobs(self):
        app, fb = app_for()
        app.step(0.0)
        packets(app.state, 1.0, held="")
        wait = [0] * 8 + [1] * 8                       # after a load every alt knob waits
        wait[2] = 1                                    # and main Start (back from ALT, turned away)
        app.state.apply(nd_status.parse(nd_status.message("/fw/wait", *wait)), now=1.0)
        app.step(1.0)
        save(fb, "12_waiting_main.png")
        page = app.knobs
        self.assertIsNotNone(page.shown["start"][2])                             # the ball at the knob
        alt = [0.0, 0.0, 0.0, 0.0, 0.0, 0.6, 0.0, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        for m in (nd_status.message("/fw/layer", "alt"), nd_status.message("/fw/alt", *alt)):
            app.state.apply(nd_status.parse(m), now=1.1)
        app.step(1.1)
        save(fb, "13_waiting_alt.png")
        v, pot, _ = page.values("alt", "size", app.state)
        self.assertAlmostEqual(v, 0.0, places=4)                                  # held at 0
        self.assertAlmostEqual(pot, 0.3, places=4)                                # the knob at 0.3
        self.assertEqual(page.shown["size"][0], 0)                               # the ring at the held value
        self.assertEqual(page.shown["size"][2], 30)                              # and the ball at the knob

    def test_short_press_and_lit_style(self):
        app, fb = app_for()
        app.step(0.0)
        packets(app.state, 1.0, leds=(0, 0, 0, 1, 0))
        app.step(1.0)
        save(fb, "14_reset_lit.png")
        pots = [k for k in app.knobs.shown if k not in ("pitch", "speed")]
        self.assertFalse(any(app.knobs.shown[k][3] for k in pots))              # cv 0 on every pot: no arcs
        x0 = 18 + 3 * ((1024 - 36 - 48) // 5 + 12)
        face = int(fb.pixels[560, x0 + 100])
        self.assertNotEqual(face, nd_canvas.rgb565(nd_pages.TEXT))               # not the bright white any more
        self.assertEqual(face, nd_canvas.rgb565(nd_pages.LIT))

    def hold_source(self, app, t0, seconds, turn=None):
        """Source held from t0 for `seconds`, packets every 0.1 s; turn = (knob, new pot) part way through."""
        t = t0
        while t <= t0 + seconds:
            alt = [0.5, 0.5] * 8
            if turn and t > t0 + seconds / 2:
                i = nd_status.KNOBS.index(turn[0])
                alt[i * 2 + 1] = turn[1]
            for m in (nd_status.message("/fw/layer", "alt"), nd_status.message("/fw/alt", *alt)):
                app.state.apply(nd_status.parse(m), now=t)
            app.step(t)
            t += 0.1
        return t

    def test_quick_reference_on_a_still_hold(self):
        app, fb = app_for()
        app.step(0.0)
        packets(app.state, 0.5)
        app.step(0.5)
        t = self.hold_source(app, 1.0, 1.5)
        self.assertEqual(app.page[0], "knob")                          # 1.5 s: still the ALT view
        t = self.hold_source(app, t, 1.0)
        self.assertEqual(app.page[0], "quickref")                      # 2 s still: the card
        save(fb, "15_quickref_tangle.png")
        app.state.apply(nd_status.parse(nd_status.message("/fw/layer", "main")), now=t)
        app.step(t)
        self.assertEqual(app.page[0], "knob")                          # let go: back

    def test_no_card_when_a_knob_turns(self):
        app, fb = app_for()
        app.step(0.0)
        packets(app.state, 0.5)
        app.step(0.5)
        self.hold_source(app, 1.0, 4.0, turn=("size", 0.8))            # an alt knob turned during the hold
        self.assertEqual(app.page[0], "knob")

    def test_holds_and_combos(self):
        app, fb = app_for(("user", "025_tangle"))
        app.step(0.0)
        items = dict(nd_pages.holds(app.info))
        self.assertIn("held 1 s = back to Classic", items.get("File", ""))
        app2, _ = app_for(("puredata", "E_echo"))
        app2.step(0.0)
        combos = dict(nd_pages.holds(app2.info))
        self.assertTrue(combos.get("Source + Record", "").lower().startswith("clear"))   # gloop: alt Record

    def test_selector_taglines(self):
        app, fb = app_for()
        app.step(0.0)
        self.assertEqual(app.tagline("025_tangle"), "Two oscillators tangled through a shift register")
        self.assertEqual(app.tagline("E_echo"), "A 4-head looper")
        self.assertEqual(app.tagline("14_display"), "")

    def test_unused_alt_knobs_say_so(self):
        app, fb = app_for(("user", "018_cauldron"))
        app.step(0.0)
        packets(app.state, 1.0, held="", instr=("user", "018_cauldron"))
        app.step(1.0)
        save(fb, "16_bruxa_main.png")
        self.assertEqual(app.info.nick, "BRUXA")
        self.assertEqual(app.info.label("alt", "start"), nd_pages.NOT_USED)       # cauldron uses two alts
        self.assertEqual(app.info.label("alt", "window"), "Reverb size")
        self.assertIsNone(app.knobs.small_at["start"])                           # "alt not used", no number
        self.assertIsNotNone(app.knobs.small_at["window"])                       # "alt Reverb size . 40"
        app2, _ = app_for(("supercollider", "14_display"))                       # no map file: generic names
        app2.step(0.0)
        self.assertEqual(app2.info.label("alt", "start"), "")

    def test_other_screen_sizes(self):
        for w, h, bpp in ((1920, 1080, 16), (800, 480, 32), (1280, 720, 16)):
            app, fb = app_for(fb=nd_fb.ArrayFB(w, h, bpp))
            app.step(0.0)
            save(fb, "8_scaled_%dx%d.png" % (w, h))
            self.assertNotEqual(int(fb.pixels[h // 2, w // 2]) + int(fb.pixels[10, 10]), 0)

    def test_warm_up_makes_every_ring(self):
        app, fb = app_for()
        app.step(0.0)
        t = 1.0
        while app.warm:
            app.step(t)
            t += 0.1
        before = len(app.canvas.cache)
        packets(app.state, t, seed=9)
        app.step(t)
        rings = [k for k in app.canvas.cache if k[0] == "r"]
        self.assertGreaterEqual(len(rings), 404)
        self.assertLessEqual(len(app.canvas.cache) - before, 40)    # only small text tiles were new
        # the worst case: all sixteen values (main and alt) change on every packet
        ts = []
        for seed in range(20, 50):
            t += 0.1
            packets(app.state, t, seed=seed)
            a = time.perf_counter()
            app.step(t)
            ts.append(time.perf_counter() - a)
        med = sorted(ts)[len(ts) // 2]
        print("\n  all 16 values changing, after warm-up: median %.2f ms, max %.2f ms per tick (PC)"
              % (med * 1e3, max(ts) * 1e3))
        self.assertLess(med, 0.02)                                  # PC regression guard, generous for a busy PC


class TestSource(unittest.TestCase):
    BANNED_CALLS = ("exist_ok", "monotonic", "perf_counter", "os.replace", "math.inf", "from_bytes", ".hex(",
                    "subprocess.run", "DEVNULL", "FileNotFoundError", "makedirs(", "format_map")

    def test_python2_source(self):
        """Things Python 2.7 can't run (the module's Python): the syntax tree, then a few library calls."""
        for path in glob.glob(os.path.join(DISPLAY, "*.py")):
            with open(path, "rb") as f:
                src = f.read()
            self.assertTrue(all(b < 128 for b in src), path + ": non-ASCII bytes (2.7 needs a coding line)")
            text = src.decode("ascii")
            tree = ast.parse(text)
            for node in ast.walk(tree):
                bad = None
                if isinstance(node, ast.JoinedStr):
                    bad = "f-string"
                elif isinstance(node, ast.Nonlocal):
                    bad = "nonlocal"
                elif isinstance(node, (ast.AsyncFunctionDef, ast.Await, ast.YieldFrom)):
                    bad = "async / yield from"
                elif isinstance(node, ast.FunctionDef) and (node.args.kwonlyargs or node.returns or
                                                            any(a.annotation for a in node.args.args)):
                    bad = "keyword-only argument or annotation"
                elif isinstance(node, ast.Starred) and not isinstance(getattr(node, "ctx", None), ast.Load):
                    bad = "starred assignment"
                elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.MatMult):
                    bad = "@ operator"
                elif isinstance(node, ast.Call) and getattr(node.func, "id", "") == "super" and not node.args:
                    bad = "super() without arguments"
                self.assertIsNone(bad, "%s line %s: %s" % (path, getattr(node, "lineno", "?"), bad))
            for word in self.BANNED_CALLS:
                self.assertNotIn(word, text, "%s: %s is Python 3 only" % (path, word))
            if "print(" in text:
                self.assertIn("print_function", text, path + ": print() needs from __future__ import")
            if "/" in text.replace("//", ""):
                pass
            self.assertNotIn(" / len(", text, path)

    def test_division_import(self):
        for path in glob.glob(os.path.join(DISPLAY, "nd_*.py")) + [os.path.join(DISPLAY, "nebdisplay.py")]:
            with open(path) as f:
                self.assertIn("from __future__ import division", f.read(), path)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
