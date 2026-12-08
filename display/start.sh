#!/bin/sh
# Companion display launcher (docs/DISPLAY.md). Run as root by sc/14_display.scd on the module, from a copy in
# /dev/shm; M=1 means the caller mounted the stick (unmount it at the end).
#   1. copies the stick's display/ folder to RAM (/dev/shm/nebdisplay): nothing is written to the SD card;
#   2. compiles every .py with the module's python2 (the PC can't test Python 2.7);
#   3. writes a report on the screen, touch and system to display_report.txt on the stick (appended each run,
#      with the previous run's display log, which includes its CPU use per minute);
#   4. starts nebdisplay as its own systemd unit: lowest priority (Nice=19, CPUSchedulingPolicy=idle) on core 3,
#      memory capped, restarted if it crashes. It keeps running when you switch instruments, until a power-off.
# Exit 0 = the display is running.
USB=${USB:-/mnt/memory}                    # (overridable for tools/display_launcher_test.sh)
SRC=$USB/display
D=${D:-/dev/shm/nebdisplay}
OUT=$USB/display_report.txt
TV=${TV:-/opt/vc/bin/tvservice}
ok=0
{
echo "=== display launcher $(date '+%F %T'), uptime $(cut -d' ' -f1 /proc/uptime) s"
systemctl stop nebdisplay 2>/dev/null
if [ -f $D/log.txt ]; then
    echo "--- the previous run's display log (last 40 lines)"
    tail -n 40 $D/log.txt
fi
rm -rf $D.new
if cp -r $SRC $D.new && rm -rf $D && mv $D.new $D; then echo "COPY_OK $(du -sh $D | cut -f1)"; else echo COPY_FAILED; fi
echo "--- python2 compile"
if python2 -m py_compile $D/*.py; then echo PY2_OK; else echo PY2_FAILED; fi
rm -f $D/*.pyc
echo "--- tvservice"
$TV -s
$TV -n
$TV -m CEA
$TV -m DMT
echo "--- fb0"
for f in virtual_size bits_per_pixel stride; do echo "$f $(cat /sys/class/graphics/fb0/$f 2>&1)"; done
echo "--- kernel command line"
cat /proc/cmdline
echo "--- input devices (a USB touchscreen shows up here)"
cat /proc/bus/input/devices
echo "--- modules"
lsmod | grep -i -E "hid|touch|evdev|vc4|fb|snd"
echo "--- sound cards"
cat /proc/asound/cards
echo "--- Csound OSC plugin (for instrument state messages)"
ls /usr/lib/csound/plugins64-6.0 2>/dev/null | grep -i osc || echo none
echo "--- load"
uptime
free -m | head -n 2
if systemd-run --unit=nebdisplay --collect -p Nice=19 -p CPUSchedulingPolicy=idle -p CPUAffinity=3 \
        -p MemoryMax=150M -p Restart=on-failure -p RestartSec=5 python2 -B $D/nebdisplay.py; then
    sleep ${WAIT:-5}
    echo "--- after 5 s the display is: $(systemctl is-active nebdisplay)"
    tail -n 15 $D/log.txt
    if systemctl is-active -q nebdisplay; then echo START_OK; ok=1; else echo START_FAILED; fi
else
    echo START_FAILED
fi
} >> $OUT 2>&1
sync
[ "$M" = 1 ] && umount $USB
[ $ok = 1 ]
