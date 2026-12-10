"""Execute confirmed directives against a reading and build the orchestral score."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from music21 import (articulations, chord, dynamics, expressions, layout, metadata, note, spanner,
                     stream, tie)

from .checker import check_ranges
from .directives import Directives, DirectiveError
from .events import Event
from .expression import RULES, gesture_meta, shape_part
from .gestures import REALISERS
from .reading import Reading, read_score

TECHNIQUE_TEXT = {"con_sord": "con sord.", "pizz": "pizz.", "arco": "arco"}
ARTICULATION_CLS = {"staccato": articulations.Staccato, "tenuto": articulations.Tenuto,
                    "accent": articulations.Accent}
FAMILIES = [("Flute", "Oboe", "Clarinet", "Bassoon"), ("Horn", "Trumpet"), ("Timpani",),
            ("Violin", "Viola", "Violoncello", "Contrabass")]
EPS = 1e-6


@dataclass
class Report:
    piece: str
    sections: list[dict] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    range_problems: list[str] = field(default_factory=list)
    reading_notes: list[str] = field(default_factory=list)
    executor_notes: list[str] = field(default_factory=list)
    expression: list[str] = field(default_factory=list)

    def markdown(self) -> str:
        lines = [f"# Report — {self.piece}", ""]
        if self.executor_notes:
            lines += ["## Defaults and flags (executor)", *[f"- {n}" for n in self.executor_notes], ""]
        if self.reading_notes:
            lines += ["## Reading notes", *[f"- {n}" for n in self.reading_notes], ""]
        if self.expression:
            lines += ["## Expression (from the composer's markings)",
                      *[f"- {n}" for n in self.expression], ""]
        lines += ["## Sections"]
        for s in self.sections:
            lines += [f"### Bars {s['bars']} — {s['label']}", *[f"- {x}" for x in s["log"]], ""]
        lines += ["## Checker", "### Monophony conflicts (earlier note shortened)",
                  *([f"- {c}" for c in self.conflicts] or ["- none"]), "",
                  "### Range problems", *([f"- {p}" for p in self.range_problems] or ["- none"]), ""]
        return "\n".join(lines)


def _bar_of(reading: Reading):
    def f(t):
        for m in reading.measures:
            if m.start - EPS <= t < m.end - EPS:
                return m.number
        return reading.measures[-1].number
    return f


def _merge_part(events: list[Event], inst: str, bar_of, conflicts: list[str]) -> list[Event]:
    """One voice per instrument: same-onset events become chords; overlaps are truncated."""
    out: list[Event] = []
    for e in sorted(events, key=lambda e: e.offset):
        if out and abs(out[-1].offset - e.offset) < EPS:
            prev = out[-1]
            names = {p.nameWithOctave for p in prev.pitches}
            pitches = prev.pitches + tuple(p for p in e.pitches if p.nameWithOctave not in names)
            if abs(prev.dur - e.dur) > EPS:
                conflicts.append(f"{inst} bar {bar_of(e.offset)}: chord of unequal lengths, "
                                 f"using the shorter")
            out[-1] = Event(prev.offset, min(prev.dur, e.dur), pitches, {**e.marks, **prev.marks})
        elif out and out[-1].end > e.offset + EPS:
            conflicts.append(f"{inst} bar {bar_of(e.offset)}: overlap, earlier note shortened")
            prev = out[-1]
            out[-1] = Event(prev.offset, e.offset - prev.offset, prev.pitches, prev.marks)
            out.append(e)
        else:
            out.append(e)
    return out


def _skeleton(src_part: stream.Part, spec, keep: set[int]) -> stream.Part:
    """Empty measures for the kept bars, carrying the latest key/time signature into the first."""
    part = stream.Part(id=spec.name)
    part.insert(0, spec.make_instrument())
    current = {}
    first = True
    for m in src_part.getElementsByClass(stream.Measure):
        for el in m.getElementsByClass(("TimeSignature", "KeySignature")):
            current[type(el).__name__] = el
        if m.number not in keep:
            continue
        nm = stream.Measure(number=m.number)
        nm.paddingLeft = m.paddingLeft
        if first:
            nm.insert(0, spec.make_clef())
            for el in current.values():
                nm.insert(0, copy.deepcopy(el))
            first = False
        else:
            for el in m.getElementsByClass(("TimeSignature", "KeySignature")):
                nm.insert(0, copy.deepcopy(el))
        part.append(nm)
    return part


def _fresh(p):
    """Copy a pitch and clear accidental display flags so notation is recomputed per part."""
    q = copy.deepcopy(p)
    if q.accidental is not None:
        q.accidental.displayStatus = None
        q.accidental.displayType = "normal"
    return q


def _make(pitches, ql):
    n = note.Note(_fresh(pitches[0])) if len(pitches) == 1 else \
        chord.Chord([_fresh(p) for p in pitches])
    n.quarterLength = ql
    return n


def _place(part: stream.Part, reading: Reading, events: list[Event], shape=None):
    measures = list(part.getElementsByClass(stream.Measure))
    kept = {m.number for m in measures}
    info = {m.number: m for m in reading.measures}
    filled: dict[int, list[tuple[float, float]]] = {m.number: [] for m in measures}
    placed: dict[float, list] = {}        # event onset -> its notes (tied pieces)

    def at(t):
        """(measure, local offset) of absolute offset t among the kept measures."""
        for m in measures:
            mi = info[m.number]
            if mi.start - EPS <= t < mi.end - EPS:
                return m, t - mi.start
        m = measures[-1]
        return m, info[m.number].end - info[m.number].start

    for e in events:
        pieces = [(mi, max(e.offset, mi.start), min(e.end, mi.end)) for mi in reading.measures
                  if mi.number in kept and mi.start < e.end - EPS and mi.end > e.offset + EPS]
        for k, (mi, a, b) in enumerate(pieces):
            m = next(x for x in measures if x.number == mi.number)
            n = _make(e.pitches, b - a)
            if len(pieces) > 1:
                n.tie = tie.Tie("start" if k == 0 else "stop" if k == len(pieces) - 1 else "continue")
            local = a - mi.start
            placed.setdefault(float(e.offset), []).append(n)
            if k == 0:
                if shape is not None and e.offset in shape.dynamics:
                    words = shape.dynamics[e.offset].split()
                    m.insert(local, dynamics.Dynamic(words[0]))
                    if len(words) > 1:    # "fz p": accent on the attack, level just after
                        m2, local2 = at(e.offset + min(1.0, e.dur / 2))
                        m2.insert(local2, dynamics.Dynamic(words[1]))
                elif "dynamic" in e.marks:
                    m.insert(local, dynamics.Dynamic(e.marks["dynamic"]))
                if "technique" in e.marks:
                    m.insert(local, expressions.TextExpression(TECHNIQUE_TEXT[e.marks["technique"]]))
                if "articulation" in e.marks:
                    n.articulations.append(ARTICULATION_CLS[e.marks["articulation"]]())
            m.insert(local, n)
            filled[mi.number].append((local, b - a))
    for m in measures:
        mi = info[m.number]
        length = mi.end - mi.start
        spans = sorted(filled[m.number])
        if not spans:
            r = note.Rest(quarterLength=length)
            r.fullMeasure = True
            m.insert(0, r)
            continue
        t = 0.0
        for a, d in spans:
            if a > t + EPS:
                m.insert(t, note.Rest(quarterLength=a - t))
            t = max(t, a + d)
        if t < length - EPS:
            m.insert(t, note.Rest(quarterLength=length - t))
    if shape is not None:
        for a, b, kind in shape.hairpins:
            anchors = []
            for t in (a, b):
                m, local = at(t)
                sa = spanner.SpannerAnchor()
                m.insert(local, sa)
                anchors.append(sa)
            cls = dynamics.Crescendo if kind == "cresc" else dynamics.Diminuendo
            part.insert(0, cls(*anchors))
        for a, b in shape.slurs:
            first, last = placed.get(float(a)), placed.get(float(b))
            if first and last:
                part.insert(0, spanner.Slur(first[0], last[-1]))
        for t, text in shape.texts:
            m, local = at(t)
            te = expressions.TextExpression(text)
            te.style.fontStyle = "italic"
            m.insert(local, te)
    # measures were appended while empty, so fix their offsets now that they have content
    for m in measures:
        part.setElementOffset(m, info[m.number].start)
    part.coreElementsChanged()


def arrange(source, directives: Directives, reading: Reading | None = None,
            title: str | None = None) -> tuple[stream.Score, Report]:
    """Return (score at sounding pitch, report). `source` is a path or a music21 Score."""
    if not directives.executable:
        raise DirectiveError("directives are not executable: status must be 'confirmed' and "
                             "all bars must be integers")
    from music21 import converter
    score_in = converter.parse(str(source)) if not isinstance(source, stream.Score) else source
    if reading is None:
        from .marks import Marks, read_marks
        marks = Marks() if isinstance(source, stream.Score) else read_marks(source)
        reading = read_score(score_in, marks=marks)
    bar_of = _bar_of(reading)
    report = Report(directives.piece, reading_notes=list(reading.notes),
                    executor_notes=list(directives.notes or []))
    material: dict[str, list[Event]] = {}
    marks = reading.marks
    shaping = bool(marks.dynamics or marks.hairpins)
    meta = {}
    for s in directives.sections:
        start, end = reading.bar_span(s.first, s.last)
        log = []
        for g in s.gestures:
            out, glog = REALISERS[g["type"]](g, start, end, reading, directives.key,
                                             directives.ensemble)
            log += glog
            gid = len(meta)
            onsets = [e.offset for ev in out.values() for e in ev]
            meta[gid] = gesture_meta(g, min(onsets) if onsets else start, marks)
            for inst, ev in out.items():
                if shaping:   # dynamics come from the composer's markings, see expression.py
                    ev = [Event(e.offset, e.dur, e.pitches,
                                {**{k: v for k, v in e.marks.items() if k != "dynamic"}, "_g": gid})
                          for e in ev]
                material.setdefault(inst, []).extend(ev)
        fmt = lambda b: "end" if b is None else (str(b) if isinstance(b, int) else f"{b[0]} beat+{b[1]}")
        report.sections.append({"bars": f"{fmt(s.first)}–{fmt(s.last)}",
                                "label": s.label, "log": log})
    for inst in material:
        material[inst] = _merge_part(material[inst], inst, bar_of, report.conflicts)
    report.range_problems = check_ranges(material, directives.ensemble, bar_of)

    # trim the score to the bars this round covers
    spans = [reading.bar_span(s.first, s.last) for s in directives.sections]
    lo, hi = min(a for a, _ in spans), max(b for _, b in spans)
    keep = {m.number for m in reading.measures if m.start < hi - EPS and m.end > lo + EPS}
    src_part = list(score_in.parts)[0]
    out = stream.Score()
    out.insert(0, metadata.Metadata(title=title or directives.piece, composer="arr. Salieri"))
    shapes = {}
    if shaping:
        bar_len = reading.time_signature.barDuration.quarterLength if reading.time_signature else 4.0
        report.expression += RULES
        for name in directives.ensemble:
            if name in material:
                shapes[name] = shape_part(name, material[name], meta, marks, bar_len,
                                          reading.window, bar_of)
                report.expression += shapes[name].log
    parts = {}
    for name in directives.ensemble:
        if name not in material:
            continue
        p = _skeleton(src_part, directives.ensemble[name], keep)
        _place(p, reading, material[name], shapes.get(name))
        p.atSoundingPitch = True
        parts[name] = p
        out.insert(0, p)
    for fam in FAMILIES:
        grp = [p for n, p in parts.items() if directives.ensemble[n].m21.startswith(fam)]
        if grp:
            out.insert(0, layout.StaffGroup(grp, symbol="bracket", barTogether=True))
    out.atSoundingPitch = True
    return out, report
