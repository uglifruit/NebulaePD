#!/bin/sh
# Build and check the SpecSnap UGen (sc/ugens/specsnap) in WSL:
#   MSYS_NO_PATHCONV=1 wsl -u andy -- sh /mnt/c/Users/andyu/Documents/NebulaePD/tools/specsnap_build.sh
# 1. SuperCollider 3.10.4 headers (include/ only) at the release tag's commit, fetched once into ~/specsnap/sc.
# 2. The source is copied to ~/specsnap/src (fixed paths: reproducible binaries), then built twice:
#    armhf for the module (toolchain-armhf.cmake) and native for the tests.
# 3. The core tests run natively (SSE) and under qemu-arm (the NEON build).
# 4. The plugin's ABI is checked against what the module's scsynth accepts (the stock plugins' attributes).
# Output: firmware/dist/specsnap/SpecSnap.so (+ .sha256). Needs: arm-linux-gnueabihf-g++, cmake, git, qemu-user-static.
set -e
REPO=/mnt/c/Users/andyu/Documents/NebulaePD
SC_COMMIT=95e9507e4f9c07755e297acef29fd0bccc433ed3     # tag Version-3.10.4
W=$HOME/specsnap
OUT=$REPO/firmware/dist/specsnap
mkdir -p $W $OUT

if [ ! -f $W/sc/.done ] || [ "$(cat $W/sc/.done)" != $SC_COMMIT ]; then
    rm -rf $W/sc && mkdir -p $W/sc && cd $W/sc
    git init -q
    git remote add origin https://github.com/supercollider/supercollider.git
    git sparse-checkout set include
    git fetch -q --depth 1 origin $SC_COMMIT
    git checkout -q FETCH_HEAD
    [ "$(git rev-parse HEAD)" = $SC_COMMIT ] || { echo "SC headers: wrong commit"; exit 1; }
    grep -q "sc_api_version = 3;" include/plugin_interface/SC_InterfaceTable.h || { echo "SC headers: not API 3"; exit 1; }
    echo $SC_COMMIT > .done
fi

rm -rf $W/src && mkdir -p $W/src && cp -r $REPO/sc/ugens/specsnap/. $W/src/
rm -rf $W/build-arm $W/build-native
cmake -S $W/src -B $W/build-arm -DCMAKE_TOOLCHAIN_FILE=$W/src/toolchain-armhf.cmake -DSC_PATH=$W/sc > /dev/null
cmake --build $W/build-arm -j4 > $W/build-arm.log 2>&1 || { tail -30 $W/build-arm.log; exit 1; }
cmake -S $W/src -B $W/build-native -DSC_PATH= > /dev/null
cmake --build $W/build-native -j4 > $W/build-native.log 2>&1 || { tail -30 $W/build-native.log; exit 1; }
grep -i "warning" $W/build-arm.log $W/build-native.log | grep -v "pffft" || true

echo "=== core tests, native"
$W/build-native/test_core
echo "=== core tests, armhf under qemu"
qemu-arm-static -L /usr/arm-linux-gnueabihf $W/build-arm/test_core

echo "=== ABI of SpecSnap.so"
SO=$W/build-arm/SpecSnap.so
RE=arm-linux-gnueabihf-readelf
fail=0
$RE -A $SO | grep -q 'Tag_ABI_VFP_args: VFP registers' || { echo "FAIL not hard-float"; fail=1; }
$RE -A $SO | grep -q 'Tag_Advanced_SIMD_arch: NEON' || { echo "FAIL no NEON tag"; fail=1; }
needed=$($RE -d $SO | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p' | tr '\n' ' ')
echo "NEEDED: $needed"
# libstdc++: only for catching 3.10's RTAlloc exception (plugin.cpp); scsynth has it loaded already
for lib in $needed; do
    case $lib in libm.so.6|libc.so.6|libgcc_s.so.1|libstdc++.so.6|ld-linux-armhf.so.3) ;;
        *) echo "FAIL needs $lib"; fail=1 ;; esac
done
# every symbol version the plugin needs must be defined by the module's own library (~/armroot: tools/armroot.py)
CARD=$HOME/armroot/usr/lib
if [ -d $CARD ]; then
    $RE -V $SO | awk '/File:/ { for (i = 1; i < NF; i++) if ($i == "File:") f = $(i + 1) }
                      /Name:/ && f { for (i = 1; i < NF; i++) if ($i == "Name:") print f, $(i + 1) }' \
        | sort -u > $W/vneeds.txt
    while read lib ver; do
        if $RE -V $CARD/$lib 2>/dev/null | grep -q -E "Name: $ver *\$"; then echo "  $lib $ver: on the module";
        else echo "FAIL $lib $ver: not on the module"; fail=1; fi
    done < $W/vneeds.txt
else
    echo "FAIL no ~/armroot (run tools/armroot.py): can't check symbol versions"; fail=1
fi
for sym in load api_version server_type; do
    arm-linux-gnueabihf-objdump -T $SO | grep -q " $sym\$" || { echo "FAIL no export $sym"; fail=1; }
done
exported=$(arm-linux-gnueabihf-objdump -T $SO | grep ' g ' | grep ' \.text' | awk '{print $NF}' | sort | tr '\n' ' ')
echo "exported functions: $exported"
[ "$exported" = "api_version load server_type " ] || { echo "FAIL exports more than the entry points"; fail=1; }
[ $fail = 0 ] || exit 1

cp $SO $OUT/SpecSnap.so
cp $REPO/sc/ugens/specsnap/classes/SpecSnap.sc $OUT/SpecSnap.sc
(cd $OUT && sha256sum SpecSnap.so > SpecSnap.so.sha256 && cat SpecSnap.so.sha256)
echo "BUILD OK"
