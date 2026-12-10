"""Composer's markings: reading them from MusicXML and shaping the orchestral parts."""
import subprocess
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest
from music21 import dynamics, expressions, spanner, stream

from salieri import arrange, load_directives
from salieri.marks import read_marks
from salieri.reading import read_score

from conftest import build_piano

ROOT = Path(__file__).resolve().parents[1]
CHOPIN = ROOT / "pieces" / "chopin_op9no1"


def _anchor(m, off):
    a = spanner.SpannerAnchor()
    m.insert(off, a)
    return a


@pytest.fixture
def marked_path(tmp_path):
    """The fixture piano with markings: p espress., a long cresc, a short dim, fz p, smorz., a
    left-hand slur over the first figure group."""
    s = build_piano()
    rh, lh = s.parts
    m = list(rh.getElementsByClass(stream.Measure))
    m[0].insert(0, dynamics.Dynamic("p"))
    m[0].insert(0, expressions.TextExpression("espress."))
    rh.insert(0, dynamics.Crescendo(_anchor(m[0], 0), _anchor(m[0], 3)))       # one beat: long
    rh.insert(0, dynamics.Diminuendo(_anchor(m[1], 3), _anchor(m[1], 4)))      # short
    m[2].insert(0, dynamics.Dynamic("fz p"))
    m[3].insert(0, expressions.TextExpression("smorz."))
    ln = list(lh.getElementsByClass(stream.Measure))[0].notes
    lh.insert(0, spanner.Slur(ln[0], ln[5]))
    p = tmp_path / "marked.musicxml"
    s.write("musicxml", fp=str(p))
    return p


def _part(score, label):
    return next(p for p in score.parts if p.getInstrument().partName == label)


def _dyns(part):
    f = part.flatten()
    return [(float(d.getOffsetBySite(f)), d.value) for d in f.getElementsByClass("Dynamic")]


def _wedges(part):
    out = []
    for w in part.spannerBundle.getByClass("DynamicWedge"):
        a, b = w.getFirst(), w.getLast()
        out.append((type(w).__name__, float(a.getOffsetInHierarchy(part)),
                    float(b.getOffsetInHierarchy(part))))
    return sorted(out, key=lambda x: x[1])


def _texts(part):
    return [t.content for t in part.recurse().getElementsByClass("TextExpression")]


def test_read_marks_fixture(marked_path):
    mk = read_marks(marked_path)
    assert [(d.offset, d.text, d.level, d.accent) for d in mk.dynamics] == \
        [(0, "p", "p", None), (12, "fz p", "p", "fz")]
    assert [(h.start, h.end, h.kind) for h in mk.hairpins] == [(0, 3, "cresc"), (9, 10, "dim")]
    assert [(x.offset, x.text) for x in mk.texts] == [(0, "espress."), (18, "smorz.")]
    assert [(s.start, s.end, s.staff) for s in mk.slurs] == [(0, 3, "lh")]
    assert mk.level_at(11) == "p" and mk.level_at(12) == "p"


def test_read_marks_chopin_bars_0_to_2():
    """Positions checked by hand against the Mutopia .ly (upbeat = bar 0, bar 1 starts at 3)."""
    mk = read_marks(CHOPIN / "source.musicxml")
    early = mk.in_span(0, 15)
    assert [(d.offset, d.text) for d in early.dynamics] == [(0, "p")]
    assert [(x.offset, x.text) for x in early.texts] == [(0, "espress.")]
    # bar 1: f4-\< ... f-\!  ges8-\>( f ees c-\!) ; bar 2: des2-\>( bes4-\!)
    assert [(h.start, h.end, h.kind) for h in early.hairpins] == \
        [(3, 6, "cresc"), (7, F(17, 2), "dim"), (9, 11, "dim")]
    assert (F(27), "fz p") in [(d.offset, d.text) for d in mk.dynamics]          # bar 5
    assert len(mk.dynamics) == 28 and len(mk.hairpins) == 35 and len(mk.pedal) == 138
    r = read_score(CHOPIN / "source.musicxml")
    assert r.marks.texts[1].text == "smorz." and r.marks.texts[1].offset == 42   # bar 7 beat 4


def test_shaping_from_markings(marked_path, directives_path):
    score, report = arrange(marked_path, load_directives(directives_path))
    cl1 = _part(score, "Clarinet in B♭ 1")
    # lead p at entry; at bar 3 it becomes accompaniment (sustain_chords, pp) -> pp
    assert _dyns(cl1) == [(0.0, "p"), (12.0, "pp")]
    assert _wedges(cl1) == [("Crescendo", 0.0, 3.0), ("Diminuendo", 9.0, 10.0)]
    assert "espress." in _texts(cl1) and "smorz." in _texts(cl1)
    cb = _part(score, "Contrabass")
    assert _dyns(cb) == [(0.0, "pp")]
    assert _wedges(cb) == [("Crescendo", 0.0, 3.0)]          # the short dim stays in the lead
    assert "espress." not in _texts(cb)
    vn = _part(score, "Violin I")
    assert _dyns(vn) == [(12.0, "fz"), (13.0, "p")]          # fz on the attack, p after
    assert "smorz." in _texts(vn)
    va = _part(score, "Viola")
    assert [d for _, d in _dyns(va)] == ["pp"]               # accompaniment ignores the fz
    assert "Expression (from the composer's markings)" in report.markdown()


def test_slurs_never_cross_rests(marked_path, directives_path):
    score, _ = arrange(marked_path, load_directives(directives_path))
    found = 0
    for label in ("Viola", "Violoncello"):
        part = _part(score, label)
        flat = part.flatten()
        for sl in part.spannerBundle.getByClass("Slur"):
            a = sl.getFirst().getOffsetBySite(flat)
            b = sl.getLast().getOffsetBySite(flat)
            assert b > a and a < 3
            inner = [n for n in flat.notesAndRests if a <= n.getOffsetBySite(flat) <= b]
            assert not any(n.isRest for n in inner)
            found += 1
    assert found >= 2


def test_without_markings_gesture_dynamics_are_kept(piano_path, directives_path):
    score, report = arrange(piano_path, load_directives(directives_path))
    assert _dyns(_part(score, "Clarinet in B♭ 1"))[0] == (0.0, "p")
    assert not report.expression


@pytest.mark.skipif(not (CHOPIN / "lilypond" / "events.txt").exists(), reason="no dump")
def test_chopin_marks_match_lilypond():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "verify_marks.py"),
                        str(CHOPIN / "lilypond" / "nocturne_in_b-flat_minor.ly"),
                        str(CHOPIN / "lilypond" / "events.txt"),
                        str(CHOPIN / "source.musicxml")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip().endswith("OK")


def test_diff_finds_expression_only(marked_path, piano_path, directives_path, tmp_path):
    from salieri.diff import diff_scores
    from salieri.io import DIVISIONS, write_outputs
    d = load_directives(directives_path)
    a = write_outputs(arrange(piano_path, d)[0], tmp_path / "a")["musicxml"]
    b = write_outputs(arrange(marked_path, d)[0], tmp_path / "b")["musicxml"]
    assert f"<divisions>{DIVISIONS}</divisions>" in b.read_text()
    diff = diff_scores(a, b)
    assert all("notes" not in cats for parts in diff.changes.values() for cats in parts.values())
    assert diff.count("Clarinet in B♭ 1", "hairpins") == (0, 2)
    assert diff.count("Violin I", "dynamics") == (1, 2)       # p -> fz + p
    assert 1 in diff.bars and diff.groups()[0][0] == 1
    assert not diff_scores(b, b).changes
