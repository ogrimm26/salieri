# Test case 1 — Chopin, Nocturne in B♭ minor, Op. 9 No. 1

Scope: opening to the reprise (about bars 1–13).

| File | Status |
|---|---|
| `source.musicxml` | ✅ from Mutopia, converted and verified (see `../SOURCES.md`); with Chopin's markings since 2026-12-10 |
| `reading.yaml` | ✅ generated; key estimate is wrong (music21 says C♯ major) — the directive's key is used |
| `dictation_01.md` | ✅ recorded |
| `directives_01.yaml` | ✅ confirmed 2026-12-10 |
| `v01.*` | ✅ round 1: bars 0–12 — score, MIDI, report, page previews |
| `v02.*` | ✅ round 1 again, same directives, with Chopin's dynamics, hairpins, slurs and words shaping every part; `v02_changes.md` = what changed from v01 |
| `v01.mp3`, `v02.mp3` | audio previews (SSO, ♩ = 92 — a Larghetto pace near common recordings; the Mutopia file's MIDI tempo is 116); `v02_changes_b*.png` = changed bars v01 → v02, additions in red |
| `lilypond/` | Mutopia `.ly` (CC BY-SA 2.5) and the LilyPond event dump the source and its markings are built from |

Landmarks from the score (upbeat = bar 0): B♭ minor bars 0–4; D♭ major bar 5; G♭ minor from
bar 6 beat 4; still over G♭ in bar 7; F⁷ bar 8; the melody's upbeat to the reprise at bar 8
beat 4; reprise bar 9; *sotto voce* middle section bar 19.
