"""Timed note events: the common currency between reading, gestures and arranger.

Offsets and durations are absolute quarter lengths (music21 convention, Fractions allowed).
Pitches are music21 Pitch objects so that spelling survives every step.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from music21 import pitch as m21pitch
from music21.common.numberTools import opFrac


@dataclass
class Event:
    offset: float
    dur: float
    pitches: tuple[m21pitch.Pitch, ...]
    marks: dict = field(default_factory=dict)   # dynamic, technique, articulation

    @property
    def end(self) -> float:
        return self.offset + self.dur

    def shifted(self, octaves: int) -> "Event":
        ps = []
        for p in self.pitches:
            q = copy.deepcopy(p)
            q.octave = (q.octave if q.octave is not None else q.implicitOctave) + octaves
            ps.append(q)
        return Event(self.offset, self.dur, tuple(ps), dict(self.marks))

    def with_marks(self, **marks) -> "Event":
        return Event(self.offset, self.dur, tuple(copy.deepcopy(p) for p in self.pitches),
                     {**self.marks, **marks})


def clip(events: list[Event], start: float, end: float) -> list[Event]:
    """Events whose onset lies in [start, end), truncated to end."""
    out = []
    for e in events:
        if start <= e.offset < end and end - e.offset > 1e-9:
            out.append(Event(e.offset, opFrac(min(e.dur, end - e.offset)),
                             tuple(copy.deepcopy(p) for p in e.pitches), dict(e.marks)))
    return out
