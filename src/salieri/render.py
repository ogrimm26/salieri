"""Score previews: MusicXML -> PNG pages via Verovio (phone-friendly)."""
from __future__ import annotations

from pathlib import Path

import cairosvg
import verovio


def render_pages(musicxml: str | Path, out_stem: str | Path | None = None,
                 width_px: int = 1400, scale: int = 40) -> list[Path]:
    musicxml = Path(musicxml)
    stem = Path(out_stem) if out_stem else musicxml.with_suffix("")
    tk = verovio.toolkit()
    tk.setOptions({"pageWidth": 2100, "pageHeight": 2970, "scale": scale,
                   "adjustPageHeight": True, "footer": "none"})
    if not tk.loadData(_plain_text(Path(musicxml).read_text("utf-8"))):
        raise RuntimeError(f"Verovio could not load {musicxml}")
    pages = []
    for i in range(1, tk.getPageCount() + 1):
        png = stem.parent / f"{stem.name}_p{i:02d}.png"
        cairosvg.svg2png(bytestring=tk.renderToSVG(i).encode(), write_to=str(png),
                         output_width=width_px, background_color="white")
        pages.append(png)
    return pages


HIGHLIGHT = "#D0021B"


def _xml_name(note_el) -> str | None:
    p = note_el.find("pitch")
    if p is None:
        return None
    alter = p.find("alter")
    a = round(float(alter.text)) if alter is not None else 0
    return p.find("step").text + ("#" * a if a > 0 else "-" * -a) + p.find("octave").text


def excerpt_xml(musicxml: str | Path, first: int, last: int, parts: list[str] | None = None,
                diff=None, title: str | None = None, marks_out: list | None = None) -> str:
    """MusicXML of bars first..last (and only `parts`, by name), edited at the XML level so
    every marking survives. With a ScoreDiff, what was added in those bars is drawn red.

    Verovio drops colour on dynamics and words, so those are returned in `marks_out` as
    (bar, staff number, tstamp, 'dynam'|'dir') for render_xml_string to colour in its MEI."""
    import copy
    import xml.etree.ElementTree as ET
    from fractions import Fraction

    from .diff import _q

    tree = ET.parse(str(musicxml))
    root = tree.getroot()
    plist = root.find("part-list")
    names = {sp.get("id"): (sp.findtext("part-name") or "").strip()
             for sp in plist.findall("score-part")}
    keep_ids = [pid for pid, n in names.items() if parts is None or n in parts]
    for child in list(plist):
        if child.tag == "part-group" or (child.tag == "score-part" and child.get("id") not in keep_ids):
            plist.remove(child)
    staff_no = 0
    beat_type = 4
    for part in root.findall("part"):
        if part.get("id") not in keep_ids:
            root.remove(part)
            continue
        staff_no += 1
        name = names[part.get("id")]
        carried: dict[str, ET.Element] = {}
        divisions = 1
        first_kept = True
        for meas in list(part.findall("measure")):
            num = int(meas.get("number")) if meas.get("number", "").lstrip("-").isdigit() else None
            attrs = meas.find("attributes")
            if attrs is not None:
                for a in attrs:
                    carried[a.tag if a.tag != "clef" else f"clef{a.get('number', '1')}"] = copy.deepcopy(a)
                if attrs.find("divisions") is not None:
                    divisions = int(attrs.findtext("divisions"))
                if attrs.find("time/beat-type") is not None:
                    beat_type = int(attrs.findtext("time/beat-type"))
            if num is None or not first <= num <= last:
                part.remove(meas)
                continue
            if first_kept:
                first_kept = False
                if attrs is None:
                    attrs = ET.Element("attributes")
                    meas.insert(0, attrs)
                have = {a.tag if a.tag != "clef" else f"clef{a.get('number', '1')}" for a in attrs}
                order = ["divisions", "key", "time", "staves", "clef1", "clef2", "transpose"]
                for k in order:
                    if k in carried and k not in have:
                        attrs.append(copy.deepcopy(carried[k]))
                attrs[:] = sorted(attrs, key=lambda a: order.index(
                    a.tag if a.tag != "clef" else f"clef{a.get('number', '1')}")
                    if (a.tag if a.tag != "clef" else f"clef{a.get('number', '1')}") in order else 99)
            if diff is None:
                continue
            added = {c: set(v[1]) for c, v in diff.changes.get(num, {}).get(name, {}).items()}
            if not added:
                continue
            note_onsets = {d.split("@", 1)[1].split("/")[0] for d in added.get("notes", ())}
            cur = last_onset = Fraction(0)
            open_red = set()
            for el in meas:
                if el.tag == "backup":
                    cur -= Fraction(int(el.findtext("duration")), divisions)
                elif el.tag == "forward":
                    cur += Fraction(int(el.findtext("duration")), divisions)
                elif el.tag == "direction":
                    here = cur + (Fraction(int(el.findtext("offset")), divisions)
                                  if el.find("offset") is not None else 0)
                    off = _q(here)
                    for dt in el.findall("direction-type"):
                        for item in dt:
                            if item.tag == "dynamics":
                                txt = " ".join((d.text or "").strip() if d.tag == "other-dynamics"
                                               else d.tag for d in item)
                                if f"{txt}@{off}" in added.get("dynamics", ()):
                                    item.set("color", HIGHLIGHT)
                                    if marks_out is not None:
                                        marks_out.append((num, staff_no, float(here) * beat_type / 4 + 1, "dynam"))
                            elif item.tag == "words":
                                if f"{(item.text or '').strip()}@{off}" in added.get("words", ()):
                                    item.set("color", HIGHLIGHT)
                                    if marks_out is not None:
                                        marks_out.append((num, staff_no, float(here) * beat_type / 4 + 1, "dir"))
                            elif item.tag == "wedge" and item.get("type") in ("crescendo", "diminuendo"):
                                sym = "<" if item.get("type") == "crescendo" else ">"
                                if any(h.startswith(f"{sym}@{off}+") for h in added.get("hairpins", ())):
                                    item.set("color", HIGHLIGHT)
                elif el.tag == "note":
                    chord = el.find("chord") is not None
                    onset = last_onset if chord else cur
                    if _q(onset) in note_onsets and el.find("pitch") is not None:
                        el.set("color", HIGHLIGHT)
                    for sl in el.iter("slur"):
                        n = sl.get("number", "1")
                        if sl.get("type") == "start" and any(
                                s.startswith(f"slur@{_q(onset)}+") for s in added.get("slurs", ())):
                            sl.set("color", HIGHLIGHT)
                            open_red.add(n)
                        elif sl.get("type") == "stop" and n in open_red:
                            sl.set("color", HIGHLIGHT)
                            open_red.discard(n)
                    if not chord and el.find("grace") is None:
                        last_onset = cur
                        cur += Fraction(int(el.findtext("duration") or 0), divisions)
    if title is not None:
        for tag in ("movement-title",):
            el = root.find(tag)
            if el is None:
                el = ET.Element(tag)
                root.insert(1, el)
            el.text = title
        work = root.find("work")
        if work is not None:
            root.remove(work)
        for cr in root.iter("credit"):
            pass
        for cr in list(root.findall("credit")):
            root.remove(cr)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def _plain_text(xml: str) -> str:
    """Verovio's text font has no ♭/♯: spell them out in names and titles."""
    return xml.replace("♭", "b").replace("♯", "#")


