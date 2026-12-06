# Paged instrument selector logic (uf1). Pure logic, no hardware: ui.py drives it and draws the LEDs.
# Python 2 and 3 compatible so it can be unit-tested off the module.
#
# A bank holds any number of instruments in pages of PAGE_SIZE. The five buttons are the five slots of the page:
#   Pitch turn   -> page (clamped at both ends; ui.py sets the detents per page)
#   button press -> load the instrument in that slot, if there is one (ui.py)
# uf2_5: no cap (uf1-uf2_4 stopped at 25). The Pitch lights show the page with pageLight().
PAGE_SIZE = 5
NUM_COLOURS = 6     # the octave colours: white, orange, yellow, blue, green, purple (ui.py colororder)
BLINK_STEADY = 0
BLINK_SLOW = 1
BLINK_FAST = 2

LED_CURRENT = 1.0   # the instrument that is running
LED_FILE = 0.3      # another instrument on this page
LED_EMPTY = 0.0


class InstrPager(object):
    def __init__(self, count=0):
        self.count = 0
        self.page = 0
        self.setCount(count)

    def setCount(self, count):
        self.count = max(0, int(count))
        self.clamp()

    def numPages(self):
        return max(1, (self.count + PAGE_SIZE - 1) // PAGE_SIZE)

    def filesOnPage(self, page=None):
        if page is None:
            page = self.page
        return max(0, min(PAGE_SIZE, self.count - page * PAGE_SIZE))

    def clamp(self):
        if self.page >= self.numPages():
            self.page = self.numPages() - 1
        if self.page < 0:
            self.page = 0

    def turn(self, pages):
        self.page += int(pages)
        self.clamp()

    def showIndex(self, index):
        """Show the page holding `index` (absolute, 0-based). Out of range or None shows page 1."""
        if index is None or index < 0 or index >= self.count:
            self.page = 0
        else:
            self.page = index // PAGE_SIZE
        self.clamp()

    def slotIndex(self, slot):
        """Absolute index of button `slot` (0-4) on this page, or None if that slot is empty."""
        if slot < 0 or slot >= PAGE_SIZE:
            return None
        idx = self.page * PAGE_SIZE + slot
        if idx >= self.count:
            return None
        return idx

    def offset(self):
        return self.page * PAGE_SIZE

    def leds(self, current=None):
        """Brightness for the five slot LEDs (Record, Next, Source, Reset, Freeze order). `current` is the running
        instrument's absolute index in this bank, or None."""
        values = []
        for slot in range(PAGE_SIZE):
            idx = self.slotIndex(slot)
            if idx is None:
                values.append(LED_EMPTY)
            elif idx == current:
                values.append(LED_CURRENT)
            else:
                values.append(LED_FILE)
        return values


def pageLight(page):
    """(colour index 0-5, blink) for the Pitch lights on `page` (0-based). Pages 1-6 are steady white, orange,
    yellow, blue, green, purple; 7-12 the same colours blinking slowly; 13 on blinking fast (uf2_5, owner's pick)."""
    page = max(0, int(page))
    return page % NUM_COLOURS, min(page // NUM_COLOURS, BLINK_FAST)


def blinkOn(blink, now_ms):
    """Whether a light with this blink setting is lit at time `now_ms`: slow = 1 Hz, fast = 4 Hz, half on."""
    if blink == BLINK_SLOW:
        return (int(now_ms) % 1000) < 500
    if blink == BLINK_FAST:
        return (int(now_ms) % 250) < 125
    return True
