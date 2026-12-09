# uf2_6: the companion display (docs/DISPLAY.md): status messages to it, and starting it. Python 2 and 3 compatible.
#
# Status: OSC over UDP to 127.0.0.1:3100 (the display program, display/nebdisplay.py on the stick, listens there):
#   /fw/instr  bank name              at each load (event) and in the 1 s refresh
#   /fw/state  loading|running|failed at each load (event)
#   /fw/layer  main|alt|selector
#   /fw/main   24 floats: pitch speed start size density overlap window blend, each effective, knob, cv
#              (knob and cv to whole percent; for Pitch and Speed "knob" is the encoder's part, cv = effective - knob)
#   /fw/alt    16 floats: the same eight alt knobs, each effective, knob (alt Speed, the input gain 0..32, as 0..1);
#              a knob waiting for pickup sends the value it holds (uf2_8; its own reading is stale until read)
#   /fw/held   the knob waiting for pickup that was turned last ("" = none; the same rule as the LED guide)
#   /fw/leds   5 floats: record file source reset freeze, the latch/LED state of the layer shown; a press between
#              two packets is remembered (a 10 ms Reset trigger still shows)
#   /fw/wait   16 ints: the eight main then the eight alt knobs, 1 = held, waiting for the knob to pick it up
#              (after a layer change, and every alt knob after a load until turned to its default)
#   /fw/select bank page running name name ...   while the selector is open: the bank shown, its page (0-based),
#              the running instrument's index in it (-1 = not this bank), every name in it
# tick() runs at the end of ui.update(): at most every 0.1 s it reads the cached control values (no ADC reads, no
# file access), sends the messages that changed, and all of them once a second. One sendto, non-blocking; nobody
# listening costs nothing. Every error is swallowed: the display can never stop the module.
#
# Starting it: launch_from_usb() runs at each instrument load while the stick is mounted (fileloader.reload). If
# the stick has display/start.sh and the display isn't running, it runs that script (copies display/ to RAM,
# starts it with systemd-run at the lowest priority; display/start.sh). neb_options.txt display = 0 turns both off.
import os
import socket
import struct
import subprocess
import time

KNOBS = ("pitch", "speed", "start", "size", "density", "overlap", "window", "blend")
POTS = ("start", "size", "density", "overlap", "window", "blend")     # the knobs with pickup (analog)
BUTTONS = ("record", "file", "source", "reset", "freeze")
PORTS = (3100,)
PERIOD = 0.1
REFRESH = 1.0
HOLD = 1.0                 # pickupguide.HOLD: a knob moved this recently is "being turned"
START_SH = "display/start.sh"


def _pad(data):
    return data + b"\0" * (4 - len(data) % 4)


def _bytes(s):
    if isinstance(s, bytes):
        return s
    return s.encode("utf-8")


def osc(address, args):
    tags = ","
    body = b""
    for a in args:
        if isinstance(a, float):
            tags += "f"
            body += struct.pack(">f", a)
        elif isinstance(a, int) and not isinstance(a, bool):
            tags += "i"
            body += struct.pack(">i", a)
        else:
            tags += "s"
            body += _pad(_bytes(a))
    return _pad(_bytes(address)) + _pad(_bytes(tags)) + body


def bundle(messages):
    out = _pad(b"#bundle") + struct.pack(">Q", 1)
    for m in messages:
        out += struct.pack(">i", len(m)) + m
    return out


def _num(chn, method, default=0.0, places=3):
    fn = getattr(chn, method, None)
    if fn is None:
        return default
    try:
        v = fn()
    except Exception:
        return default
    if v is None or v is True or v is False:
        return default if v is None else float(v)
    try:
        return round(float(v), places)
    except (TypeError, ValueError):
        return default


def layer_of(mode):
    if mode == "secondary controls":
        return "alt"
    if mode == "instr selector":
        return "selector"
    return "main"


