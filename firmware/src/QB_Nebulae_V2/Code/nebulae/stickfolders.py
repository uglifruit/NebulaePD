# uf2_4: audio folders on the stick, copied to the card for the instruments that read them. Python 2 and 3 compatible.
#
# The stock loader copies only the audio files in the stick's root (to /home/alarm/audio, where every Csound
# instrument loads them all into memory). An instrument with its own set of files keeps them in a stick folder
# instead: radio/ -> /home/alarm/radio/ (sc/11_sc_radio's stations).
#
# Runs at every instrument load (fileloader.reload, stick mounted, card writable), so it copies only what changed:
#   - a stick folder that is there is mirrored: new or changed files (size or date) are copied, files gone from it are
#     removed from the card (an empty folder empties the card's copy);
#   - a stick folder that isn't there leaves the card's copy alone (as the stock loader does for the root);
#   - a file is not copied if it would leave less than MIN_FREE bytes on the card (it has about 1.3 GB free).
# Never raises; returns log lines only when something changed.
import os
import shutil

USB = "/mnt/memory/"
HOME = "/home/alarm/"
FOLDERS = [("radio", "radio")]          # (stick folder, folder under /home/alarm)
AUDIO = (".wav", ".aif", ".aiff", ".flac")
MIN_FREE = 300 * 1024 * 1024


def audio_in(folder):
    try:
        return sorted(n for n in os.listdir(folder)
                      if n.lower().endswith(AUDIO) and not n.startswith(".") and os.path.isfile(os.path.join(folder, n)))
    except Exception:
        return []


def free_bytes(path):
    try:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize
    except Exception:
        return None


def same(a, b):
    try:
        sa, sb = os.stat(a), os.stat(b)
    except Exception:
        return False
    return sa.st_size == sb.st_size and int(sa.st_mtime) == int(sb.st_mtime)


def mirror(src, dst, free=free_bytes, min_free=MIN_FREE):
    """Mirror the audio files of folder src into dst. Returns log lines."""
    log = []
    if not os.path.isdir(src):
        return log
    if not os.path.isdir(dst):
        os.makedirs(dst)
    names = audio_in(src)
    for name in audio_in(dst):
        if name not in names:
            os.remove(os.path.join(dst, name))
            log.append("removed " + name)
    for name in names:
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if same(s, d):
            continue
        size = os.path.getsize(s)
        have = free(dst)
        old = os.path.getsize(d) if os.path.isfile(d) else 0
        if have is not None and have + old - size < min_free:
            log.append("NOT copied %s (%d MB): the card would have less than %d MB free" %
                       (name, size // (1024 * 1024), min_free // (1024 * 1024)))
            continue
        tmp = d + ".part"
        shutil.copyfile(s, tmp)
        shutil.copystat(s, tmp)                 # the date, so the next load sees it unchanged
        try:
            os.rename(tmp, d)                   # Linux replaces d in one step
        except OSError:
            os.remove(d)                        # Windows (the tests) won't rename onto a file
            os.rename(tmp, d)
        log.append("copied " + name)
    return log


def copy_from_usb(usb=USB, home=HOME, folders=None, free=free_bytes, min_free=MIN_FREE):
    """Mirror each stick folder. Returns log lines ("radio: copied x.wav", ...). Never raises."""
    out = []
    for stick, card in (folders or FOLDERS):
        try:
            for line in mirror(os.path.join(usb, stick), os.path.join(home, card), free, min_free):
                out.append(stick + "/: " + line)
        except Exception as e:
            out.append(stick + "/: copy failed: " + str(e))
    return out
