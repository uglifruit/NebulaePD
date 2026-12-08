#!/bin/sh
# WSL test of display/start.sh (the companion display launcher) in a fake module: stand-in systemctl, systemd-run,
# tvservice and python2 (python3 compiling the files), the stick and /dev/shm in a temp folder.
#   MSYS_NO_PATHCONV=1 wsl -e sh /mnt/c/Users/andyu/Documents/NebulaePD/tools/display_launcher_test.sh
REPO=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d)
fail=0
mkdir -p $T/bin $T/usb $T/shm
cat > $T/bin/systemctl <<'S'
#!/bin/sh
case "$1" in
  stop) rm -f "$FAKE/active" ;;
  is-active) if [ -f "$FAKE/active" ]; then [ "$2" = -q ] || echo active; exit 0; else [ "$2" = -q ] || echo inactive; exit 3; fi ;;
esac
S
cat > $T/bin/systemd-run <<'S'
#!/bin/sh
echo "$@" > "$FAKE/run_args"
[ -f "$FAKE/run_fails" ] && exit 1
touch "$FAKE/active"
for a in "$@"; do last=$a; done
echo "start, fake" > "$(dirname "$last")/log.txt"
S
cat > $T/bin/python2 <<'S'
#!/bin/sh
exec python3 "$@"
S
cat > $T/bin/tvservice <<'S'
#!/bin/sh
echo "state 0x12000a [HDMI CEA (4) RGB lim 16:9], 1280x720 @ 60.00Hz, progressive"
S
chmod +x $T/bin/*
check() { if grep -q "$2" "$1"; then echo "ok   $3"; else echo "FAIL $3"; fail=1; fi; }

# 1. a good run
cp -r "$REPO/display" $T/usb/display
FAKE=$T PATH=$T/bin:$PATH USB=$T/usb D=$T/shm/nebdisplay TV=$T/bin/tvservice WAIT=0 sh "$REPO/display/start.sh"
code=$?
[ $code = 0 ] && echo "ok   exit 0 when the display runs" || { echo "FAIL exit $code"; fail=1; }
R=$T/usb/display_report.txt
check $R COPY_OK "display/ copied to RAM"
check $R PY2_OK "every .py compiles"
check $R START_OK "started"
check $R "1280x720" "tvservice report"
check $T/run_args "CPUSchedulingPolicy=idle" "idle scheduling"
check $T/run_args "Nice=19" "nice 19"
check $T/run_args "CPUAffinity=3" "own core"
check $T/run_args "nebdisplay.py" "runs nebdisplay.py from RAM"
[ -f $T/shm/nebdisplay/fonts/bold22.bin ] && echo "ok   fonts copied" || { echo "FAIL fonts"; fail=1; }
ls $T/shm/nebdisplay/*.pyc >/dev/null 2>&1 && { echo "FAIL .pyc left behind"; fail=1; } || echo "ok   no .pyc left"

# 2. second run: stops the old one, keeps its log in the report
FAKE=$T PATH=$T/bin:$PATH USB=$T/usb D=$T/shm/nebdisplay TV=$T/bin/tvservice WAIT=0 sh "$REPO/display/start.sh"
check $R "previous run's display log" "previous log reported"
[ $(grep -c "=== display launcher" $R) = 2 ] && echo "ok   report appended" || { echo "FAIL report"; fail=1; }

# 3. systemd-run fails: exit 1, START_FAILED
touch $T/run_fails
FAKE=$T PATH=$T/bin:$PATH USB=$T/usb D=$T/shm/nebdisplay TV=$T/bin/tvservice WAIT=0 sh "$REPO/display/start.sh"
code=$?
[ $code != 0 ] && echo "ok   non-zero exit when it can't start" || { echo "FAIL exit 0"; fail=1; }
check $R START_FAILED "START_FAILED reported"
rm $T/run_fails

# 4. a Python 2 syntax error is reported
echo "def broken(:" > $T/usb/display/nd_broken.py
FAKE=$T PATH=$T/bin:$PATH USB=$T/usb D=$T/shm/nebdisplay TV=$T/bin/tvservice WAIT=0 sh "$REPO/display/start.sh" >/dev/null
check $R PY2_FAILED "compile failure reported"

rm -rf $T
[ $fail = 0 ] && echo "LAUNCHER TESTS OK" || echo "LAUNCHER TESTS FAILED"
exit $fail
