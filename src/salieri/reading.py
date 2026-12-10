"""Reading of a piano score: measures, lines, figuration layer and harmony windows.

v0 heuristics (always shown to the user and correctable, PROJECT.md §5):
- melody = skyline of the right hand (highest pitch at each onset, made monophonic)
- bass   = lowest left-hand pitch at each onset (made monophonic)
- lh     = every left-hand note: the figuration layer
- harmony per window (default: the beat of the time signature, e.g. a dotted minim in 6/4):
  pitches weighted by sounding time, root by music21. The left hand is taken as the carrier of
  the harmony when it has at least two distinct pitch classes in the window (so melodic passing
  and neighbour notes do not change the chord); otherwise both hands are used.
"""
from __future__ import annotations

import copy
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from music21 import chord as m21chord
from music21 import converter, stream
from music21.common.numberTools import opFrac
from fractions import Fraction

from .events import Event
from .marks import Marks, read_marks


@dataclass
class MeasureInfo:
    number: int
    start: float
    end: float


@dataclass
class HarmonyWindow:
    start: float
    end: float
    pitches: tuple            # distinct pitches sounding (spelling kept), low to high
    root: object              # music21 Pitch or None
    bass: object              # lowest pitch or None

    @property
    def name(self) -> str:
        if not self.pitches:
            return "rest"
        return m21chord.Chord(list(self.pitches)).pitchedCommonName


@dataclass
class Reading:
    measures: list[MeasureInfo]
    lines: dict[str, list[Event]]
    harmony: list[HarmonyWindow]
    key: object
    time_signature: object
    window: float
    notes: list[str] = field(default_factory=list)   # warnings for the user
    marks: Marks = field(default_factory=Marks)      # the composer's dynamics, hairpins, ...

    def position(self, pos, edge: str) -> float:
        """Absolute offset of a bar position.

        pos: int bar number, or [bar, beat_offset] (quarter lengths from the bar's start).
        edge: 'start' or 'end' -- for a plain int, the bar's start or end; for
        [bar, offset] both mean that exact point (an end point is exclusive).
        """
        nums = {m.number: m for m in self.measures}
        bar, off = (pos, None) if isinstance(pos, int) else (int(pos[0]), opFrac(Fraction(str(pos[1]))))
        if bar not in nums:
            raise KeyError(f"bar {bar} not in score (bars {self.measures[0].number}-"
                           f"{self.measures[-1].number})")
        m = nums[bar]
        if off is None:
            return m.start if edge == "start" else m.end
        if not 0 <= off < m.end - m.start + 1e-9:
            raise ValueError(f"offset {off} outside bar {bar}")
        return opFrac(m.start + off)

    def bar_span(self, first, last) -> tuple[float, float]:
        start = self.position(first, "start")
        end = self.measures[-1].end if last is None else self.position(last, "end")
        if end <= start:
            raise ValueError(f"empty span {first}..{last}")
        return start, end

    def windows_in(self, start: float, end: float) -> list[HarmonyWindow]:
        return [w for w in self.harmony if start <= w.start < end]


