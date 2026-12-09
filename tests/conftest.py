"""A small nocturne-like piano fixture: 6/4, B-flat minor, melody over wide LH arpeggios.

Harmony per dotted minim: bar 1 i, bar 2 V, bar 3 iv, bar 4 i.
"""
import textwrap

import pytest
from music21 import clef, key, meter, note, stream

MELODY = [[("F5", 3), ("G-5", 1), ("F5", 2)],
          [("E5", 3), ("C5", 3)],
          [("G-5", 3), ("E-5", 3)],
          [("D-5", 3), ("B-4", 3)]]
ARPS = [["B-2", "F3", "B-3", "D-4", "F4", "B-3"],
        ["F2", "C3", "F3", "A3", "C4", "A3"],
        ["E-2", "B-2", "E-3", "G-3", "B-3", "G-3"],
        ["B-2", "F3", "B-3", "D-4", "F4", "B-3"]]


def build_piano():
    rh, lh = stream.Part(id="RH"), stream.Part(id="LH")
    for i in range(4):
        mr, ml = stream.Measure(number=i + 1), stream.Measure(number=i + 1)
        if i == 0:
            mr.append([clef.TrebleClef(), key.KeySignature(-5), meter.TimeSignature("6/4")])
            ml.append([clef.BassClef(), key.KeySignature(-5), meter.TimeSignature("6/4")])
        for p, d in MELODY[i]:
            mr.append(note.Note(p, quarterLength=d))
        for p in ARPS[i] * 2:
            ml.append(note.Note(p, quarterLength=0.5))
        rh.append(mr)
        lh.append(ml)
    s = stream.Score([rh, lh])
    return s


@pytest.fixture
def piano_path(tmp_path):
    p = tmp_path / "source.musicxml"
    build_piano().write("musicxml", fp=str(p))
    return p


DIRECTIVES = textwrap.dedent("""
    piece: fixture
    status: confirmed
    key: B- minor
    sections:
      - bars: [1, 2]
        label: opening
        gestures:
          - {type: line, source: melody, to: [Clarinet 1], dynamic: p}
          - {type: bass_pulse, every: 3.0, hold: true, to: [Contrabass], dynamic: pp}
          - type: figuration
            source: lh
            split: {at: auto, below: Violoncello, above: Viola}
            technique: con_sord
            dynamic: pp
      - bars: [3, 4]
        label: strings take over
        gestures:
          - {type: line, source: melody, to: [Violin I], dynamic: p}
          - {type: figuration, source: lh, split: {at: auto, below: Violoncello, above: Viola}}
          - {type: sustain_chords, to: [Clarinet 1, Clarinet 2, Bassoon 1], dynamic: pp}
      - bars: [1, null]
        label: pedal throughout
        gestures:
          - {type: pedal, to: [Bassoon 2], pitches: {1: B-2, 5: F2}, dynamic: pp}
""")


@pytest.fixture
def directives_path(tmp_path):
    p = tmp_path / "directives.yaml"
    p.write_text(DIRECTIVES)
    return p
