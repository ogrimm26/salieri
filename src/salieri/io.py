"""Score input/output. Internal scores are at SOUNDING pitch; MusicXML is written at WRITTEN pitch."""
from __future__ import annotations

import copy
from pathlib import Path

from music21 import converter, defaults, stream

# MusicXML durations are integers of 1/divisions quarter; music21's default (10080) cannot hold
# 11- or 13-note tuplets (Chopin) exactly, so widen it for everything written here.
DIVISIONS = 10080 * 11 * 13


def load_score(path: str | Path) -> stream.Score:
    return converter.parse(str(path))


def to_written(score: stream.Score) -> stream.Score:
    """Concert -> written pitch by exact interval, preserving spelling (E#3 -> E#4, G-4 -> A-4).

    music21's own toWrittenPitch() is avoided: it is a no-op unless atSoundingPitch is set,
    and integer-semitone transposition elsewhere respells notes (E#3 -> F3).
    """
    w = copy.deepcopy(score)
    for p in w.parts:
        inst = p.getInstrument(returnDefault=False)
        t = inst.transposition if inst is not None else None
        if t is not None:
            up = t.reverse()
            for n in p.recurse().notes:
                for pt in n.pitches:
                    pt.transpose(up, inPlace=True)
            for ks in p.recurse().getElementsByClass("KeySignature"):
                ks.transpose(up, inPlace=True)
        p.atSoundingPitch = False
    w.atSoundingPitch = False
    return w


def write_outputs(score: stream.Score, stem: str | Path) -> dict[str, Path]:
    """Write <stem>.musicxml (written pitch) and <stem>.mid (concert pitch)."""
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    mid = stem.with_suffix(".mid")
    xml = stem.with_suffix(".musicxml")
    score.write("midi", fp=str(mid))
    old, defaults.divisionsPerQuarter = defaults.divisionsPerQuarter, DIVISIONS
    try:
        to_written(score).write("musicxml", fp=str(xml))
    finally:
        defaults.divisionsPerQuarter = old
    return {"musicxml": xml, "midi": mid}
