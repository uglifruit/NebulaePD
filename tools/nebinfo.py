#!/usr/bin/env python3
"""Make the companion display's help and mapping files from the instrument guides (docs/DISPLAY.md section 5.4).

  python tools/nebinfo.py            # writes display/info/<key>.map.txt and <key>.help.txt for every instrument
  python tools/nebinfo.py --check    # exit 1 if display/info/ differs from what the guides give (or has extras)
  python tools/nebinfo.py --show veil   # print one instrument's map file

The guides (docs/manual/*.md, patches/*_README.md, docs/STORYTELLER.md) are the single source: edit a guide,
then run this again. The format and the name lookup are in display/infofiles.py.

From each guide:
  - the knob/button labels come from the panel map ("start   = OVERTONES  the timbre scan", "(alt: VOLUME)",
    and the row of labels under [record] [file] [source] [reset] [freeze]);
  - the descriptions come from every table row whose first cell names a control in bold (**Start**, alt **Size**,
    **File** held, ...); rows under an "Alt layer" / "Secondary" heading, or starting with "alt", are the alt layer;
    "Default" and "LED" columns become start.default / freeze.led;
  - a control with no panel-map label gets the start of its description ("Overtones: the timbre scan" -> Overtones);
  - the help file is the whole guide as plain text (tables as "Control: does" lines, panel maps kept as drawn).
"""
import argparse
import os
import re
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "display"))
import infofiles as nebinfo  # noqa: E402  (display/infofiles.py: the format, shared with the display program)

OUT = os.path.join(ROOT, "display", "info")
M = "docs/manual/"
P = "patches/"
# (key, engine, bank, guide, aliases). The key is the instrument's name without the stick's ordering prefix
# (nebinfo.key_of); aliases are other names it has on the stick.
INSTRUMENTS = [
    ("a_granularlooper", "Csound", "factory", M + "00_t1_granularlooper.md", ""),
    ("b_oneshot", "Csound", "factory", M + "00_t2_oneshot.md", ""),
    ("c_synth", "Csound", "factory", M + "00_t3_synth.md", ""),
    ("d_effects", "Csound", "factory", M + "00_t4_effects.md", ""),
    ("e_testio", "Csound", "factory", M + "00_t5_testio.md", ""),
    ("gloop", "Pd", "puredata", P + "03_gloop_README.md", "echo"),     # on the stick as E_echo
    ("glitch", "Pd", "puredata", P + "04_glitch_README.md", ""),
    ("spectral", "Pd", "puredata", P + "05_spectral_README.md", ""),
    ("topo", "Pd", "puredata", P + "06_topo_README.md", ""),
    ("shimmer", "Pd", "puredata", P + "07_shimmer_README.md", ""),
    ("resonator", "Pd", "puredata", P + "08_resonator_README.md", ""),
    ("chop", "Pd", "puredata", P + "09_chop_README.md", ""),
    ("vocoder", "Pd", "puredata", P + "10_vocoder_README.md", ""),
    ("topokits", "Pd", "puredata", P + "11_topokits_README.md", ""),
    ("shift", "Pd", "puredata", P + "12_shift_README.md", ""),
    ("partials", "Pd", "puredata", P + "13_partials_README.md", ""),
    ("bounce", "Pd", "puredata", P + "14_bounce_README.md", ""),
    ("durm", "Pd", "puredata", M + "14d_durm.md", ""),
    ("plasma_membrane", "Pd", "puredata", M + "14e_plasma.md", ""),
    ("reconetc", "Pd", "puredata", M + "14f_reconetc.md", ""),
    ("rhythmic_chords", "Pd", "puredata", M + "14g_rhythmic.md", ""),
    ("stretch", "Csound", "user", M + "15_stretch.md", ""),
    ("morph", "Csound", "user", M + "16_morph.md", ""),
    ("scan", "Csound", "user", M + "17_scan.md", ""),
    ("pulsar", "Csound", "user", M + "17b_pulsar.md", ""),
    ("tanpura", "Csound", "user", M + "17c_tanpura.md", ""),
    ("chorale", "Csound", "user", M + "17d_chorale.md", ""),
    ("radiate", "Csound", "user", M + "17e_radiate.md", ""),
    ("gurdy", "Csound", "user", M + "17f_gurdy.md", ""),
    ("plates", "Csound", "user", M + "17g_plates.md", ""),
    ("veil", "Csound", "user", M + "17h_veil.md", ""),
    ("register", "Csound", "user", M + "17i_register.md", ""),
    ("hex", "Csound", "user", M + "17ia_hex.md", ""),
    ("cauldron", "Csound", "user", M + "17ib_cauldron.md", ""),
    ("quartet", "Csound", "user", M + "17ic_quartet.md", ""),
    ("somnus", "Csound", "user", M + "17id_somnus.md", ""),
    ("avalanche", "Csound", "user", M + "17ie_avalanche.md", ""),
    ("lattice", "Csound", "user", M + "17if_lattice.md", ""),
    ("horizon", "Csound", "user", M + "17ig_horizon.md", ""),
    ("prism", "Csound", "user", M + "17ih_prism.md", ""),
    ("tangle", "Csound", "user", M + "17ii_tangle.md", ""),
    ("expanse", "Csound", "user", M + "17ij_expanse.md", ""),
    ("drip", "Csound", "user", M + "17ik_drip.md", ""),
    ("pearls", "Csound", "user", M + "17j_pearls.md", ""),
    ("bt_storyteller", "Csound", "user", "docs/STORYTELLER.md", "storyteller"),
    ("avalon", "Csound", "user", M + "17l_avalon.md", ""),
    ("bowed_drone", "Csound", "user", M + "17m_bowed.md", ""),
    ("mars_affects", "Csound", "user", M + "17n_mars.md", ""),
    ("realms", "Csound", "user", M + "17o_realms.md", ""),
    ("sc_drift", "SuperCollider", "supercollider", M + "18a_sc_drift.md", ""),
    ("sc_strike", "SuperCollider", "supercollider", M + "18b_sc_strike.md", ""),
    ("sc_cloud", "SuperCollider", "supercollider", M + "18c_sc_cloud.md", ""),
    ("sc_pattern", "SuperCollider", "supercollider", M + "18d_sc_pattern.md", ""),
    ("sc_follow", "SuperCollider", "supercollider", M + "19_sc_follow.md", ""),
    ("sc_mosaic", "SuperCollider", "supercollider", M + "19_sc_mosaic.md", ""),
    ("sc_space", "SuperCollider", "supercollider", M + "19_sc_space.md", ""),
    ("sc_swarm", "SuperCollider", "supercollider", M + "19_sc_swarm.md", ""),
    ("sc_snap", "SuperCollider", "supercollider", M + "19b_sc_snap.md", ""),
    ("sc_radio", "SuperCollider", "supercollider", M + "19c_sc_radio.md", ""),
    ("sc_series", "SuperCollider", "supercollider", M + "19d_sc_series.md", ""),
    ("sc_west", "SuperCollider", "supercollider", M + "19e_sc_west.md", ""),
]

