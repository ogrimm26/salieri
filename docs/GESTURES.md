# Gesture library

A **gesture** is a reusable orchestral idea with parameters. Directives are lists of gestures
per section. Mechanical gestures are realised by code over the confirmed reading; creative
gestures are written by Claude as explicit notes and still pass the checker.

Status key: ✅ implemented in `salieri.gestures` · 🔜 planned (milestone) · ✍️ creative (Claude writes notes).

## Common parameters

| Parameter | Meaning |
|---|---|
| `to` | instrument name(s) from `ensemble.yaml` |
| `bars` | inherited from the section unless overridden |
| `octave` | octave shift (integer, sounding) |
| `dynamic` | dynamic at the gesture's first note (`pp`…`ff`) |
| `articulation` | `legato` (default), `staccato`, `tenuto`, `accent` |
| `technique` | strings: `arco`, `pizz`, `con_sord`, `tremolo` |
| `role` | `lead` or `accompaniment`; default: a `line` of the melody is the lead, everything else accompaniment (drives dynamics from the composer's markings) |
| `fold` | `true` = move notes outside the instrument's range by octaves into range (each move reported) |

Positions in `bars`: an integer bar, or `[bar, beat_offset]` (quarter notes from the bar's start;
an end position is exclusive). Pickup bars are bar 0 when the source numbers them so.

## Gestures

| Gesture | Status | Parameters | Realisation |
|---|---|---|---|
| `line` | ✅ | `source` (`melody`, `bass`, or a named line), `to`, `octave` | copies the line from the reading into the instrument(s); several instruments = deliberate doubling |
| `bass_pulse` | ✅ | `every` (quarter lengths), `hold` (true = sustain to next pulse) | takes the bass note at each pulse position; held or short |
| `figuration` | ✅ | `source` (`lh` default), `split: {at, below, above}` or `to` | moves the accompaniment figure to instruments, splitting by register |
| `pedal` | ✅ | `degrees` (e.g. `[1, 5]`), `octave_of`, `to` | sustained scale degree following the harmony: changes only when the harmony's root is one of `degrees`, otherwise holds |
| `sustain_chords` | ✅ | `to` (list, top to bottom), `ceiling` (`octave` default, or `melody`) | holds chord tones of each harmony window, distributed top-down, below the melody's octave by default |
| `tremolo` | 🔜 M6 | `measured` (subdivision) or unmeasured | strings repeat the harmony/figure notes as tremolo |
| `ostinato` | 🔜 M6 | `pattern` (rhythm), `pitches` (from harmony) | repeated rhythmic figure on the current harmony |
| `strokes` | 🔜 M6 | `every`, `degrees` (timpani: tonic/dominant) | short strokes on beats |
| `tutti_hit` | 🔜 M6 | `dynamic`, `length` | full-orchestra chord, winds sustain, strings short |
| `handover` | 🔜 M5 | `from`, `to`, `at` | line moves between instruments at a landmark with overlap |
| `scale_trill_finish` | ✍️ | description | e.g. "long scale ending in a trill, flourish, appoggiatura finish" |
| `counter_line` | ✍️ | description | new counter-melody, only on request (D9) |

## Example (from test case 1)

```yaml
- bars: [1, 5]
  label: opening
  gestures:
    - {type: line, source: melody, to: [Clarinet 1], dynamic: p}
    - {type: bass_pulse, every: 3.0, hold: true, to: [Contrabass], dynamic: pp}
    - type: figuration
      source: lh
      split: {at: F3, below: Violoncello, above: Viola}
      technique: con_sord
      dynamic: pp
```
