# Nebulae companion display: find and read an instrument's help and mapping files (docs/DISPLAY.md section 5.4).
# Python 2.7 (the module) and 3 (the PC tools), standard library only, ASCII source.
#
# Files, in display/info/ (on the stick: display/info/, mirrored to /home/alarm/display/info/):
#   <key>.map.txt    knob/button mapping, "name = value" lines in [main] and [alt] sections
#   <key>.help.txt   the guide as plain text
#
# <key> is the instrument's name without its ordering prefix or version (key_of). An instrument whose stick
# name differs (gloop is E_echo on the stick) is found through the "aliases" line of its map file (Index).
#
# Map file format:
#   name = veil                         the key
#   nickname = VEIL                     the title on screen (display/nicknames.txt, else the name in capitals)
#   aliases = echo, other_name          other names it may have on the stick (optional)
#   engine = Csound | Pd | SuperCollider
#   bank = factory | user | puredata | supercollider
#   title = ...                         the guide's heading
#   about = ...                         one paragraph
#   [main] / [alt]                      the two layers
#   start = OVERTONES | the full description from the guide
#   start.default = medium              optional extras: .default, .led
# Controls: speed pitch start size density overlap window blend record file source reset freeze (+ eol).
# Lines starting with # are comments. Unknown keys are kept, so a display can grow without a format change.
import io
import os
import re

CONTROLS = ("pitch", "speed", "start", "size", "density", "overlap", "window", "blend",
            "record", "file", "source", "reset", "freeze", "eol")
KNOBS = CONTROLS[:8]
BUTTONS = ("record", "file", "source", "reset", "freeze")


def key_of(name):
    """'015_veil' -> 'veil', 'J_resonator' -> 'resonator', '005_realms_v1.0' -> 'realms', 'a_granularlooper' stays
    (the factory names start with a lower-case letter, the stick's ordering prefixes with digits or a capital)."""
    n = os.path.splitext(os.path.basename(name))[0] if name.endswith((".pd", ".instr", ".scd")) else name
    m = re.match(r"^(?:\d+|[A-Z])_(.+)$", n)
    if m:
        n = m.group(1)
    n = re.sub(r"_v\d[\d.]*$", "", n)
    return n.lower()


def read_map(path):
    """{'name': ..., 'main': {'start': ('OVERTONES', 'desc'), ...}, 'alt': {...}, 'extra': {'start.default': ...}}"""
    out = {"main": {}, "alt": {}, "extra_main": {}, "extra_alt": {}}
    section = None
    with io.open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip().lower()
                continue
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if section in ("main", "alt"):
                if "." in k:
                    out["extra_" + section][k] = v
                else:
                    label, _, desc = v.partition("|")
                    out[section][k] = (label.strip(), desc.strip())
            else:
                out[k] = v
    return out


def read_help(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


class Index(object):
    """Every map file in a folder, by key and by alias. find(name) -> key or None."""

    def __init__(self, folder):
        self.folder = folder
        self.names = {}
        try:
            files = sorted(os.listdir(folder))
        except OSError:
            files = []
        for fn in files:
            if not fn.endswith(".map.txt"):
                continue
            key = fn[:-len(".map.txt")]
            self.names.setdefault(key, key)
            try:
                aliases = read_map(os.path.join(folder, fn)).get("aliases", "")
            except Exception:
                continue
            for a in aliases.split(","):
                a = a.strip().lower()
                if a:
                    self.names.setdefault(a, key)

    def find(self, instrument):
        for n in (instrument.lower(), key_of(instrument)):
            if n in self.names:
                return self.names[n]
        return None

    def map_path(self, key):
        return os.path.join(self.folder, key + ".map.txt")

    def help_path(self, key):
        return os.path.join(self.folder, key + ".help.txt")
