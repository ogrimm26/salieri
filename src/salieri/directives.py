"""Directive files: the confirmed interpretation of a dictation (PROJECT.md §5)."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import yaml
from music21 import key as m21key

from .ensemble import InstrumentSpec, load_ensemble

GESTURE_TYPES = {"line", "bass_pulse", "figuration", "pedal", "sustain_chords"}
STATUSES = {"draft", "confirmed"}


class DirectiveError(ValueError):
    pass


@dataclass
class Section:
    first: int | list | str     # bar, [bar, beat_offset] or "TBD"
    last: int | list | str | None   # None = to the end; [bar, offset] = exclusive end point
    label: str
    gestures: list[dict]


@dataclass
class Directives:
    piece: str
    status: str
    key: m21key.Key
    sections: list[Section]
    ensemble: dict[str, InstrumentSpec]
    notes: list[str] = None     # executor's defaults and flags, copied into the report

    @property
    def executable(self) -> bool:
        return self.status == "confirmed" and all(
            s.first != "TBD" and s.last != "TBD" for s in self.sections)

    def instruments_used(self) -> list[str]:
        used = {i for s in self.sections for g in s.gestures for i in _targets(g)}
        return [n for n in self.ensemble if n in used]


def _targets(g: dict) -> list[str]:
    if "split" in g:
        return [g["split"]["below"], g["split"]["above"]]
    t = g.get("to", [])
    return [t] if isinstance(t, str) else list(t)


def _is_fraction(x) -> bool:
    try:
        Fraction(str(x))
        return isinstance(x, str)
    except ValueError:
        return False


def _parse_key(text: str) -> m21key.Key:
    parts = str(text).split()
    if len(parts) != 2 or parts[1] not in ("major", "minor"):
        raise DirectiveError(f"key must look like 'B- minor', got {text!r}")
    return m21key.Key(parts[0], parts[1])


def load_directives(path: str | Path) -> Directives:
    doc = yaml.safe_load(Path(path).read_text("utf-8"))
    status = doc.get("status", "draft")
    if status not in STATUSES:
        raise DirectiveError(f"status must be one of {sorted(STATUSES)}")
    ens = load_ensemble(overrides=doc.get("ensemble_overrides") or {})
    sections = []
    for i, s in enumerate(doc.get("sections", []), 1):
        bars = s.get("bars")
        if not (isinstance(bars, list) and len(bars) == 2):
            raise DirectiveError(f"section {i}: bars must be [first, last]")
        first, last = bars
        for b in (first, last):
            ok = isinstance(b, int) or b is None or b == "TBD" or (
                isinstance(b, list) and len(b) == 2 and isinstance(b[0], int)
                and (isinstance(b[1], (int, float)) or _is_fraction(b[1])))
            if not ok:
                raise DirectiveError(f"section {i}: bar {b!r} must be an integer, "
                                     f"[bar, beat_offset], null or TBD")
        if first is None:
            raise DirectiveError(f"section {i}: first bar cannot be null")
        if "TBD" in (first, last) and status == "confirmed":
            raise DirectiveError(f"section {i}: confirmed directives cannot contain TBD bars")
        for j, g in enumerate(s.get("gestures", []), 1):
            if g.get("type") not in GESTURE_TYPES:
                raise DirectiveError(f"section {i} gesture {j}: unknown type {g.get('type')!r}; "
                                     f"known: {sorted(GESTURE_TYPES)}")
            for inst in _targets(g):
                if inst not in ens:
                    raise DirectiveError(f"section {i} gesture {j}: unknown instrument {inst!r}")
        sections.append(Section(first, last, s.get("label", ""), list(s.get("gestures", []))))
    return Directives(doc.get("piece", ""), status, _parse_key(doc["key"]), sections, ens,
                      list(doc.get("notes") or []))
