"""Performance markings of a piano source: dynamics, hairpins, slurs, pedal, text marks.

Read straight from the MusicXML (music21's importer drops the start of a hairpin or pedal mark
that is anchored between notes, so it is not used for this). Offsets are absolute quarter
lengths, Fractions, measured from the start of the first bar (the upbeat when there is one),
the same clock as `salieri.reading`.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

# ordinal scale for levels; accents (fz, sf...) are not levels
LEVELS = ["ppp", "pp", "p", "mp", "mf", "f", "ff", "fff"]
ACCENTS = {"fz", "sf", "sfz", "sffz", "rfz", "rf", "fp", "sfp", "fzp"}


@dataclass
class Dynamic:
    offset: Fraction
    staff: str                  # 'rh' or 'lh'
    text: str                   # as written, e.g. 'p', 'fz p'

    @property
    def accent(self) -> str | None:
        """The accent part of the marking (e.g. 'fz' of 'fz p'), if any."""
        return next((w for w in self.text.split() if w in ACCENTS), None)

    @property
    def level(self) -> str | None:
        """The lasting level the marking sets (e.g. 'p' of 'fz p'), if any."""
        ws = [w for w in self.text.split() if w in LEVELS]
        return ws[-1] if ws else None


@dataclass
class Span:
    start: Fraction
    end: Fraction
    staff: str
    kind: str                   # hairpin: 'cresc'/'dim'; slur: 'slur'; pedal: 'pedal'


@dataclass
class Text:
    offset: Fraction
    staff: str
    text: str


@dataclass
class Marks:
    dynamics: list[Dynamic] = field(default_factory=list)
    hairpins: list[Span] = field(default_factory=list)
    slurs: list[Span] = field(default_factory=list)
    pedal: list[Span] = field(default_factory=list)
    texts: list[Text] = field(default_factory=list)
    bars: list = field(default_factory=list)          # [(bar number, start offset)]

    def level_at(self, t, staff: str | None = None, default: str = "p") -> str:
        """The lasting dynamic level in force at offset t (latest marking at or before t)."""
        lv = default
        for d in sorted(self.dynamics, key=lambda d: d.offset):
            if d.offset > t + Fraction(1, 10**6):
                break
            if (staff is None or d.staff == staff) and d.level:
                lv = d.level
        return lv

    def in_span(self, start, end) -> "Marks":
        def keep_span(s):
            return s.start < end and s.end > start
        return Marks([d for d in self.dynamics if start <= d.offset < end],
                     [s for s in self.hairpins if keep_span(s)],
                     [s for s in self.slurs if keep_span(s)],
                     [s for s in self.pedal if keep_span(s)],
                     [x for x in self.texts if start <= x.offset < end])

    def __len__(self):
        return sum(len(x) for x in (self.dynamics, self.hairpins, self.slurs, self.pedal,
                                    self.texts))


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def read_marks(path: str | Path) -> Marks:
    """Markings of a two-staff piano MusicXML (first part = right hand, last = left hand).

    Both one-part-two-staves files and two-part files are understood.
    """
    parts = _parse(path)
    marks = Marks()
    for pi, (_, _, mk) in enumerate(parts):
        staff = "rh" if pi == 0 else "lh"
        for x in mk.dynamics + mk.texts + mk.hairpins + mk.slurs + mk.pedal:
            if x.staff in ("1", "2"):
                x.staff = "rh" if x.staff == "1" else "lh"
            elif x.staff == "":
                x.staff = staff
        marks.dynamics += mk.dynamics
        marks.texts += mk.texts
        marks.hairpins += mk.hairpins
        marks.slurs += mk.slurs
        marks.pedal += mk.pedal
    _sort(marks)
    return marks


def read_part_marks(path: str | Path) -> dict[str, Marks]:
    """Markings of every part of a MusicXML score, keyed by part name (orchestral scores)."""
    return {name: mk for _, name, mk in _parse(path)}


def _sort(marks: Marks):
    for lst in (marks.dynamics, marks.texts):
        lst.sort(key=lambda x: x.offset)
    for lst in (marks.hairpins, marks.slurs, marks.pedal):
        lst.sort(key=lambda x: (x.start, x.end))


def _parse(path) -> list[tuple[str, str, Marks]]:
    """(part id, part name, markings) per part; staff is the <staff> number or ''."""
    root = ET.parse(str(path)).getroot()
    names = {}
    for sp in root.iter():
        if _local(sp.tag) == "score-part":
            pn = next((c for c in sp if _local(c.tag) == "part-name"), None)
            names[sp.get("id")] = (pn.text or "").strip() if pn is not None else sp.get("id")
    parts = [p for p in root if _local(p.tag) == "part"]
    out = []
    for part in parts:
        marks = Marks()
        default_staff = ""
        divisions = 1
        m_start = Fraction(0)
        open_wedge: dict[str, tuple] = {}
        open_pedal: dict[str, tuple] = {}
        open_slur: dict[tuple, Fraction] = {}
        for meas in part:
            if _local(meas.tag) != "measure":
                continue
            num = meas.get("number", "")
            marks.bars.append((int(num) if num.lstrip("-").isdigit() else num, m_start))
            cur = Fraction(0)
            longest = Fraction(0)
            last_onset = Fraction(0)
            for el in meas:
                tag = _local(el.tag)
                if tag == "attributes":
                    d = el.find("divisions")
                    if d is not None:
                        divisions = int(d.text)
                elif tag == "backup":
                    cur -= Fraction(int(el.find("duration").text), divisions)
                elif tag == "forward":
                    cur += Fraction(int(el.find("duration").text), divisions)
                    longest = max(longest, cur)
                elif tag == "note":
                    grace = el.find("grace") is not None
                    is_chord = el.find("chord") is not None
                    dur = Fraction(0) if grace or el.find("duration") is None else \
                        Fraction(int(el.find("duration").text), divisions)
                    onset = last_onset if is_chord else cur
                    st_el = el.find("staff")
                    staff = default_staff if st_el is None else st_el.text.strip()
                    for sl in el.iter():
                        if _local(sl.tag) != "slur":
                            continue
                        k = (staff, sl.get("number", "1"))
                        if sl.get("type") == "start":
                            open_slur[k] = m_start + onset
                        elif sl.get("type") == "stop" and k in open_slur:
                            marks.slurs.append(Span(open_slur.pop(k), m_start + onset + dur,
                                                    staff, "slur"))
                    if not is_chord:
                        last_onset = cur
                        cur += dur
                        longest = max(longest, cur)
                elif tag == "direction":
                    off = el.find("offset")
                    at = m_start + cur + (Fraction(int(off.text), divisions) if off is not None else 0)
                    st_el = el.find("staff")
                    staff = default_staff if st_el is None else st_el.text.strip()
                    for dt in el.findall("direction-type"):
                        for item in dt:
                            it = _local(item.tag)
                            if it == "dynamics":
                                words = []
                                for d in item:
                                    words.append((d.text or "").strip() if _local(d.tag) == "other-dynamics"
                                                 else _local(d.tag))
                                marks.dynamics.append(Dynamic(at, staff, " ".join(w for w in words if w)))
                            elif it == "words" and (item.text or "").strip():
                                marks.texts.append(Text(at, staff, item.text.strip()))
                            elif it == "wedge":
                                n = (staff, item.get("number", "1"))
                                if item.get("type") in ("crescendo", "diminuendo"):
                                    open_wedge[n] = (at, "cresc" if item.get("type") == "crescendo" else "dim")
                                elif item.get("type") == "stop" and n in open_wedge:
                                    t0, kind = open_wedge.pop(n)
                                    marks.hairpins.append(Span(t0, at, staff, kind))
                            elif it == "pedal":
                                n = (staff, item.get("number", "1"))
                                typ = item.get("type")
                                if typ in ("stop", "change") and n in open_pedal:
                                    marks.pedal.append(Span(open_pedal.pop(n)[0], at, staff, "pedal"))
                                if typ in ("start", "change"):
                                    open_pedal[n] = (at,)
            m_start += longest
        _sort(marks)
        out.append((part.get("id"), names.get(part.get("id"), part.get("id")), marks))
    return out
