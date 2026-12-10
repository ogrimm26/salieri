# Tools

**LilyPond → MusicXML** (used for Mutopia sources):

```bash
pip install lilypond mido
B=$(python -c "import lilypond; print(lilypond.executable().parent)")
cp source.ly up.ly && $B/convert-ly -e up.ly            # upgrade old syntax; fix leftovers by hand
# paste tools/lily_dump.ly before \score, add  \context { \Voice \consists #dumper }  to \layout
$B/lilypond -dno-print-pages up.ly                       # writes events.txt (+ MIDI for checking)
python tools/lily_events_to_musicxml.py events.txt out.musicxml --time 6/4 --key "B- minor" --partial 3
```

Always verify against LilyPond's MIDI (pitch + onset per note) before using the result.
