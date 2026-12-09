# Companion display: what is happening, from three sources. Python 2.7 / 3.
#
# 1. bootinstr.txt (works with today's firmware): the firmware writes the bank and instrument there at every load,
#    so the display knows what runs; Running.check() looks at it about once a second.
# 2. Status packets from the firmware (a later uf build; docs/DISPLAY.md 5.2), OSC over UDP to 127.0.0.1:3100:
#      /fw/instr  ,ss   bank name           at each load (and once a second)
#      /fw/state  ,s    loading | running | failed
#      /fw/layer  ,s    main | alt | selector
#      /fw/main   ,f*24 pitch speed start size density overlap window blend: effective, knob, cv each (0..1;
#                       cv -1..1)
#      /fw/alt    ,f*16 the same eight alt knobs: effective, knob
#      /fw/held   ,s    the knob waiting for pickup, "" = none
#      /fw/leds   ,f*5  record file source reset freeze LEDs (0..1) of the layer shown
#      /fw/wait   ,i*16 main then alt knobs: 1 = held, waiting for the knob to pick it up
#      /fw/select ,siis* while the selector is open: bank shown, page (0-based), running index (-1 = not this
#                       bank), then every name in the bank
# 3. Instruments themselves (optional, DISPLAY.md 5.5): /display/<key> <float|int|string>, e.g. /display/file 2.
# A bundle may carry several messages. Anything unknown is ignored.
from __future__ import division

import os
import socket
import struct
import time

KNOBS = ("pitch", "speed", "start", "size", "density", "overlap", "window", "blend")
BUTTONS = ("record", "file", "source", "reset", "freeze")
PORT = 3100
BOOTINSTR = "/home/alarm/QB_Nebulae_V2/Code/config/bootinstr.txt"
BANK_DIRS = {"user": ("/home/alarm/instr/", ".instr", False),
             "factory": ("/home/alarm/QB_Nebulae_V2/Code/instr/", ".instr", False),
             "puredata": ("/home/alarm/pd/", ".pd", True),
             "supercollider": ("/home/alarm/sc/", ".scd", True)}
BANK_CODES = {"user": "CS", "factory": "QB", "puredata": "PD", "supercollider": "SC"}
ENGINES = {"user": "Csound", "factory": "Csound", "puredata": "Pd", "supercollider": "SuperCollider"}


# ------------------------------------------------------------------------------------------------- OSC
def _string(data, i):
    end = data.find(b"\0", i)
    if end < 0:
        raise ValueError("unterminated string")
    s = data[i:end].decode("utf-8", "replace")
    return s, (end + 4) & ~3


def parse(data):
    """OSC packet -> [(address, [args])]. Raises ValueError on garbage."""
    if data[:8] == b"#bundle\0":
        out = []
        i = 16
        while i + 4 <= len(data):
            n = struct.unpack(">i", data[i:i + 4])[0]
            out.extend(parse(data[i + 4:i + 4 + n]))
            i += 4 + n
        return out
    addr, i = _string(data, 0)
    tags, i = _string(data, i)
    args = []
    for t in tags[1:]:
        if t == "f":
            args.append(struct.unpack(">f", data[i:i + 4])[0])
            i += 4
        elif t == "i":
            args.append(struct.unpack(">i", data[i:i + 4])[0])
            i += 4
        elif t == "s":
            s, i = _string(data, i)
            args.append(s)
        else:
            raise ValueError("type " + t)
    return [(addr, args)]


def message(addr, *args):
    """OSC encoder (tests, and the reference for the firmware's sender)."""
    def pad(b):
        return b + b"\0" * (4 - len(b) % 4)
    tags = ","
    body = b""
    for a in args:
        if isinstance(a, float):
            tags += "f"
            body += struct.pack(">f", a)
        elif isinstance(a, int):
            tags += "i"
            body += struct.pack(">i", a)
        else:
            tags += "s"
            body += pad(a.encode("utf-8"))
    return pad(addr.encode("ascii")) + pad(tags.encode("ascii")) + body


