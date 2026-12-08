#!/usr/bin/env python3
"""Tests of the companion display's help/mapping files (tools/nebinfo.py, display/infofiles.py).

  python tools/nebinfo_tests.py
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "display"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import infofiles as reader        # noqa: E402  display/infofiles.py
import importlib.util             # noqa: E402

_spec = importlib.util.spec_from_file_location("nebinfo_gen", os.path.join(ROOT, "tools", "nebinfo.py"))
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

INFO = os.path.join(ROOT, "display", "info")

# Every instrument on the stick on 2026-12-08 (nebulae_banks.txt), as the firmware names them
STICK = ["002_avalon", "003_bowed_drone", "004_mars_affects", "005_realms_v1.0", "006_stretch", "007_morph",
         "008_scan", "009_pulsar", "010_tanpura", "011_chorale", "012_radiate", "013_gurdy", "014_plates",
         "015_veil", "016_register", "017_hex", "018_cauldron", "019_quartet", "020_somnus", "021_avalanche",
         "022_lattice", "023_horizon", "024_prism", "025_tangle", "pearls",
         "a_granularlooper", "b_oneshot", "c_synth", "d_effects", "e_testio",
         "A_durm", "B_Plasma_Membrane", "C_ReconetC", "D_rhythmic_chords", "E_echo", "F_glitch", "G_spectral",
         "H_topo", "I_shimmer", "J_resonator", "K_chop", "L_vocoder", "M_topokits", "N_shift", "O_partials",
         "P_bounce",
         "02_sc_drift", "03_sc_strike", "04_sc_cloud", "05_sc_pattern", "06_sc_follow", "07_sc_mosaic",
         "08_sc_space", "09_sc_swarm", "10_sc_snap", "11_sc_radio", "12_sc_series", "13_sc_west"]


def load(key):
    return reader.read_map(os.path.join(INFO, key + ".map.txt"))


class TestKeys(unittest.TestCase):
    def test_key_of(self):
        cases = {"015_veil": "veil", "J_resonator": "resonator", "005_realms_v1.0": "realms",
                 "a_granularlooper": "a_granularlooper", "02_sc_drift": "sc_drift", "03_gloop": "gloop",
                 "B_Plasma_Membrane": "plasma_membrane", "bt_storyteller": "bt_storyteller",
                 "veil.instr": "veil", "999_fw_backup": "fw_backup"}
        for name, key in cases.items():
            self.assertEqual(reader.key_of(name), key, name)

    def test_every_stick_instrument_found(self):
        idx = reader.Index(INFO)
        missing = [n for n in STICK if idx.find(n) is None]
        self.assertEqual(missing, [])

    def test_aliases(self):
        idx = reader.Index(INFO)
        self.assertEqual(idx.find("E_echo"), "gloop")       # gloop is E_echo on the stick
        self.assertEqual(idx.find("03_gloop"), "gloop")     # and 03_gloop in the repo
        self.assertEqual(idx.find("nothing_here"), None)

    def test_every_map_has_help(self):
        for fn in os.listdir(INFO):
            if fn.endswith(".map.txt"):
                self.assertTrue(os.path.isfile(os.path.join(INFO, fn[:-8] + ".help.txt")), fn)


class TestContent(unittest.TestCase):
    def test_veil(self):
        m = load("veil")
        self.assertEqual(m["engine"], "Csound")
        self.assertEqual(m["bank"], "user")
        want = {"start": "OVERTONES", "size": "FORMANT", "density": "SPREAD", "window": "CROSS-MOD",
                "record": "SHIMMER", "file": "ALGORITHM", "source": "INPUT", "reset": "RANDOMISE",
                "freeze": "HOLD", "pitch": "NOTE, 1V/oct"}
        for c, label in want.items():
            self.assertEqual(m["main"][c][0], label, c)
        self.assertEqual(m["alt"]["start"][0], "Stereo width")
        self.assertEqual(m["extra_alt"]["blend.default"], "0 dB")
        self.assertEqual(m["extra_main"]["freeze.led"], "on = held")
        self.assertEqual(m["extra_main"]["file.values"], "Swarm, Choir, Overtone stack, FM pair, Ring, Resonant noise")
        self.assertTrue(m["about"].endswith("Window = cross-mod."), m["about"])
        self.assertNotIn(";;", m["about"])
        self.assertTrue(load("tangle")["extra_main"]["file.values"].startswith("Classic, Stereo"))

    def test_nicknames(self):
        self.assertEqual(load("tangle")["nickname"], "BENJOLIN")         # display/nicknames.txt
        self.assertEqual(load("lattice")["nickname"], "PLEXIPHON")       # what it is modelled on
        self.assertEqual(load("durm")["nickname"], "DURM")               # not listed: the name in capitals
        self.assertEqual(load("veil")["alt"]["speed"][0], "Input gain")

    def test_resonator_alt_and_bold_labels(self):
        m = load("resonator")
        self.assertEqual(m["alt"]["window"][0], "Offset")
        self.assertEqual(m["main"]["reset"][0], "Strike")
        self.assertEqual(m["main"]["file"][0], "V/oct mode")
        self.assertIn("held", m["main"]["file"][1])             # both File rows kept

    def test_button_rows(self):
        self.assertEqual(load("gloop")["alt"]["record"][0], "CLEAR")
        self.assertEqual(load("gloop")["main"]["freeze"][0], "HEAD bit2")       # not "(hold Source = alt layer)"
        pr = load("prism")
        self.assertEqual(pr["main"]["record"][0], "SCALE ROTATION")              # two label lines
        self.assertEqual(pr["main"]["file"][0], "SCALE")                         # "(11)" under it is a note
        self.assertEqual(pr["extra_main"]["file.note"], "11")
        la = load("lattice")
        self.assertEqual(la["main"]["freeze"][0], "SEND")
        self.assertEqual(la["extra_main"]["freeze.note"], "held: nothing new goes in")   # across two lines
        self.assertEqual(load("plates")["extra_main"]["record.note"], "hold")
        av = load("avalon")
        self.assertEqual(av["main"]["record"][0], "NO MORPH Y")                  # a word up to the next bracket
        self.assertEqual(av["main"]["file"][0], "NEXT BANK")
        self.assertNotIn("reset", av["main"])
        self.assertEqual(av["alt"]["record"][0], "X")                            # "(alt: X)"

    def test_panel_continuation_is_not_a_label(self):
        self.assertEqual(load("plasma_membrane")["main"]["size"][0], "bank 2 RATIO num / den")
        self.assertEqual(load("sc_snap")["main"]["size"][0], "GLIDE")

    def test_alt_not_a_label(self):
        for key in ("chop", "scan", "vocoder"):
            self.assertEqual(load(key)["alt"]["pitch"][0], "Not used", key)

    def test_all_knobs_where_there_is_a_panel_map(self):
        for key, engine, bank, src, aliases in gen.INSTRUMENTS:
            if "## Panel map" not in gen.load(src):
                continue
            m = load(key)
            for knob in reader.KNOBS:
                self.assertIn(knob, m["main"], "%s %s" % (key, knob))

    def test_labels_short_and_present(self):
        for fn in os.listdir(INFO):
            if not fn.endswith(".map.txt"):
                continue
            m = reader.read_map(os.path.join(INFO, fn))
            for layer in ("main", "alt"):
                for c, (label, desc) in m[layer].items():
                    self.assertIn(c, reader.CONTROLS, fn)
                    self.assertTrue(label, "%s %s %s" % (fn, layer, c))
                    self.assertLessEqual(len(label), gen.LABEL_MAX + 3, "%s %s %s" % (fn, layer, c))
                    self.assertFalse(label.startswith("("), "%s %s %s" % (fn, layer, c))


class TestFiles(unittest.TestCase):
    def test_up_to_date(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "nebinfo.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_reader_is_plain_python2_source(self):
        # the module runs Python 2.7: ASCII source, no f-strings
        with open(os.path.join(ROOT, "display", "infofiles.py"), "rb") as f:
            src = f.read()
        self.assertTrue(all(b < 128 for b in src))
        self.assertNotIn(b'f"', src)

    def test_files_are_utf8(self):
        for fn in os.listdir(INFO):
            with open(os.path.join(INFO, fn), "rb") as f:
                f.read().decode("utf-8")


if __name__ == "__main__":
    unittest.main(verbosity=1)
