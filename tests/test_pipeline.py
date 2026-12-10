import pytest
from music21 import converter, pitch

from salieri import arrange, load_directives, read_score
from salieri.directives import DirectiveError
from salieri.io import to_written, write_outputs
from salieri.reading import reading_to_yaml
from salieri.render import render_pages

from conftest import ARPS, MELODY


def _part(score, label):
    return next(p for p in score.parts if p.getInstrument().partName == label)


def _sounding(part):
    flat = part.flatten()
    return [(float(n.getOffsetBySite(flat)), n.nameWithOctave) for n in flat.notes]


def test_reading_lines_and_harmony(piano_path):
    r = read_score(piano_path)
    assert [m.number for m in r.measures] == [1, 2, 3, 4]
    assert r.window == 3.0
    mel = [e.pitches[0].nameWithOctave for e in r.lines["melody"]]
    assert mel == [p for bar in MELODY for p, _ in bar]
    assert len(r.lines["lh"]) == 48
    roots = [w.root.name for w in r.harmony]
    assert roots == ["B-", "B-", "F", "F", "E-", "E-", "B-", "B-"]
    text = reading_to_yaml(r)
    assert "bar: 4" in text and "B-" in text


def test_arrangement_gestures(piano_path, directives_path):
    d = load_directives(directives_path)
    score, report = arrange(piano_path, d)
    names = [p.getInstrument().partName for p in score.parts]
    assert names == ["Clarinet in B♭ 1", "Clarinet in B♭ 2", "Bassoon 1", "Bassoon 2",
                     "Violin I", "Viola", "Violoncello", "Contrabass"]
    # contrabass: the bass note on each dotted-minim pulse of bars 1-2, held
    cb = _sounding(_part(score, "Contrabass"))
    assert cb == [(0.0, "B-2"), (3.0, "B-2"), (6.0, "F2"), (9.0, "F2")]
    # figuration split: every LH note lands in exactly one of cello/viola, cello lower
    vc = _sounding(_part(score, "Violoncello"))
    va = _sounding(_part(score, "Viola"))
    assert len(vc) + len(va) == 48
    assert max(pitch.Pitch(n).ps for _, n in vc) < min(pitch.Pitch(n).ps for _, n in va)
    # pedal: tonic, dominant at V, held through iv, tonic again
    bsn2 = _part(score, "Bassoon 2").stripTies().flatten().notes
    assert [(float(n.offset), n.nameWithOctave, n.quarterLength) for n in bsn2] == \
        [(0.0, "B-2", 6.0), (6.0, "F2", 12.0), (18.0, "B-2", 6.0)]
    # sustained winds stay below the melody and use chord tones
    r = read_score(piano_path)
    for label in ("Clarinet in B♭ 1", "Clarinet in B♭ 2", "Bassoon 1"):
        for n in _part(score, label).flatten().notes:
            if n.offset < 12:     # bars 1-2: clarinet 1 has the melody
                continue
            w = next(w for w in r.harmony if w.start <= n.offset < w.end)
            mel = min(e.pitches[0].ps for e in r.lines["melody"]
                      if e.offset < w.end and e.end > w.start)
            assert n.pitch.ps < mel - 12           # strictly below the lead's octave
            assert n.pitch.pitchClass in {p.pitchClass for p in w.pitches}
    assert report.range_problems == []
    texts = [t.content for t in _part(score, "Viola").recurse().getElementsByClass("TextExpression")]
    assert texts[0] == "con sord."
    assert "split point auto" in report.markdown()


def test_written_pitch_and_spelling(piano_path, directives_path, tmp_path):
    d = load_directives(directives_path)
    score, _ = arrange(piano_path, d)
    paths = write_outputs(score, tmp_path / "v01")
    back = converter.parse(str(paths["musicxml"]))
    cl = _part(back, "Clarinet in B♭ 1")
    ks = cl.recurse().getElementsByClass("KeySignature").first()
    assert ks.sharps == -3                      # B-flat minor -> C minor written
    first = [n.nameWithOctave for n in cl.flatten().notes][:3]
    assert first == ["G5", "A-5", "G5"]         # F5, G-5, F5 up a major second: G-flat -> A-flat
    cb = _part(back, "Contrabass").flatten().notes
    assert cb[0].nameWithOctave == "B-3"        # sounds B-flat 2, written an octave higher
    assert len(back.parts[0].getElementsByClass("Measure")) == 4


def test_draft_directives_refuse(tmp_path, piano_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: draft\nkey: B- minor\nsections:\n"
                 "  - bars: [1, TBD]\n    gestures:\n"
                 "      - {type: line, source: melody, to: [Oboe 1]}\n")
    d = load_directives(p)
    with pytest.raises(DirectiveError):
        arrange(piano_path, d)


def test_confirmed_with_tbd_rejected(tmp_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\nsections:\n"
                 "  - bars: [1, TBD]\n    gestures: []\n")
    with pytest.raises(DirectiveError):
        load_directives(p)


