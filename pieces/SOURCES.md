# Score sources and licences

| Piece | File | Source | Licence | How it was made |
|---|---|---|---|---|
| Chopin, Nocturne Op. 9 No. 1 | `chopin_op9no1/source.musicxml` | Mutopia Project #582 (B. Esham, 2005; from Schirmer, 1915) — `MutopiaProject/ftp/ChopinFF/O9/nocturne_in_b-flat_minor` | CC BY-SA 2.5 | LilyPond 2.6 source upgraded with `convert-ly`, events dumped with `tools/lily_dump.ly` (LilyPond 2.25), rebuilt with `tools/lily_events_to_musicxml.py`. Verified note-for-note against LilyPond's own MIDI: all 1,707 non-grace notes match in pitch and onset; 10 grace notes kept as graces. **Markings (2026-12-10):** dynamics (28, incl. markup dynamics such as *fz p*), hairpins (35), slurs (252 + 3 phrasing), pedal (138), text marks (33) and articulations (105) carried over; checked with `tools/verify_marks.py` (.ly token counts = LilyPond dump = MusicXML read-back, position by position); notes unchanged. Original `.ly` and dump in `chopin_op9no1/lilypond/`. |
| Beethoven, Sonata Op. 13, I | `beethoven_op13_allegro/source_full_movement.musicxml` | ASAP dataset v1.1, `Beethoven/Piano_Sonatas/8-1/xml_score.musicxml` (Foscarin et al.) | CC BY-NC-SA 4.0 | Unchanged. |
| Beethoven, Sonata Op. 13, I (Allegro, bars 11–42) | `beethoven_op13_allegro/source.musicxml` | extracted from the file above | CC BY-NC-SA 4.0 | `music21` measures 11–42, key and time signature restated. |

Bar numbering follows the sources: Chopin's upbeat is bar 0 (bar 19 = *sotto voce*);
Beethoven's Allegro starts at bar 11.

## Sample library (audio previews only)

| Library | Where | Licence | Use |
|---|---|---|---|
| Sonatina Symphonic Orchestra | `github.com/peastman/sso` (cloned to `~/.cache/salieri/`, not in this repo) | CC Sampling Plus 1.0 | rendering `vNN.mp3` previews with `salieri audio` |
