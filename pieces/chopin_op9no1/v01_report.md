# Report — chopin_op9no1

## Defaults and flags (executor)
- Default: clarinet in B♭ (flat key, CONVENTIONS §6).
- Default: strings muted (con sord.) for the nocturne accompaniment; the mute stays on throughout this round.
- Default: contrabass an octave below the cello line, held for the dotted minim; D♭s in bars 5–7 folded up an octave (below low E).
- Default: the left-hand pattern is split by register — cellos below, violas above; the split point is the median pitch of each section, so it shifts slightly between sections (F3/G3).
- Default: violins in octaves at the D♭ shift; light winds (clarinets + bassoon 1) hold chord tones below the melody's octave, pp.
- Default: oboe + bassoon an octave below for the G♭-minor descent; bassoon pedal at B♭2/F2, not the lowest B♭1.
- Flag: the bar-11 run an octave lower (as confirmed) now ends on C4 and leaps a ninth to bar 12's D♭5 (a step in the original).
- Flag: Chopin's dynamics, slurs and pedalling are not in the converted source, so only the dynamics above are marked; grace notes are not orchestrated yet.
- Flag: the 11-note runs display with dotted-sixteenth note values inside the tuplet; durations are exact — a notation cosmetic to fix in MuseScore or in a later round.

## Reading notes
- 10 grace note(s) skipped in v0 reading

## Sections
### Bars 0–4 — opening (B♭ minor) — clarinet melody from the upbeat
- line[melody] -> Clarinet 1: 54 notes
- bass_pulse every 3.0 (held) -> Contrabass: 8 notes
- figuration split point auto = G3 (median)
- figuration[lh] split at G3: Violoncello 24, Viola 24 notes

### Bars 5–6 beat+3.0 — the D♭ shift (bar 5) — strings take over completely, light winds
- line[melody] -> Violin I: 3 notes
- line[melody] -> Violin II: 3 notes, octave -1
- figuration split point auto = F3 (median)
- figuration[lh] split at F3: Violoncello 7, Viola 11 notes
- bass_pulse every 3.0 (held) -> Contrabass: 3 notes
- Contrabass: folded D-1 -> D-2 at 27.0
- Contrabass: folded D-1 -> D-2 at 33.0
- sustain_chords -> Clarinet 1, Clarinet 2, Bassoon 1 below the octave of the melody: Clarinet 1 2, Clarinet 2 3, Bassoon 1 3

### Bars 6 beat+3.0–8 beat+3.0 — the sad G♭-minor descent (bar 6 beat 4) — winds lead, through the F⁷ resolution (bar 8)
- line[melody] -> Oboe 1: 13 notes
- line[melody] -> Bassoon 1: 13 notes, octave -1
- figuration split point auto = F3 (median)
- figuration[lh] split at F3: Violoncello 11, Viola 13 notes
- bass_pulse every 3.0 (held) -> Contrabass: 4 notes
- Contrabass: folded D-1 -> D-2 at 39.0

### Bars 8 beat+3.0–12 — reprise — accompaniment, contrabass, bassoon pedal B♭/F following the harmony
- figuration split point auto = G3 (median)
- figuration[lh] split at G3: Violoncello 27, Viola 27 notes
- bass_pulse every 3.0 (held) -> Contrabass: 9 notes
- pedal -> Bassoon 2: B-2 F2 B-2 F2 B-2

### Bars 8 beat+3.0–11 beat+1/3 — reprise melody in Violin I, from its upbeat
- line[melody] -> Violin I: 28 notes

### Bars 11 beat+1/3–11 — bar-11 run, Violin I an octave lower (top note F6; confirmed)
- line[melody] -> Violin I: 17 notes, octave -1

### Bars 12–12 — reprise melody continues, Violin I at pitch
- line[melody] -> Violin I: 5 notes

## Checker
### Monophony conflicts (earlier note shortened)
- none

### Range problems
- none
