"""Instrument specifications loaded from ensemble.yaml."""
from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import yaml
from music21 import clef as m21clef
from music21 import instrument as m21instrument
from music21 import interval as m21interval
from music21 import pitch as m21pitch

CLEFS = {"treble": m21clef.TrebleClef, "bass": m21clef.BassClef, "alto": m21clef.AltoClef,
         "tenor": m21clef.TenorClef}


@dataclass(frozen=True)
class InstrumentSpec:
    name: str
    m21: str
    clef: str
    low: m21pitch.Pitch
    high: m21pitch.Pitch
    transposition: str | None   # written -> sounding interval, e.g. "M-2"
    label: str

    def in_range(self, p: m21pitch.Pitch) -> bool:
        return self.low.ps <= p.ps <= self.high.ps

    def make_instrument(self) -> m21instrument.Instrument:
        inst = getattr(m21instrument, self.m21)()
        inst.partName = self.label
        inst.partAbbreviation = None
        inst.transposition = m21interval.Interval(self.transposition) if self.transposition else None
        return inst

    def make_clef(self) -> m21clef.Clef:
        return CLEFS[self.clef]()


def _spec(name: str, d: dict) -> InstrumentSpec:
    lo, hi = d["range"]
    return InstrumentSpec(name=name, m21=d["m21"], clef=d["clef"],
                          low=m21pitch.Pitch(lo), high=m21pitch.Pitch(hi),
                          transposition=d.get("transposition"), label=d.get("label", name))


def load_ensemble(path: str | Path | None = None,
                  overrides: dict | None = None) -> dict[str, InstrumentSpec]:
    """Ordered dict name -> spec (score order). `overrides` patches fields per instrument."""
    if path is None:
        text = resources.files("salieri").joinpath("data/ensemble.yaml").read_text("utf-8")
    else:
        text = Path(path).read_text("utf-8")
    raw = yaml.safe_load(text)["instruments"]
    for name, patch in (overrides or {}).items():
        if name not in raw:
            raise KeyError(f"ensemble override for unknown instrument {name!r}")
        raw[name] = {**raw[name], **patch}
    return {name: _spec(name, d) for name, d in raw.items()}