def _colour_mei(mei: str, marks: list) -> str:
    """Set colour on MEI <dynam>/<dir> found by (bar, staff, tstamp, kind)."""
    import re
    out, pos = [], 0
    for m in re.finditer(r'<measure\b[^>]*\bn="(-?\d+)"[^>]*>(.*?)</measure>', mei, re.S):
        bar = int(m.group(1))
        want = [(st, ts, k) for b, st, ts, k in marks if b == bar]
        body = m.group(2)
        if want:
            def fix(el):
                tag, attrs = el.group(1), el.group(2)
                st = re.search(r'\bstaff="(\d+)"', attrs)
                ts = re.search(r'\btstamp="([\d.]+)"', attrs)
                if st and ts and any(k == tag and int(st.group(1)) == s and abs(float(ts.group(1)) - t) < 1e-3
                                     for s, t, k in want) and "color=" not in attrs:
                    return f'<{tag}{attrs} color="{HIGHLIGHT}"'
                return el.group(0)
            body = re.sub(r'<(dynam|dir)(\s[^>]*?)(?=/?>)', fix, body)
        out.append(mei[pos:m.start(2)] + body)
        pos = m.end(2)
    out.append(mei[pos:])
    return "".join(out)


def render_xml_string(xml: str, png: str | Path, page_width: int = 1300, scale: int = 48,
                      width_px: int = 1080, marks: list | None = None) -> list[Path]:
    """Render a MusicXML string to PNG page(s), phone-sized by default."""
    tk = verovio.toolkit()
    tk.setOptions({"pageWidth": page_width, "pageHeight": 60000, "scale": scale,
                   "adjustPageHeight": True, "footer": "none", "header": "auto",
                   "breaks": "auto"})
    if not tk.loadData(_plain_text(xml)):
        raise RuntimeError("Verovio could not load the excerpt")
    if marks:
        tk.loadData(_colour_mei(tk.getMEI(), marks))
    png = Path(png)
    out = []
    for i in range(1, tk.getPageCount() + 1):
        p = png if tk.getPageCount() == 1 else png.with_name(f"{png.stem}_{i}{png.suffix}")
        cairosvg.svg2png(bytestring=tk.renderToSVG(i).encode(), write_to=str(p),
                         output_width=width_px, background_color="white")
        out.append(p)
    return out


def render_changes(old: str | Path, new: str | Path, out_stem: str | Path,
                   max_bars: int = 2) -> tuple[list[Path], "object"]:
    """Phone previews of the changed bars only: one image per run of at most `max_bars` bars,
    showing only the parts that changed there, additions in red. Returns (pngs, ScoreDiff)."""
    from .diff import diff_scores
    d = diff_scores(old, new)
    out_stem = Path(out_stem)
    pngs = []
    for a, b in d.groups():
        for s in range(a, b + 1, max_bars):
            e = min(s + max_bars - 1, b)
            bars = list(range(s, e + 1))
            parts = d.parts_in(bars)
            label = f"bars {s}–{e}" if e > s else f"bar {s}"
            hl = []
            xml = excerpt_xml(new, s, e, parts, d, marks_out=hl,
                              title=f"{Path(old).stem} → {Path(new).stem} · {label} · changes in red")
            pngs += render_xml_string(xml, out_stem.with_name(f"{out_stem.name}_b{s:02d}-{e:02d}.png"),
                                      marks=hl)
    return pngs, d
