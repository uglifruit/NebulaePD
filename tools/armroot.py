#!/usr/bin/env python3
"""Build a sysroot of the module's own ARM libraries, for running its binaries under qemu-arm-static (WSL).

  wsl -u andy -- python3 /mnt/c/Users/andyu/Documents/NebulaePD/tools/armroot.py [ROOT] [ELF ...]

Reads the SD image's root partition in place with debugfs (read-only, no mount, no root) and copies every library
the given ELF files need, recursively (NEEDED entries, symlinks followed), into ROOT/usr/lib (ROOT/lib -> usr/lib,
as on Arch). Default ROOT ~/armroot; default ELFs: the SC runtime's scsynth + libscsynth + plugins from
~/sc_linkcheck (tools/scbundle.py's inputs). Libraries the image doesn't have (the bundle's own, e.g. avahi,
libscsynth) are looked up in the ELF arguments' folders, and anything still missing is reported.
Then:  qemu-arm-static -L ROOT -E LD_LIBRARY_PATH=<bundle lib> <bundle>/scsynth -N ...
"""
import glob
import os
import shutil
import subprocess
import sys

IMG = "/mnt/c/Users/andyu/Documents/NebulaePD/SDImage/nebulae_stock_pi4.img"
OFFSET = 411648 * 512          # partition 2 (ext4, the root file system), from sfdisk
LIBDIRS = ["/usr/lib"]
READELF = "arm-linux-gnueabihf-readelf"


def debugfs(cmd):
    r = subprocess.run(["debugfs", "-R", cmd, "%s?offset=%d" % (IMG, OFFSET)], capture_output=True, text=True)
    return r.stdout


def resolve(path, depth=0):
    """Follow symlinks inside the image. Returns the real path, or None if absent."""
    out = debugfs("stat " + path)
    if "Inode:" not in out:
        return None
    if "Type: symlink" not in out:
        return path
    target = None
    for line in out.splitlines():
        if "Fast link dest:" in line:
            target = line.split("Fast link dest:", 1)[1].strip().strip('"')
    if target is None:      # slow symlink: the target is the file's content
        target = debugfs("cat " + path).strip()
    if not target.startswith("/"):
        target = os.path.join(os.path.dirname(path), target)
    target = os.path.normpath(target)
    if target.startswith("/lib/"):
        target = "/usr" + target
    return resolve(target, depth + 1) if depth < 10 else None


def needed(elf):
    r = subprocess.run([READELF, "-d", elf], capture_output=True, text=True)
    return [l.split("[", 1)[1].split("]", 1)[0] for l in r.stdout.splitlines() if "(NEEDED)" in l]


def main():
    root = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/armroot")
    elfs = sys.argv[2:]
    if not elfs:
        lc = os.path.expanduser("~/sc_linkcheck")
        elfs = [lc + "/bundle/scsynth", lc + "/bundle/libscsynth.so.1"] + sorted(glob.glob(lc + "/plugins/*.so"))
    local = {}
    for e in elfs:
        d = os.path.dirname(os.path.abspath(e))
        for f in os.listdir(d):
            local.setdefault(f, os.path.join(d, f))
    lib = os.path.join(root, "usr", "lib")
    os.makedirs(lib, exist_ok=True)
    if not os.path.lexists(os.path.join(root, "lib")):
        os.symlink("usr/lib", os.path.join(root, "lib"))
    todo = []
    for e in elfs:
        todo += needed(e)
    done, missing = set(), []
    while todo:
        name = todo.pop()
        if name in done:
            continue
        done.add(name)
        dest = os.path.join(lib, name)
        if not os.path.exists(dest):
            real = resolve("/usr/lib/" + name)
            if real is not None:
                out = debugfs("dump %s %s" % (real, dest))
                if not os.path.exists(dest):
                    missing.append(name + " (dump failed: " + out.strip()[:80] + ")")
                    continue
            elif name in local:
                todo += needed(local[name])     # the bundle's own library (LD_LIBRARY_PATH): only its needs
                continue
            else:
                missing.append(name)
                continue
        todo += needed(dest)
    print("%s: %d libraries" % (root, len(os.listdir(lib))))
    if missing:
        print("MISSING: " + ", ".join(sorted(missing)))
        sys.exit(1)


if __name__ == "__main__":
    main()
