#!/usr/bin/env python3
"""Read every instrument, runtime and station file on the USB stick back and compare it with its source in the repo.

  python tools/stick_verify.py [D:/]

Eject and re-plug the stick first, so Windows reads the flash, not its cache. The 2026-11-29 stick lost the data of
three files (same size, random bytes) while its file system stayed clean, so a size or chkdsk check isn't enough.
For each .scd / .pd / .instr / .tgz / .zip in the root and each file in radio/: OK when some repo file with the same
content exists (looked up by content, so renamed stick copies such as P_bounce.pd = patches/14_bounce.pd match), BAD
when a repo file of the same name exists but none has the same content, "no source" otherwise. .tgz files are also
fully decompressed. Each file in display/ (the companion display) must equal the repo's display/ file of that path.
"""
import gzip
import hashlib
import os
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIRS = ["sc", "patches", "instr", "firmware/dist", "bt"]
EXTS = (".scd", ".pd", ".instr", ".tgz", ".zip", ".wav", ".flac", ".aif", ".aiff")


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def repo_index():
    by_hash, names = {}, set()
    for d in SRC_DIRS:
        for top, dirs, files in os.walk(os.path.join(ROOT, d)):
            if "radio_mp3" in top or "stick_removed" in top:
                continue
            for f in files:
                if f.lower().endswith(EXTS):
                    p = os.path.join(top, f)
                    names.add(f.lower())
                    by_hash.setdefault(digest(p), os.path.relpath(p, ROOT))
    return by_hash, names


def main():
    stick = sys.argv[1] if len(sys.argv) > 1 else "D:/"
    by_hash, names = repo_index()
    files = [os.path.join(stick, f) for f in sorted(os.listdir(stick))
             if f.lower().endswith((".scd", ".pd", ".instr", ".tgz", ".zip"))]
    rd = os.path.join(stick, "radio")
    if os.path.isdir(rd):
        files += [os.path.join(rd, f) for f in sorted(os.listdir(rd))]
    bad = 0
    for p in files:
        name = os.path.basename(p)
        h = digest(p)
        if h in by_hash:
            verdict = "OK        = " + by_hash[h]
        elif name.lower() in names:
            verdict = "BAD       (a repo file of this name exists, none with this content)"
            bad += 1
        else:
            verdict = "no source in the repo (not ours, or renamed)"
        if name.lower().endswith(".tgz"):
            try:
                with tarfile.open(p) as t:
                    n = sum(1 for _ in t)
                verdict += "; archive reads fully (%d entries)" % n
            except (OSError, EOFError, tarfile.TarError, gzip.BadGzipFile) as e:
                verdict += "; ARCHIVE BROKEN: %s" % e
                bad += 1
        print("%-34s %s" % (os.path.relpath(p, stick), verdict))
    # the companion display folder: every file must equal the repo's display/ file of the same path
    sd = os.path.join(stick, "display")
    if os.path.isdir(sd):
        n = missing = 0
        for top, dirs, fs in os.walk(sd):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in fs:
                rel = os.path.relpath(os.path.join(top, f), stick)
                src = os.path.join(ROOT, rel)
                n += 1
                if not os.path.isfile(src):
                    missing += 1
                    print("%-34s no source in the repo" % rel)
                elif digest(src) != digest(os.path.join(stick, rel)):
                    bad += 1
                    print("%-34s BAD (differs from the repo)" % rel)
        print("%-34s %d files checked against the repo, %d without a source" % ("display/", n, missing))
    print("\n%d bad" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