# ------------------------------------------------------------------------------------------------- state
class State(object):
    def __init__(self):
        self.bank = None
        self.instr = None
        self.engine_state = "running"
        self.layer = "main"
        self.main = {}                 # knob -> (effective, knob, cv)
        self.alt = {}                  # knob -> (effective, knob)
        self.held = ""
        self.wait = {"main": {}, "alt": {}}   # knob -> True while it waits for pickup
        self.leds = {}
        self.inst = {}                 # /display/<key> values from the instrument
        self.select = None             # (bank, page, running, [names]) while the selector is open
        self.last_activity = 0.0       # when a value or LED last changed (the help pages wait for a pause)
        self.last_fw = -1e9            # time of the last firmware packet
        self.now = 0.0                 # the main loop's clock (live() without an argument uses it)
        self.changed = set()           # what changed since the page last looked: "instr", "layer", "values", ...

    def live(self, now=None):
        return (self.now if now is None else now) - self.last_fw < 3.0

    def apply(self, msgs, now=None):
        now = now or time.time()
        for addr, args in msgs:
            if addr.startswith("/fw/"):
                self.last_fw = now
            if addr == "/fw/instr" and len(args) >= 2:
                if (args[0], args[1]) != (self.bank, self.instr):
                    self.bank, self.instr = args[0], args[1]
                    self.inst = {}
                    self.changed.add("instr")
            elif addr == "/fw/state" and args:
                if args[0] != self.engine_state:
                    self.engine_state = args[0]
                    self.changed.add("state")
            elif addr == "/fw/layer" and args:
                if args[0] != self.layer:
                    self.layer = args[0]
                    self.changed.add("layer")
            elif addr == "/fw/main" and len(args) >= 24:
                new = dict((k, tuple(args[i * 3:i * 3 + 3])) for i, k in enumerate(KNOBS))
                if new != self.main:
                    self.main = new
                    self.changed.add("values")
            elif addr == "/fw/alt" and len(args) >= 16:
                new = dict((k, tuple(args[i * 2:i * 2 + 2])) for i, k in enumerate(KNOBS))
                if new != self.alt:
                    self.alt = new
                    self.changed.add("values")
            elif addr == "/fw/held" and args:
                if args[0] != self.held:
                    self.held = args[0]
                    self.changed.add("values")
            elif addr == "/fw/wait" and len(args) >= 16:
                new = {"main": dict((k, bool(args[i])) for i, k in enumerate(KNOBS)),
                       "alt": dict((k, bool(args[8 + i])) for i, k in enumerate(KNOBS))}
                if new != self.wait:
                    self.wait = new
                    self.changed.add("values")
            elif addr == "/fw/leds" and len(args) >= 5:
                new = dict((b, args[i]) for i, b in enumerate(BUTTONS))
                if new != self.leds:
                    self.leds = new
                    self.changed.add("leds")
            elif addr == "/fw/select" and len(args) >= 3:
                new = (args[0], int(args[1]), int(args[2]), list(args[3:]))
                if new != self.select:
                    self.select = new
                    self.changed.add("select")
            elif addr.startswith("/display/") and args:
                key = addr[len("/display/"):]
                if self.inst.get(key) != args[0]:
                    self.inst[key] = args[0]
                    self.changed.add("inst")

    def take_changes(self):
        c = self.changed
        if c & set(("values", "leds", "layer", "select", "inst")):
            self.last_activity = self.now
        self.changed = set()
        return c


class Listener(object):
    def __init__(self, port=PORT, host="127.0.0.1"):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((host, port))
        self.sock.setblocking(False)

    def fileno(self):
        return self.sock.fileno()

    def drain(self, state):
        n = 0
        while True:
            try:
                data = self.sock.recv(65536)
            except (socket.error, OSError):
                break
            try:
                state.apply(parse(data))
                n += 1
            except Exception:
                pass
        return n


# ------------------------------------------------------------------------------------------------- bootinstr
def sort_key(path):
    # filehandler.py: files.sort(key=lambda v: (v.upper(), v[0].islower())) on the full path
    return (path.upper(), path[0].islower())


def bank_files(bank, dirs=None):
    d, ext, hide = (dirs or BANK_DIRS).get(bank, (None, None, False))
    if d is None:
        return []
    try:
        names = [n for n in os.listdir(d) if n.endswith(ext) and not (hide and n.startswith("_"))]
    except OSError:
        return []
    paths = sorted([d + n for n in names], key=sort_key)
    return [os.path.basename(p)[:-len(ext)] for p in paths]


def position(bank, instr, dirs=None):
    """'CS-5-4': bank code, page of five, button 1-5 (as the selector shows it), or the code alone."""
    code = BANK_CODES.get(bank, "??")
    files = bank_files(bank, dirs)
    if instr in files:
        i = files.index(instr)
        return "%s-%d-%d" % (code, i // 5 + 1, i % 5 + 1)
    return code


class Running(object):
    """Follows bootinstr.txt: (bank, instr) whenever it changes."""

    def __init__(self, path=BOOTINSTR):
        self.path = path
        self.stamp = None

    def check(self):
        try:
            st = os.stat(self.path)
        except OSError:
            return None
        stamp = (st.st_mtime, st.st_size)
        if stamp == self.stamp:
            return None
        self.stamp = stamp
        bank = instr = None
        try:
            with open(self.path, "r") as f:
                for line in f:
                    parts = line.strip().split(",")
                    if len(parts) == 2 and parts[0] == "bank":
                        bank = parts[1]
                    elif len(parts) == 2 and parts[0] == "instr":
                        instr = parts[1]
        except (IOError, OSError):
            return None
        if bank and instr:
            return bank, instr
        return None
