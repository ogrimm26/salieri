# Report — chopin_op9no1

## Defaults and flags (executor)
- Default: clarinet in B♭ (flat key, CONVENTIONS §6).
- Default: strings muted (con sord.) for the nocturne accompaniment; the mute stays on throughout this round.
- Default: contrabass an octave below the cello line, held for the dotted minim; D♭s in bars 5–7 folded up an octave (below low E).
- Default: the left-hand pattern is split by register — cellos below, violas above; the split point is the median pitch of each section, so it shifts slightly between sections (F3/G3).
- Default: violins in octaves at the D♭ shift; light winds (clarinets + bassoon 1) hold chord tones below the melody's octave, pp.
- Default: oboe + bassoon an octave below for the G♭-minor descent; bassoon pedal at B♭2/F2, not the lowest B♭1.
- Flag: the bar-11 run an octave lower (as confirmed) now ends on C4 and leaps a ninth to bar 12's D♭5 (a step in the original).
- Flag (v01 only): Chopin's dynamics, slurs and pedalling were not in the converted source, so only the dynamics above were marked. From v02 they are, and each part's dynamics, hairpins, slurs and words follow Chopin's (see Expression). Grace notes are not orchestrated yet.
- Flag: the 11-note runs display with dotted-sixteenth note values inside the tuplet; durations are exact — a notation cosmetic to fix in MuseScore or in a later round.

## Reading notes
- 10 grace note(s) skipped in v0 reading
- markings: 28 dynamics, 35 hairpins, 255 slurs, 138 pedal marks, 33 text marks

## Expression (from the composer's markings)
- Expression from the composer's markings (CONVENTIONS §1, §7): lead = melody lines, at the composer's level; accompaniment one level below; a gesture's own dynamic sets its offset at entry.
- Dynamics written at each entry (after a bar or more of rest) and at every level change; accents written with a level (fz p) go to the lead only.
- Hairpins: all of them in the lead; accompaniment only those of a beat or longer; each trimmed to the part's own notes.
- Slurs follow the source staff for line and figuration gestures; tempo/dynamic words to every part playing, character words to the lead.
- Oboe 1: dynamics p (bar 6); 1 hairpin(s), 2 slur(s), words smorz.
- Clarinet 1: dynamics p (bar 0), pp (bar 5); 4 hairpin(s), 8 slur(s), words espress.
- Clarinet 1: 1 short hairpin(s) (< one beat) left to the lead
- Clarinet 2: dynamics pp (bar 5); 0 hairpin(s), 0 slur(s)
- Clarinet 2: 1 short hairpin(s) (< one beat) left to the lead
- Bassoon 1: dynamics pp (bar 5), p (bar 6); 1 hairpin(s), 2 slur(s), words smorz.
- Bassoon 1: 1 short hairpin(s) (< one beat) left to the lead
- Bassoon 2: dynamics pp (bar 8); 1 hairpin(s), 0 slur(s)
- Bassoon 2: 7 short hairpin(s) (< one beat) left to the lead
- Violin I: dynamics fz p (bar 5), p (bar 8); 9 hairpin(s), 9 slur(s), words legatissimo
- Violin II: dynamics fz p (bar 5); 1 hairpin(s), 1 slur(s)
- Viola: dynamics pp (bar 1); 2 hairpin(s), 24 slur(s), words smorz.
- Viola: 12 short hairpin(s) (< one beat) left to the lead
- Violoncello: dynamics pp (bar 1); 2 hairpin(s), 23 slur(s), words smorz.
- Violoncello: 8 short hairpin(s) (< one beat) left to the lead
- Contrabass: dynamics pp (bar 1); 2 hairpin(s), 0 slur(s), words smorz.
- Contrabass: 12 short hairpin(s) (< one beat) left to the lead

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
