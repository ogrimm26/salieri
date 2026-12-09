"""Checks on realised material (sounding pitch)."""
from __future__ import annotations

from .ensemble import InstrumentSpec
from .events import Event


def check_ranges(material: dict[str, list[Event]], ens: dict[str, InstrumentSpec],
                 bar_of) -> list[str]:
    problems = []
    for inst, events in material.items():
        spec = ens[inst]
        for e in events:
            for p in e.pitches:
                if not spec.in_range(p):
                    problems.append(f"{inst} bar {bar_of(e.offset)}: {p.nameWithOctave} outside "
                                    f"{spec.low.nameWithOctave}-{spec.high.nameWithOctave}")
    return problems
