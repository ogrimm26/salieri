"""M3 previews: SFZ audio rendering and changed-bars images."""
import numpy as np
import pytest
import soundfile as sf
from PIL import Image

from salieri import arrange, load_directives
from salieri.audio import (LEVELS, SSO, find_library, level_curve, note_number, parse_sfz,
                           read_part_notes, render_audio)
from salieri.io import write_outputs
from salieri.marks import Dynamic, Marks, Span
from salieri.render import excerpt_xml, render_changes

from test_expression import marked_path  # noqa: F401  (fixture)


def test_sfz_note_names():
    assert note_number("c4") == 60 and note_number("a3") == 57
    assert note_number("c#2") == 37 and note_number("eb5") == 75 and note_number("c-1") == 0
    assert note_number("61") == 61


@pytest.fixture
def fake_library(tmp_path):
    """A tiny SFZ library with SSO's folder layout: one sine sample per patch."""
    lib = tmp_path / "lib"
    t = np.arange(int(1.0 * 44100)) / 44100
    wav = lib / "Samples" / "sine-a4.wav"
    wav.parent.mkdir(parents=True)
    sf.write(str(wav), 0.3 * np.sin(2 * np.pi * 440 * t), 44100)
    for path, alts, _ in SSO.values():
        for rel in [path, *alts.values()]:
            f = lib / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            (f.parent / "includes").mkdir(exist_ok=True)
            (f.parent / "includes" / "r.sfz").write_text(
                "<region>\nsample=../Samples/sine-a4.wav\nlokey=0\nhikey=127\n"
                "pitch_keycenter=a4\nloop_mode=loop_continuous\nloop_start=4410\n"
                "loop_end=39690\n")
            f.write_text("// test\n<group>\nampeg_release=0.2\n#define $X 0\n"
                         "volume=$X\n#include \"includes/r.sfz\"\n")
    return lib


def test_parse_sfz_inherits_and_includes(fake_library):
    p = parse_sfz(fake_library / SSO["Viola"][0])
    assert len(p.regions) == 1
    r = p.regions[0]
    assert r.get("ampeg_release") == "0.2" and r.get("volume") == "0"   # group + #define
    assert r.sample.exists()
    assert p.pick(60, 50) is r


def test_level_curve_hairpin_and_accent():
    mk = Marks(dynamics=[Dynamic(0, "rh", "p"), Dynamic(12, "rh", "f"), Dynamic(20, "rh", "fz p")],
               hairpins=[Span(4, 8, "rh", "cresc"), Span(9, 12, "rh", "cresc")])
    grid, lv = level_curve(mk, 24)
    at = lambda q: float(np.interp(q, grid, lv))
    p, f = LEVELS.index("p"), LEVELS.index("f")
    assert at(0) == p and at(12) == f
    assert at(6) == pytest.approx(p + 0.5)          # lone swell: up one level over 4..8
    assert at(10) > p and at(11.9) == pytest.approx(f, abs=0.1)   # leads into the f
    assert at(20) == pytest.approx(p + 2)           # fz: accent above the level, decays
    assert at(21) == pytest.approx(p)


def test_render_audio_follows_tempo_and_hairpins(marked_path, directives_path, fake_library,  # noqa: F811
                                                 tmp_path):
    score, _ = arrange(marked_path, load_directives(directives_path))
    xml = write_outputs(score, tmp_path / "v")["musicxml"]
    notes = read_part_notes(xml)
    assert notes["Clarinet in B♭ 1"][0].key == 77                # F5 sounding, from written G5
    assert notes["Contrabass"][0].key == 46                       # B-flat 2 sounding
    r = render_audio(xml, tmp_path / "a", tempo=120, library=fake_library, mp3=False,
                     parts=["Clarinet in B♭ 1"], gain_db=0)
    x, sr = sf.read(str(r.wav))
    assert len(x) / sr == pytest.approx(24 * 0.5 + 4.0, abs=0.05)  # 4 bars of 6/4 at 120 + tail
    rms = lambda a, b: np.sqrt(np.mean(x[int(a * sr):int(b * sr)] ** 2))
    # the held F5 (beats 0-3) sits under Chopin-style cresc 0..3: louder at its end
    assert rms(1.2, 1.45) > 1.3 * rms(0.3, 0.55)


def test_find_library_message(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    import salieri.audio as au
    monkeypatch.setattr(au, "LIBRARY_DIRS", [str(tmp_path / "nowhere")])
    with pytest.raises(au.LibraryMissing, match="git clone"):
        find_library()


def test_changed_bars_images(marked_path, piano_path, directives_path, tmp_path):  # noqa: F811
    d = load_directives(directives_path)
    a = write_outputs(arrange(piano_path, d)[0], tmp_path / "a")["musicxml"]
    b = write_outputs(arrange(marked_path, d)[0], tmp_path / "b")["musicxml"]
    xml = excerpt_xml(b, 3, 4, ["Violin I", "Viola"])
    assert xml.count("<part id") == 2 and xml.count('<measure ') == 4
    assert "<fifths>-5</fifths>" in xml and "<beats>6</beats>" in xml   # carried into bar 3
    pngs, diff = render_changes(a, b, tmp_path / "chg")
    assert pngs and diff.bars
    img = np.asarray(Image.open(pngs[0]).convert("RGB")).astype(int)
    red = (img[..., 0] > 180) & (img[..., 1] < 80) & (img[..., 2] < 80)
    assert red.sum() > 50                                     # additions drawn in red


def _have_sso():
    try:
        find_library()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _have_sso(), reason="Sonatina Symphonic Orchestra not installed")
def test_real_library_patches_load():
    from salieri.audio import load_patch
    lib = find_library()
    for path, alts, _ in SSO.values():
        for rel in [path, *alts.values()]:
            p = load_patch(str(lib / rel))
            assert p.regions and all(r.sample.exists() for r in p.regions), rel