def test_unknown_instrument_rejected(tmp_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\nsections:\n"
                 "  - bars: [1, 2]\n    gestures:\n"
                 "      - {type: line, source: melody, to: [Sackbut]}\n")
    with pytest.raises(DirectiveError):
        load_directives(p)


def test_checker_flags_out_of_range(tmp_path, piano_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\nsections:\n"
                 "  - bars: [1, 1]\n    gestures:\n"
                 "      - {type: line, source: melody, to: [Contrabass]}\n")
    _, report = arrange(piano_path, load_directives(p))
    assert report.range_problems and "Contrabass bar 1" in report.range_problems[0]


def test_clarinet_in_a_override(tmp_path, piano_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\n"
                 "ensemble_overrides:\n  Clarinet 1: {transposition: m-3, label: Clarinet in A 1}\n"
                 "sections:\n  - bars: [1, 1]\n    gestures:\n"
                 "      - {type: line, source: melody, to: [Clarinet 1]}\n")
    score, _ = arrange(piano_path, load_directives(p))
    w = to_written(score)
    assert [n.nameWithOctave for n in w.parts[0].flatten().notes] == ["A-5", "B--5", "A-5"]


def test_render_pages(piano_path, directives_path, tmp_path):
    score, _ = arrange(piano_path, load_directives(directives_path))
    paths = write_outputs(score, tmp_path / "v01")
    pages = render_pages(paths["musicxml"])
    assert pages and all(p.stat().st_size > 10_000 for p in pages)


def test_sub_bar_positions(tmp_path, piano_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\nsections:\n"
                 "  - bars: [1, [2, 3.0]]\n    gestures:\n"
                 "      - {type: line, source: melody, to: [Oboe 1]}\n"
                 "  - bars: [[2, 3.0], 2]\n    gestures:\n"
                 "      - {type: line, source: melody, to: [Flute 1]}\n")
    score, _ = arrange(piano_path, load_directives(p))
    ob = _sounding(_part(score, "Oboe 1"))
    fl = _sounding(_part(score, "Flute 1"))
    assert ob == [(0.0, "F5"), (3.0, "G-5"), (4.0, "F5"), (6.0, "E5")]
    assert fl == [(9.0, "C5")]


def test_fold_into_range(tmp_path, piano_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\nsections:\n"
                 "  - bars: [1, 2]\n    gestures:\n"
                 "      - {type: bass_pulse, every: 3.0, octave: -2, fold: true, to: [Contrabass]}\n")
    score, report = arrange(piano_path, load_directives(p))
    cb = _sounding(_part(score, "Contrabass"))
    # B-flat 2 two octaves down = B-flat 0 -> folded to B-flat 1; F2 -> F0 -> F1
    assert [n for _, n in cb] == ["B-1", "B-1", "F1", "F1"]
    assert report.range_problems == []
    assert "folded B-0 -> B-1" in report.markdown()


def test_fraction_positions(tmp_path, piano_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\nsections:\n"
                 "  - bars: [[1, '1/3'], [1, '13/3']]\n    gestures:\n"
                 "      - {type: figuration, source: lh, to: [Viola]}\n")
    score, _ = arrange(piano_path, load_directives(p))
    va = _sounding(_part(score, "Viola"))
    assert va[0][0] == 0.5 and va[-1][0] == 4.0     # quavers from 0.5 up to (not incl.) 13/3


def test_melody_holds_over_inner_voice(tmp_path):
    from music21 import note, stream, meter
    rh = stream.Part(); lh = stream.Part()
    m = stream.Measure(number=1); m.append(meter.TimeSignature("4/4"))
    v1 = stream.Voice(); v1.append(note.Note("A-5", quarterLength=4))
    v2 = stream.Voice(); v2.append([note.Rest(quarterLength=2), note.Note("D-5"), note.Note("B-4")])
    m.insert(0, v1); m.insert(0, v2); rh.append(m)
    ml = stream.Measure(number=1); ml.append(note.Note("D-3", quarterLength=4)); lh.append(ml)
    r = read_score(stream.Score([rh, lh]))
    assert [(e.pitches[0].nameWithOctave, e.dur) for e in r.lines["melody"]] == [("A-5", 4.0)]


def test_score_trimmed_to_round(tmp_path, piano_path):
    p = tmp_path / "d.yaml"
    p.write_text("piece: x\nstatus: confirmed\nkey: B- minor\nsections:\n"
                 "  - bars: [2, 3]\n    gestures:\n"
                 "      - {type: line, source: melody, to: [Oboe 1]}\n")
    score, _ = arrange(piano_path, load_directives(p))
    nums = [m.number for m in score.parts[0].getElementsByClass("Measure")]
    assert nums == [2, 3]
    m2 = score.parts[0].getElementsByClass("Measure")[0]
    assert m2.getElementsByClass("TimeSignature") and m2.getElementsByClass("KeySignature")