def _events(part: stream.Stream) -> tuple[list[Event], int]:
    """Absolute-offset events of a part (ties merged); grace notes skipped and counted."""
    flat = part.flatten()
    raw, graces = [], 0
    for n in flat.notes:
        if n.duration.isGrace or n.quarterLength == 0:
            graces += 1
            continue
        t = opFrac(n.getOffsetBySite(flat))
        ttype = n.tie.type if n.tie is not None else None
        for p in n.pitches:
            pt = p.tie.type if getattr(p, "tie", None) is not None else ttype
            raw.append((t, opFrac(n.quarterLength), copy.deepcopy(p), pt))
    # merge ties ourselves: music21's stripTies misses 'continue' inside multi-voice bars
    raw.sort(key=lambda x: x[0])
    open_ties: dict[str, list] = {}
    out = []
    for t, d, p, tt in raw:
        k = p.nameWithOctave
        if tt in ("continue", "stop") and k in open_ties and abs(open_ties[k][0] + open_ties[k][1] - t) < 1e-6:
            open_ties[k][1] = opFrac(open_ties[k][1] + d)
            if tt == "stop":
                del open_ties[k]
            continue
        rec = [t, d, p]
        out.append(rec)
        if tt in ("start", "continue"):
            open_ties[k] = rec
    out = [Event(t, d, (p,)) for t, d, p in out]
    # a key notated in two voices at the same onset (e.g. a held tenor note shared with an
    # arpeggio) is played once: keep one copy, with the longer duration
    best: dict[tuple, Event] = {}
    for e in out:
        for p in e.pitches:
            k = (e.offset, p.nameWithOctave)
            if k not in best or e.dur > best[k].dur:
                best[k] = Event(e.offset, e.dur, (p,))
    merged: dict[tuple, Event] = {}
    for (t, _), e in best.items():
        k = (t, e.dur)
        merged[k] = Event(t, e.dur, merged[k].pitches + e.pitches) if k in merged else e
    out = sorted(merged.values(), key=lambda e: (e.offset, min(p.ps for p in e.pitches)))
    return out, graces


def _monophonic(events: list[Event], pick) -> list[Event]:
    """Outer line (pick=max: skyline melody, pick=min: bass).

    A held outer note keeps the line while inner voices move under (or over) it: new onsets
    that are not beyond the held note are ignored until it ends.
    """
    by_onset: dict[float, list[Event]] = defaultdict(list)
    for e in events:
        by_onset[e.offset].append(e)
    beyond = (lambda a, b: a > b) if pick is max else (lambda a, b: a < b)
    chosen = []                       # [onset, natural end, pitch]
    for t in sorted(by_onset):
        cands = [(p, e) for e in by_onset[t] for p in e.pitches]
        p, e = pick(cands, key=lambda pe: pe[0].ps)
        if chosen:
            prev = chosen[-1]
            if prev[1] > t + 1e-9 and not beyond(p.ps, prev[2].ps):
                continue              # held outer note still sounding: keep it
        chosen.append([t, opFrac(t + e.dur), copy.deepcopy(p)])
    line = []
    for i, (t, end, p) in enumerate(chosen):
        if i + 1 < len(chosen):
            end = min(end, chosen[i + 1][0])
        line.append(Event(t, opFrac(end - t), (p,)))
    return line


def _harmony(lh_events: list[Event], rh_events: list[Event], start: float, end: float,
             window: float):
    wins = []
    t = start
    while t < end - 1e-9:
        w_end = opFrac(min(t + window, end))
        lh_pcs = {p.pitchClass for e in lh_events
                  if min(e.end, w_end) - max(e.offset, t) > 1e-9 for p in e.pitches}
        source = lh_events if len(lh_pcs) >= 2 else lh_events + rh_events
        weight: dict[str, float] = defaultdict(float)
        rep = {}
        for e in source:
            ov = min(e.end, w_end) - max(e.offset, t)
            if ov > 1e-9:
                for p in e.pitches:
                    weight[p.nameWithOctave] += float(ov)
                    rep[p.nameWithOctave] = p
        if weight:
            total = sum(weight.values())
            kept = [rep[k] for k, v in weight.items() if v >= 0.05 * total]
            kept.sort(key=lambda p: p.ps)
            root = m21chord.Chord(kept).root()
            wins.append(HarmonyWindow(t, w_end, tuple(kept), root, kept[0]))
        else:
            wins.append(HarmonyWindow(t, w_end, (), None, None))
        t = w_end
    return wins