class DisplaySend(object):
    def __init__(self, enabled=True, ports=PORTS, clock=time.time):
        self.enabled = enabled
        self.ports = ports
        self.clock = clock
        self.sock = None
        self.last = {}
        self.next_tick = 0.0
        self.last_full = -1e9
        self.led_peak = None       # the brightest each button was since the last packet

    def send(self, messages):
        if not messages or not self.enabled:
            return
        try:
            if self.sock is None:
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.sock.setblocking(False)
            data = bundle(messages)
            for port in self.ports:
                try:
                    self.sock.sendto(data, ("127.0.0.1", port))
                except Exception:
                    pass
        except Exception:
            pass

    def event(self, bank, instr, state):
        """A load starting (loading), done (running) or failed: sent at once."""
        if not self.enabled:
            return
        msgs = [("/fw/instr", [bank or "", instr or ""]), ("/fw/state", [state])]
        for addr, args in msgs:
            self.last[addr] = args
        self.send([osc(a, args) for a, args in msgs])

    # -------------------------------------------------------------------------------------------- the snapshot
    def snapshot(self, ch, ui):
        mode = ch.mode()
        layer = layer_of(mode)
        out = [("/fw/instr", [ch.currentBank or "", ch.currentInstr or ""]), ("/fw/layer", [layer])]
        main = []
        for k in KNOBS:
            c = ch.channeldict[k]
            # the knob and the raw CV wobble by a step all the time: whole percent, so a still panel sends nothing
            # (the effective value is steadied by the firmware's hysteresis; 3 places keep Pitch's semitones)
            eff = _num(c, "getValue")
            pot = _num(c, "getPotValue", None, 2)
            if pot is None:                                   # the encoders (Pitch, Speed): their own part
                pot = _num(c, "getStaticVal", eff)
            main += [eff, pot, _num(c, "getCVValue", 0.0, 2)]
        out.append(("/fw/main", main))
        alt = []
        for k in KNOBS:
            c = ch.altchanneldict[k + "_alt"]
            scale = 32.0 if k == "speed" else 1.0             # alt Speed is the input gain, 0..32
            eff = _num(c, "getValue") / scale
            raw = _num(c, "getPotValue", None, 6)
            # a knob waiting for pickup: its value is the one it holds, as the LED guide reckons it (knob + gap). The
            # channel's own value is stale until the alt layer has been read since the load (it showed ~100 %)
            st = None
            fn = getattr(c, "pickupState", None)
            if fn is not None:
                try:
                    st = fn()
                except Exception:
                    st = None
            if st and st[1] is not None and raw is not None:
                eff = (raw + st[1]) / scale
            pot = eff if raw is None else raw / scale
            alt += [round(eff, 3), round(pot, 2)]
        out.append(("/fw/alt", alt))
        out.append(("/fw/held", [self.held(ch, layer)]))
        wait = []
        for k in KNOBS:
            wait.append(1 if _num(ch.channeldict[k], "isResisting", 0.0) else 0)
        for k in KNOBS:
            wait.append(1 if _num(ch.altchanneldict[k + "_alt"], "isResisting", 0.0) else 0)
        out.append(("/fw/wait", wait))
        leds = self.leds_now(ch, layer)
        if self.led_peak is not None and len(self.led_peak) == len(leds):
            leds = [max(a, b) for a, b in zip(leds, self.led_peak)]
        self.led_peak = None
        out.append(("/fw/leds", leds))
        if layer == "selector" and ui is not None:
            out.append(("/fw/select", self.selector(ch, ui)))
        return out

    def leds_now(self, ch, layer):
        leds = []
        for b in BUTTONS:
            if layer == "alt":
                c = ch.altchanneldict.get(b + "_alt")
                leds.append(_num(c, "getLEDValue") if c is not None else 0.0)
            else:
                leds.append(_num(ch.channeldict.get(b), "getLEDValue"))
        return [min(1.0, max(0.0, v)) for v in leds]

    def held(self, ch, layer):
        """The knob waiting for pickup that was turned last (as pickupguide.choose), or ""."""
        if layer not in ("main", "alt"):
            return ""
        now = self.clock()
        best, best_t = "", 0.0
        for k in POTS:
            c = ch.altchanneldict.get(k + "_alt") if layer == "alt" else ch.channeldict.get(k)
            fn = getattr(c, "pickupState", None)
            if fn is None:
                continue
            try:
                st = fn()
            except Exception:
                continue
            if not st or st[1] is None:
                continue
            moved_at = st[0]
            if moved_at > 0 and now - moved_at <= HOLD and moved_at > best_t:
                best, best_t = k, moved_at
        return best

    def selector(self, ch, ui):
        bank = ch.getInstrSelBank()
        try:
            names = list(ui.handleForBank(bank).getFileNames())
        except Exception:
            names = []
        running = -1
        if bank == ch.currentBank and ch.currentInstr in names:
            running = names.index(ch.currentInstr)
        page = getattr(getattr(ui, "pager", None), "page", 0)
        return [bank or "", int(page), int(running)] + names

    # -------------------------------------------------------------------------------------------- per pass
    def tick(self, ch, ui=None):
        if not self.enabled:
            return 0
        now = self.clock()
        if now < self.next_tick:
            # between packets: remember any button press (a trigger lasts ~10 ms, a packet comes every 100)
            try:
                leds = self.leds_now(ch, layer_of(ch.mode()))
                self.led_peak = leds if self.led_peak is None else [max(a, b) for a, b in zip(leds, self.led_peak)]
            except Exception:
                pass
            return 0
        self.next_tick = now + PERIOD
        try:
            snap = self.snapshot(ch, ui)
        except Exception:
            return 0
        full = now - self.last_full >= REFRESH
        if full:
            self.last_full = now
        msgs = []
        for addr, args in snap:
            if full or self.last.get(addr) != args:
                msgs.append(osc(addr, args))
                self.last[addr] = args
        self.send(msgs)
        return len(msgs)


_instance = None


def get():
    """The one sender (made at first use; disabled by neb_options.txt display = 0)."""
    global _instance
    if _instance is None:
        try:
            import nebopts
            enabled = nebopts.get("display") >= 0.5
        except Exception:
            enabled = True
        _instance = DisplaySend(enabled=enabled)
    return _instance


# ------------------------------------------------------------------------------------------------ starting it
def is_running(run=subprocess.call):
    try:
        with open(os.devnull, "w") as nul:
            return run(["systemctl", "is-active", "-q", "nebdisplay"], stdout=nul, stderr=nul) == 0
    except Exception:
        return False


def launch_from_usb(usb="/mnt/memory/", enabled=None, run=subprocess.call, running=None):
    """At an instrument load, stick mounted: start the display if the stick has it and it isn't running.
    Returns log lines (only when it tried). Never raises; bounded by timeout (about 5 s normally, once per boot)."""
    try:
        if enabled is None:
            import nebopts
            enabled = nebopts.get("display") >= 0.5
        script = os.path.join(usb, START_SH)
        if not enabled or not os.path.isfile(script):
            return []
        if (running if running is not None else is_running(run)):
            return []
        sh = "cp '%s' /dev/shm/nd_start.sh && M=0 WAIT=1 sh /dev/shm/nd_start.sh" % script
        with open(os.devnull, "w") as nul:
            code = run(["timeout", "40", "sh", "-c", sh], stdout=nul, stderr=nul)
        if code == 0:
            return ["display: started (display_report.txt on the stick)"]
        return ["display: did not start, exit %s (display_report.txt on the stick)" % code]
    except Exception as e:
        return ["display: launcher error %s" % e]
