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

from .events import Event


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

    def bar_span(self, first: int, last: int | None) -> tuple[float, float]:
        nums = {m.number: m for m in self.measures}
        if first not in nums:
            raise KeyError(f"bar {first} not in score (bars {self.measures[0].number}-"
                           f"{self.measures[-1].number})")
        end_m = self.measures[-1] if last is None else nums.get(last)
        if end_m is None:
            raise KeyError(f"bar {last} not in score")
        return nums[first].start, end_m.end

    def windows_in(self, start: float, end: float) -> list[HarmonyWindow]:
        return [w for w in self.harmony if start <= w.start < end]


def _events(part: stream.Stream) -> tuple[list[Event], int]:
    """Absolute-offset events of a part (ties merged); grace notes skipped and counted."""
    flat = part.stripTies().flatten()
    out, graces = [], 0
    for n in flat.notes:
        if n.duration.isGrace or n.quarterLength == 0:
            graces += 1
            continue
        out.append(Event(float(n.getOffsetInHierarchy(flat)), n.quarterLength,
                         tuple(copy.deepcopy(p) for p in n.pitches)))
    out.sort(key=lambda e: (e.offset, min(p.ps for p in e.pitches)))
    return out, graces


def _monophonic(events: list[Event], pick) -> list[Event]:
    by_onset: dict[float, list[Event]] = defaultdict(list)
    for e in events:
        by_onset[e.offset].append(e)
    onsets = sorted(by_onset)
    line = []
    for i, t in enumerate(onsets):
        cands = [(p, e) for e in by_onset[t] for p in e.pitches]
        p, e = pick(cands, key=lambda pe: pe[0].ps)
        dur = e.dur
        if i + 1 < len(onsets):
            dur = min(dur, onsets[i + 1] - t)
        line.append(Event(t, dur, (copy.deepcopy(p),)))
    return line


def _harmony(lh_events: list[Event], rh_events: list[Event], start: float, end: float,
             window: float):
    wins = []
    t = start
    while t < end - 1e-9:
        w_end = min(t + window, end)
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


def read_score(source, rh: int = 0, lh: int = -1, window: float | None = None) -> Reading:
    """Read a piano score (path or music21 Score). rh/lh index score.parts."""
    score = converter.parse(str(source)) if isinstance(source, (str, Path)) else source
    parts = list(score.parts)
    if len(parts) < 2:
        raise ValueError(f"expected a two-staff piano score, found {len(parts)} part(s)")
    rh_part, lh_part = parts[rh], parts[lh]
    measures = []
    for m in rh_part.getElementsByClass(stream.Measure):
        start = float(m.getOffsetInHierarchy(rh_part))
        length = float(m.barDuration.quarterLength - m.paddingLeft - m.paddingRight)
        if m.highestTime > length:      # incomplete/irregular bar: trust contents
            length = float(m.highestTime)
        measures.append(MeasureInfo(m.number, start, start + length))
    ts = rh_part.recurse().getElementsByClass("TimeSignature").first()
    win = window or (float(ts.beatDuration.quarterLength) if ts else 1.0)
    rh_ev, g1 = _events(rh_part)
    lh_ev, g2 = _events(lh_part)
    notes = []
    if g1 + g2:
        notes.append(f"{g1 + g2} grace note(s) skipped in v0 reading")
    lines = {"melody": _monophonic(rh_ev, max), "bass": _monophonic(lh_ev, min), "lh": lh_ev,
             "rh": rh_ev}
    harmony = _harmony(lh_ev, rh_ev, measures[0].start, measures[-1].end, win)
    key = score.analyze("key")
    return Reading(measures, lines, harmony, key, ts, win, notes)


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
    doc = {"key_estimate": str(r.key), "time_signature": r.time_signature.ratioString
           if r.time_signature else None, "harmony_window": r.window,
           "notes": r.notes, "landmarks": {}, "bars": bars}
    text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100)
    if path:
        Path(path).write_text(text, "utf-8")
    return text