def read_score(source, rh: int = 0, lh: int = -1, window: float | None = None,
               marks: Marks | None = None) -> Reading:
    """Read a piano score (path or music21 Score). rh/lh index score.parts.

    The composer's markings are read from the MusicXML when `source` is a path (or passed in
    as `marks`); a Score object alone carries none.
    """
    if marks is None:
        marks = read_marks(source) if isinstance(source, (str, Path)) else Marks()
    score = converter.parse(str(source)) if isinstance(source, (str, Path)) else source
    parts = list(score.parts)
    if len(parts) < 2:
        raise ValueError(f"expected a two-staff piano score, found {len(parts)} part(s)")
    rh_part, lh_part = parts[rh], parts[lh]
    measures = []
    for m in rh_part.getElementsByClass(stream.Measure):
        start = opFrac(m.getOffsetInHierarchy(rh_part))
        length = opFrac(m.barDuration.quarterLength - m.paddingLeft - m.paddingRight)
        if m.highestTime > length:      # incomplete/irregular bar: trust contents
            length = opFrac(m.highestTime)
        measures.append(MeasureInfo(m.number, start, opFrac(start + length)))
    ts = rh_part.recurse().getElementsByClass("TimeSignature").first()
    win = opFrac(window or (ts.beatDuration.quarterLength if ts else 1.0))
    rh_ev, g1 = _events(rh_part)
    lh_ev, g2 = _events(lh_part)
    notes = []
    if g1 + g2:
        notes.append(f"{g1 + g2} grace note(s) skipped in v0 reading")
    lines = {"melody": _monophonic(rh_ev, max), "bass": _monophonic(lh_ev, min), "lh": lh_ev,
             "rh": rh_ev}
    harmony = _harmony(lh_ev, rh_ev, measures[0].start, measures[-1].end, win)
    key = score.analyze("key")
    if len(marks):
        notes.append(f"markings: {len(marks.dynamics)} dynamics, {len(marks.hairpins)} hairpins, "
                     f"{len(marks.slurs)} slurs, {len(marks.pedal)} pedal marks, "
                     f"{len(marks.texts)} text marks")
    return Reading(measures, lines, harmony, key, ts, win, notes, marks)


def _beat(x, m) -> str:
    """Offset inside bar m as an exact quarter-note string ('3', '9/2', '25/11')."""
    return str(Fraction(x - m.start).limit_denominator(10**6))


def _bar_marks(marks: Marks, m: MeasureInfo) -> dict:
    """The composer's markings that start in bar m, compactly (beat offsets in quarters)."""
    mk = marks.in_span(m.start, m.end)
    out = {}
    starts = lambda xs: [x for x in xs if m.start <= x.start < m.end]
    if mk.dynamics:
        out["dynamics"] = [f"{d.text} @{_beat(d.offset, m)} {d.staff}" for d in mk.dynamics]
    hp = starts(mk.hairpins)
    if hp:
        out["hairpins"] = [f"{'<' if h.kind == 'cresc' else '>'} {_beat(h.start, m)}..{_beat(h.end, m)}"
                           f" {h.staff}" for h in hp]
    if mk.texts:
        out["texts"] = [f"{x.text} @{_beat(x.offset, m)} {x.staff}" for x in mk.texts]
    sl = [s for s in starts(mk.slurs) if s.end > s.start]
    if sl:
        out["slurs"] = [f"{_beat(s.start, m)}..{_beat(s.end, m)} {s.staff}" for s in sl]
    pd = starts(mk.pedal)
    if pd:
        out["pedal"] = [f"{_beat(s.start, m)}..{_beat(s.end, m)}" for s in pd]
    return out


def reading_to_yaml(r: Reading, path: str | Path | None = None) -> str:
    """Human-readable summary per bar, for review and correction."""
    bars = []
    for m in r.measures:
        wins = [w for w in r.harmony if m.start <= w.start < m.end]
        mel = [e for e in r.lines["melody"] if m.start <= e.offset < m.end]
        bars.append({
            "bar": m.number,
            "harmony": [{"beat_offset": round(w.start - m.start, 3),
                         "root": w.root.name if w.root else None,
                         "bass": w.bass.nameWithOctave if w.bass else None,
                         "chord": w.name} for w in wins],
            "melody": " ".join(e.pitches[0].nameWithOctave for e in mel),
        })
        bars[-1].update(_bar_marks(r.marks, m))
    doc = {"key_estimate": str(r.key), "time_signature": r.time_signature.ratioString
           if r.time_signature else None, "harmony_window": r.window,
           "notes": r.notes, "landmarks": {}, "bars": bars}
    text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100)
    if path:
        Path(path).write_text(text, "utf-8")
    return text