NAMES = {c: c for c in nebinfo.CONTROLS}
NAMES.update({"next": "file", "eol out": "eol", "end of loop": "eol"})
LABEL_MAX = 28
WIDTH = 76


# ---------------------------------------------------------------------------------------------------- markdown
def load(rel):
    path = os.path.join(ROOT, rel)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    first = text.split("\n", 1)[0]
    if first.startswith("@include "):
        return load(os.path.normpath(os.path.join(os.path.dirname(rel), first[len("@include "):].strip())))
    return text


def plain(s):
    """Inline markdown -> text."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = s.replace("<br>", " ").replace("\\|", "|")
    return re.sub(r"\s+", " ", s).strip()


def cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", line)]


def blocks(text):
    """('h', level, text) | ('p', text) | ('ul'/'ol', [items]) | ('table', header, rows) | ('code', lines)."""
    lines = text.split("\n")
    i = 0
    out = []
    para = []

    def flush():
        if para:
            out.append(("p", " ".join(para)))
            del para[:]

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            flush()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i].rstrip())
                i += 1
            out.append(("code", code))
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush()
            out.append(("h", len(m.group(1)), m.group(2)))
            i += 1
            continue
        if s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            rows = [r for r in rows if not all(re.match(r"^:?-{2,}:?$", c) for c in r if c)]
            if rows:
                out.append(("table", rows[0], rows[1:]))
            continue
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", ln)
        if m and s:
            flush()
            kind = "ol" if m.group(2)[0].isdigit() else "ul"
            items = []
            while i < len(lines):
                m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", lines[i])
                if m and lines[i].strip():
                    items.append((len(m.group(1)), m.group(3)))
                    i += 1
                elif lines[i].strip() and lines[i].startswith("  ") and items:
                    d, t = items[-1]
                    items[-1] = (d, t + " " + lines[i].strip())
                    i += 1
                else:
                    break
            out.append((kind, items))
            continue
        if not s:
            flush()
        elif s.startswith(">"):
            para.append(s.lstrip("> "))
        else:
            para.append(s)
        i += 1
    flush()
    return out


# ---------------------------------------------------------------------------------------------------- panel map
def short(text, cuts):
    t = text.strip()
    for c in cuts:
        k = t.find(c)
        if k > 0:
            t = t[:k]
    t = t.strip(" ,;:-")
    if len(t) > LABEL_MAX:
        t = t[:LABEL_MAX].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."
    return t


def prev_row_has(rows, k):
    """A label line above already named this button, so "(11)" below it is part of its label (prism)."""
    return bool(rows.get(k))


KNOB_RE = re.compile(r"(?:^|\s)((?:%s)(?:\s*/\s*(?:%s))*)\s{0,4}=\s*(.*)$"
                     % ("|".join(nebinfo.KNOBS), "|".join(nebinfo.KNOBS)))


def panel_labels(code):
    """{('main'|'alt', control): label} from one panel-map code block."""
    out = {}
    for ln in code:
        m = KNOB_RE.search(ln)
        if m:
            names = [n.strip() for n in m.group(1).split("/")]
            rest = m.group(2)
            alt = re.search(r"\(alt:\s*([^)]+)\)", rest)
            if alt:
                rest = rest[:alt.start()]
            label = short(rest, ["  ", " (", ": "])
            if label.startswith("("):       # "(not used)" says something; "(alt)", "(tune)" don't
                label = "not used" if "not used" in label.lower() else ""
            for n in names:
                if label and label != "-":
                    out.setdefault(("main", n), label)
                if alt:
                    out.setdefault(("alt", n), short(alt.group(1), ["  "]))
    for i, ln in enumerate(code):
        brackets = [(m.start(), m.group(1)) for m in re.finditer(r"\[(record|file|next|source|reset|freeze)\]", ln)]
        if len(brackets) < 3:
            continue
        rows = {"main": {}, "alt": {}}
        notes = {}                 # main-layer text under a label: "(hold)", "off/inv/ tandem" -> record.note
        open_paren = {}
        for j in range(i + 1, min(i + 4, len(code))):
            row = code[j]
            # end of the labels; "out L = ..." lines are jack notes ("(hold Source = alt layer)" is not)
            if not row.strip() or "=" in re.sub(r"\(.*?\)", "", row):
                break
            layer = "alt" if "alt:" in row else "main"
            # each word belongs to the bracket it starts under (a long label may run past the next bracket); a
            # word far after the previous one ("HEAD bit2       (hold Source = alt layer)") is a note, not a label
            groups = {}
            for m in re.finditer(r"\S+", row):
                k = max([0] + [n for n, (c, _) in enumerate(brackets) if c <= m.start()])
                g = groups.setdefault(k, [])
                if g and m.start() - g[-1][1] >= 4:
                    g.append((m.start(), m.end(), None))
                g.append((m.start(), m.end(), m.group(0)))
            for k, g in groups.items():
                words = []
                for _, _, w in g:
                    if w is None:
                        break
                    words.append(w)
                label = " ".join(words)
                if re.match(r"^\(alt:", label):
                    label = label[5:].rstrip(")").strip()
                elif label.startswith("alt:"):
                    label = label[4:].strip()
                elif label.startswith("(") and not prev_row_has(rows[layer], k):
                    label = ""                     # "(ext clock in, see alt)": a note under the button
                if not label or label in ("-", "--"):
                    continue
                if layer == "main" and rows["main"].get(k) and (
                        open_paren.get(k) or label.startswith("(") or label[0].islower()):
                    # a lower-case or bracketed line under a label is a note about it, not more label (labels
                    # are capitals): "PAIR 1" + "(hold)", "SKEW" + "off/inv/" "tandem", "SEND" + "(held: ...)"
                    notes[k] = (notes[k] + " " + label) if k in notes else label
                    open_paren[k] = notes[k].count("(") > notes[k].count(")")
                    continue
                prev = rows[layer].get(k)
                rows[layer][k] = (prev + " " + label) if prev else label
        for layer in rows:
            for k, label in rows[layer].items():
                out.setdefault((layer, NAMES[brackets[k][1]]), short(label, []))
        for k, note in notes.items():
            note = note.strip()
            if note.startswith("(") and note.endswith(")"):
                note = note[1:-1]
            out.setdefault(("main", NAMES[brackets[k][1]], "note"), short(note, []))
        break
    return out


# ---------------------------------------------------------------------------------------------------- controls
def row_controls(first, plain_ok=False):
    """Controls named in bold in a table's first cell, and the rest of the cell ('held', '+ 1 V/oct', ...).
    plain_ok: the table's first column is headed Knob/Control/Button, so a plain first word counts too
    ("| start | ... |", "| speed encoder | ... |" in topo's guide)."""
    names = []
    for b in re.findall(r"\*\*(.+?)\*\*", first):
        n = NAMES.get(plain(b).lower())
        if n and n not in names:
            names.append(n)
    if not names and plain_ok:
        words = plain(first).lower().replace("alt ", "").split()
        n = NAMES.get(words[0]) if words else None
        if n:
            names.append(n)
            return names, ""
    rest = plain(re.sub(r"\*\*(.+?)\*\*", "", first))
    rest = re.sub(r"\balt\b", "", rest).strip(" ,/")
    if re.match(r"^\([^)]*\)$", rest):    # "(next)": a reminder, not a different action
        rest = ""
    return names, rest


def is_alt_heading(h):
    h = plain(h).lower()
    return h.startswith("alt") or h.startswith("secondary") or "(hold source)" in h or "(alt layer)" in h


def parse(text):
    data = {"title": "", "about": "", "labels": {}, "desc": {}, "extra": {}, "bold": {}}
    bl = blocks(text)
    alt_ctx = False
    seen_h1 = False
    about_open = False
    heading = ""
    for b in bl:
        if about_open and b[0] == "ul":       # "...share the same four timbre knobs:" + its bullets
            data["about"] += " " + "; ".join(plain(t).rstrip(";.,") for _, t in b[1]) + "."
        about_open = False
        if b[0] == "table":
            # a numbered table under "... (File)" lists the states File steps through: file.values
            m = re.search(r"\((\w+)\)$", heading)
            if m and NAMES.get(m.group(1).lower()) and b[2] and all(r and r[0].strip().isdigit() for r in b[2]):
                names = [short(re.split(r":", plain(r[1]))[0], []) for r in b[2] if len(r) > 1]
                data["extra"].setdefault(("main", NAMES[m.group(1).lower()], "values"), ", ".join(names))
        if b[0] == "h":
            if b[1] == 1 and not seen_h1:
                data["title"] = plain(b[2])
                seen_h1 = True
            alt_ctx = is_alt_heading(b[2])
            heading = plain(b[2])
        elif b[0] == "p" and re.match(r"^\*\*[^*]+:?\*\*:?$", b[1].strip()):
            alt_ctx = is_alt_heading(b[1])               # a bold line as a heading: "**Alt layer (hold Source):**"
            heading = plain(b[1])
        elif b[0] == "p" and re.match(r"^\*\*alt layer", b[1].strip(), re.I):
            # an alt layer told in one paragraph (spectral): "**Alt layer (hold Source):** start = **stereo spread**;
            # size = **gather decay** (CCW ~ 1 s, ...); ..."
            for m in re.finditer(r"\b(%s)\s*=\s*\*\*(.+?)\*\*\s*(\([^)]*\))?" % "|".join(nebinfo.KNOBS), b[1]):
                knob, label = m.group(1), plain(m.group(2))
                data["labels"].setdefault(("alt", knob), short(label[:1].upper() + label[1:], []))
                desc = label[:1].upper() + label[1:] + ((" " + plain(m.group(3))) if m.group(3) else "")
                data["desc"].setdefault(("alt", knob), desc)
        elif b[0] == "p" and seen_h1 and not data["about"] and not alt_ctx:
            data["about"] = plain(b[1])
            about_open = data["about"].endswith(":")
        elif b[0] == "code":
            for k, v in panel_labels(b[1]).items():
                if len(k) == 3:                      # (layer, button, "note")
                    data["extra"].setdefault(k, v)
                else:
                    data["labels"].setdefault(k, v)
        elif b[0] == "table":
            header, rows = b[1], b[2]
            heads = [plain(h).lower() for h in header]
            for r in rows:
                if not r or not r[0]:
                    continue
                names, rest = row_controls(r[0], heads and heads[0] in ("knob", "control", "button", "button / jack"))
                if not names:
                    continue
                layer = "alt" if (alt_ctx or plain(r[0]).lower().startswith("alt ")) else "main"
                desc_parts = []
                for ci in range(1, len(r)):
                    h = heads[ci] if ci < len(heads) else ""
                    c = plain(r[ci])
                    if not c or c in ("—", "-"):
                        continue
                    if h.startswith("default"):
                        for n in names:
                            data["extra"].setdefault((layer, n, "default"), c)
                    elif h.startswith("led"):
                        for n in names:
                            data["extra"].setdefault((layer, n, "led"), c)
                    elif ci == 1 or len(heads) <= 2:
                        desc_parts.append(c)
                    else:
                        desc_parts.append("%s: %s" % (plain(header[ci]), c))
                if not desc_parts:
                    continue
                desc = "; ".join(desc_parts)
                if (len(heads) > 3 and len(desc_parts) > 1
                        and not any(h.startswith(("default", "led")) for h in heads[2:])):
                    desc = "%s: %s" % (plain(header[1]), desc)   # per-column tables (durm: one per drum)
                    for n in names:
                        data["bold"].setdefault((layer, n), short("%s: %s" % (plain(header[1]), plain(r[1])), []))
                qual = rest
                if re.match(r"^(\(?\s*)?(\+ ?1 ?V/oct|\(\+ ?V/oct\)|\(button or gate( jack)?\)|\(jack or button\)|"
                            r"button / gate|\(button\)|button|\(LED\)|jack|out|in)\s*\)?$", qual, re.I):
                    qual = ""
                bold = re.match(r"^\*\*(.+?)\*\*", r[1].strip()) if len(r) > 1 else None
                for n in names:
                    if bold and len(plain(bold.group(1))) <= LABEL_MAX:
                        data["bold"].setdefault((layer, n), plain(bold.group(1)).rstrip(".:"))
                    d = (qual + ": " + desc) if qual else desc
                    key = (layer, n)
                    if key in data["desc"]:
                        if d not in data["desc"][key]:
                            data["desc"][key] += " / " + d
                    else:
                        data["desc"][key] = d
    return data


# ---------------------------------------------------------------------------------------------------- output
def clean(s):
    return s.replace("\n", " ").replace("|", "/").strip()


def map_text(key, engine, bank, aliases, src, data):
    lines = ["# Nebulae display map for %s. Generated by tools/nebinfo.py from %s:" % (key, src),
             "# edit the guide and run it again, not this file. Format: display/infofiles.py.",
             "name = " + key, "nickname = " + data.get("nickname", key.upper())]
    if aliases:
        lines.append("aliases = " + aliases)
    if data.get("tagline"):
        lines.append("tagline = " + clean(data["tagline"]))
    lines += ["engine = " + engine, "bank = " + bank, "title = " + clean(data["title"]),
              "about = " + clean(data["about"])]
    for layer in ("main", "alt"):
        lines += ["", "[%s]" % layer]
        for c in nebinfo.CONTROLS:
            label = data["labels"].get((layer, c)) or data["bold"].get((layer, c))
            desc = data["desc"].get((layer, c), "")
            if not label and desc:
                label = short(desc, [": ", "; ", ". ", " (", " — ", " – ", ", "])
            if not label and not desc:
                continue
            if label and re.match(r"^(the nebulae's |audio )?input gain$", label, re.I):
                label = "Input gain"           # alt Speed on most instruments: the firmware's own setting
            lines.append("%s = %s | %s" % (c, clean(label or ""), clean(desc)))
            for extra in ("note", "default", "led", "values"):
                v = data["extra"].get((layer, c, extra))
                if v:
                    lines.append("%s.%s = %s" % (c, extra, clean(v)))
    return "\n".join(lines) + "\n"


def wrap(text, indent="", first=None):
    first = indent if first is None else first
    return textwrap.fill(text, WIDTH, initial_indent=first, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


def help_text(key, src, text):
    out = []
    for b in blocks(text):
        if b[0] == "h":
            t = plain(b[2])
            if out:
                out.append("")
            out.append(t if b[1] > 1 else t)
            out.append(("=" if b[1] == 1 else "-" if b[1] == 2 else "~") * min(len(t), WIDTH))
        elif b[0] == "p":
            out += ["", wrap(plain(b[1]))]
        elif b[0] in ("ul", "ol"):
            out.append("")
            for n, (depth, item) in enumerate(b[1], 1):
                pad = "  " * (depth // 2)
                mark = "- " if b[0] == "ul" else "%d. " % n
                out.append(wrap(plain(item), pad + " " * len(mark), pad + mark))
        elif b[0] == "code":
            out += [""] + b[1]
        elif b[0] == "table":
            header, rows = b[1], b[2]
            out.append("")
            for r in rows:
                parts = [plain(c) for c in r]
                if not any(parts):
                    continue
                s = parts[0] + (": " + parts[1] if len(parts) > 1 and parts[1] else "")
                for ci in range(2, len(parts)):
                    if parts[ci] and parts[ci] not in ("—", "-"):
                        s += "; %s: %s" % (plain(header[ci]) if ci < len(header) else "", parts[ci])
                out.append(wrap(s, "    ", "- "))
    body = "\n".join(out).strip("\n")
    return body + "\n"


INDEX = M + "00_stick.md"     # the manual's index: "| **name** | bank | What it is |"


def taglines():
    """{key: one short line} from the manual index's "What it is" column (the selector shows it under a button):
    notes in brackets dropped ("(after the Benjolin)", "(needs ...)"), a long line cut at its colon."""
    out = {}
    try:
        text = load(INDEX)
    except OSError:
        return out
    for line in text.split(chr(10)):
        if not line.startswith("|"):
            continue
        c = cells(line)
        if len(c) < 3 or not c[0].startswith("**"):
            continue
        name = re.sub(r"\(.*?\)", "", plain(c[0])).strip()
        what = re.sub(r"\s*\([^)]*\)", "", plain(c[2])).strip()
        if len(what) > 48 and ":" in what:
            what = what.split(":")[0].strip()
        out[re.sub(r"[^a-z0-9]", "", name.lower())] = what
    return out


def nicknames():
    """display/nicknames.txt (the owner's): {name: NICKNAME}."""
    out = {}
    try:
        with open(os.path.join(ROOT, "display", "nicknames.txt"), encoding="utf-8") as f:
            for ln in f:
                ln = ln.split("#", 1)[0].strip()
                if "=" in ln:
                    k, v = ln.split("=", 1)
                    if k.strip() and v.strip():
                        out[nebinfo.key_of(k.strip())] = v.strip()
    except OSError:
        pass
    return out


def build():
    files = {}
    nicks = nicknames()
    tags = taglines()
    for key, engine, bank, src, aliases in INSTRUMENTS:
        text = load(src)
        data = parse(text)
        data["nickname"] = nicks.get(key, key.upper().replace("_", " "))
        data["tagline"] = tags.get(re.sub(r"[^a-z0-9]", "", key.lower()), "")
        files[key + ".map.txt"] = map_text(key, engine, bank, aliases, src, data)
        files[key + ".help.txt"] = help_text(key, src, text)
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="compare display/info/ with the guides, change nothing")
    ap.add_argument("--show", help="print one instrument's map file")
    a = ap.parse_args()
    files = build()
    if a.show:
        sys.stdout.write(files[a.show + ".map.txt"])
        return 0
    have = set(f for f in os.listdir(OUT) if f.endswith(".txt") and f != "README.txt") if os.path.isdir(OUT) else set()
    if a.check:
        bad = []
        for fn, text in sorted(files.items()):
            p = os.path.join(OUT, fn)
            if not os.path.isfile(p) or open(p, encoding="utf-8").read() != text:     # any line endings
                bad.append("differs or missing: " + fn)
        bad += ["not from a guide: " + fn for fn in sorted(have - set(files))]
        for b in bad:
            print(b)
        print("%d files, %s" % (len(files), "OK" if not bad else "%d problems" % len(bad)))
        return 1 if bad else 0
    os.makedirs(OUT, exist_ok=True)
    for fn in sorted(have - set(files)):
        os.remove(os.path.join(OUT, fn))
    for fn, text in files.items():
        with open(os.path.join(OUT, fn), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("%d instruments, %d files in %s" % (len(INSTRUMENTS), len(files), os.path.relpath(OUT, ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
