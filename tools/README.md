# Tools

**LilyPond → MusicXML** (used for Mutopia sources): notes, ties, grace notes **and** the
composer's markings (dynamics, hairpins, slurs, pedal, text marks, articulations).

```bash
pip install lilypond mido
B=$(python -c "import lilypond; print(lilypond.executable().parent)")
cp source.ly up.ly && $B/convert-ly -e up.ly            # upgrade old syntax; fix leftovers by hand
# paste tools/lily_dump.ly before \score, add  \context { \Voice \consists #dumper }  to \layout
$B/lilypond -dno-print-pages up.ly                       # writes events.txt (+ MIDI for checking)
python tools/lily_events_to_musicxml.py events.txt out.musicxml --time 6/4 --key "B- minor" --partial 3
python tools/verify_marks.py source.ly events.txt out.musicxml   # markings: .ly = dump = MusicXML
```

Always verify the notes against LilyPond's MIDI (pitch + onset per note), and the markings with
`verify_marks.py`, before using the result.

Chopin Op. 9/1 leftovers fixed by hand after `convert-ly`: the two
`#(override-auto-beam-setting ...)` lines were deleted (beaming only). The original `.ly` and
the dump are kept in `pieces/chopin_op9no1/lilypond/`; `tests/test_expression.py` re-runs the
marking check on every `pytest`.
