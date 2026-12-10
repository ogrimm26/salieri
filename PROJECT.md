# Salieri — project plan

> *Mozart dictates, Salieri writes it down.*
> An AI-assisted workflow for turning piano pieces into orchestral scores, in which the
> human supplies the musical ideas and the AI executes them as a musically intelligent
> orchestrator.

Status: **M3 (previews) done — audio + changed-bars images; next: M4 round-trip** — see [Milestones](#milestones). Settled choices live in
[`docs/DECISIONS.md`](docs/DECISIONS.md); this file is the plan.

---

## 1. Vision

You describe an orchestration in musical language — *"clarinet takes the melody, contrabass
marks the first beat of each left-hand group, cellos and violas carry the arpeggio; at the
D♭ shift the strings take over"* — and Salieri produces a correct, idiomatic, playable
orchestral score from the piano original. You review it by eye and ear, refine it in words
or by hand in MuseScore, and iterate.

Long term (explicitly **not** v0): composing in the style of specific composers, guided by
human input; a dedicated interface; larger and later orchestras.

## 2. Roles

| Who | Does |
|---|---|
| **You (Mozart)** | Musical ideas: who plays what, textures, gestures, character, where things change. |
| **Salieri (executor)** | Everything needed to realise those ideas: reading the piano score, mapping your landmarks to bars, choosing registers, doublings, articulation, dynamics, mutes, voicing, transpositions — and reporting every choice it made on your behalf. |

Salieri does **not** invent musical material (counter-melodies, flourishes, new lines)
unless asked. It may re-voice, octave-displace and fill harmony, and reports it when it does.

## 3. What "good" means

A result is good when:

1. Every passage has clear roles — **lead, support, colour, rhythm** — and you can hear them.
2. No instrument doubles an entire line without a reason ("copy-paste" orchestration is a failure).
3. Every directive you gave is audibly realised.
4. Everything is playable and idiomatic for a Classical orchestra (ranges, breathing, string technique, transpositions, spelling).
5. Every default or invention is listed in the round's report.

## 4. Workflow (one round)

```
 dictation ──► reading check ──► read-back ──► your answers ──► directives (confirmed)
     ▲                                                               │
     │                                                               ▼
  your edits (MuseScore) ◄── review on phone/PC ◄── score + report + previews
```

1. **Dictation** — you describe a section in your own words (`dictation_NN.md`, kept verbatim).
2. **Reading** — Salieri analyses the piano score into layers (§5) and shows its reading; you correct it.
3. **Read-back** — Salieri restates the dictation with **landmarks resolved to bar ranges**, the
   **defaults it intends to apply**, and **questions** where the dictation is ambiguous. Nothing is written before this.
4. **Answers** — you confirm/correct. The result is frozen as `directives_NN.yaml`.
5. **Execution** — the package realises the directives, runs the checker, and writes the score,
   a report of defaults/flags, and previews.
6. **Review & refine** — in words (next dictation) or by editing the MusicXML in MuseScore;
   your edited file becomes the new baseline (round-trip, M4).

Unit of work: **one section per dictation**, not the whole piece.
Passages without a dictation keep the current texture until the next directive, and anything
Salieri adds there is flagged.

### Devices

| Phone | PC |
|---|---|
| Dictating, read-backs, answering questions | Editing in MuseScore (round-trip) |
| Score previews (rendered pages, changed bars, or a short score) | Detailed review of the full score |
| Quick listening (audio previews rendered in the workspace) | Good playback: MuseScore with Muse Sounds or BBC SO Discover |

### Playback

- **Workspace previews** (phone): a free SFZ library rendered on Linux — first choice
  Sonatina Symphonic Orchestra, fallback VSCO 2 CE. Rough but usable for texture and balance. (M3: done with SSO;
  the sampler is ours — see D24 — and VSCO is not needed so far.)
- **Serious listening** (PC): open the MusicXML in MuseScore; Muse Sounds reads dynamics and
  articulations from the score; BBC SO Discover (VST3, Win/Mac) likely needs manual expression
  work. Try both on test case 1 and keep the better one.

## 5. Representation

### Reading of the piano score (`reading.yaml`)

| Layer | Content | v0 method |
|---|---|---|
| Harmony | chord + bass note per window (beat or figure group) | duration-weighted pitches per window, music21 root; left hand is the harmony carrier when it has ≥ 2 pitch classes |
| Lines | melody, bass, optional named inner lines | RH skyline, LH lowest note; user can override |
| Texture | what the accompaniment is doing (arpeggio, Alberti, block chords, pedal) | LH notes as a "figuration" layer; labels by user |
| Form | phrases, cadences, harmonic regions (e.g. "D♭ shift" = bar 6) | user-supplied landmarks, later automatic |

The reading is always shown to you and correctable; it is the step where Salieri reads
Mozart's sketch before writing.

### Directives (`directives_NN.yaml`)

A section list; each section has a bar range, a label (the landmark in your words), and
gestures. Gestures are typed and parameterised (see [`docs/GESTURES.md`](docs/GESTURES.md)).
A file with `status: draft` cannot be executed.

### Files per piece

```
pieces/<piece>/
  source.musicxml        # supplied by you (MusicXML exported from MuseScore, not .mscz)
  reading.yaml           # analysis + your corrections
  dictation_NN.md        # your words, verbatim
  directives_NN.yaml     # confirmed interpretation
  vNN.musicxml           # orchestration (written pitch)
  vNN.mid                # concert pitch MIDI
  vNN_report.md          # defaults applied, flags, inventions, checker results
  vNN_pNN.png / .mp3     # phone previews
  vNN_edited.musicxml    # your MuseScore edits → next baseline
```

## 6. Ensemble

Classical orchestra, modern instruments with Classical idiom
(see [`src/salieri/data/ensemble.yaml`](src/salieri/data/ensemble.yaml)):
2 fl, 2 ob, 2 cl, 2 bsn, 2 hn, 2 tpt, timpani, strings. Adjusted per piece by directive.
A strict period-instrument mode (natural horns/trumpets) is a later option.

## 7. Architecture (Python package `salieri`)

| Module | Role |
|---|---|
| `io` | load MusicXML/MIDI, write MusicXML at written pitch (spelling-preserving transposition) and MIDI at concert pitch |
| `ensemble` | instruments, ranges, transpositions, clefs from `ensemble.yaml` |
| `reading` | harmony windows, lines, figuration layer, the composer's markings → `reading.yaml` |
| `marks` | the composer's dynamics, hairpins, slurs, pedal, text marks, read from the MusicXML |
| `expression` | per-part dynamics, hairpins, slurs and words shaped from the composer's markings (CONVENTIONS §1, §7) |
| `directives` | load + validate directive YAML |
| `gestures` | realisers: one function per gesture type, producing timed notes for instruments |
| `arranger` | build the orchestral score skeleton from the source and place realised material |
| `checker` | ranges, monophony conflicts, (later) balance and voice-leading checks |
| `render` | score pages (Verovio → PNG); changed-bars excerpts, additions in red |
| `diff` | bar-by-bar changes between two versions (notes, dynamics, hairpins, slurs, words) |
| `audio` | MP3 previews: a small SFZ sampler over Sonatina Symphonic Orchestra, expression from the score's dynamics and hairpins |
| `cli` | `salieri read`, `salieri arrange`, `salieri render` |

Principle: **Claude plans, code executes.** Mechanical gestures (pulses, pedals, sustained
chords, transfers, tremolo, ostinato) are deterministic templates over the confirmed reading.
Creative gestures (flourishes, scales, counter-lines) are written by Claude as explicit notes
inside a directive and still pass the checker.

## 8. Test cases

1. **Chopin, Nocturne Op. 9 No. 1** (B♭ minor) — opening to the reprise.
   [`pieces/chopin_op9no1/`](pieces/chopin_op9no1/) — source verified, reading done, directives drafted, awaiting read-back confirmation.
2. **Beethoven, Sonata Op. 13 "Pathétique", I. Allegro di molto e con brio** — first 16–32 bars.
   [`pieces/beethoven_op13_allegro/`](pieces/beethoven_op13_allegro/) — source in place; awaiting dictation.
   Contrast with test 1: driving rhythm, *sf*, broken-octave bass → tremolo, horns and timpani.

## 9. Milestones

No dates: this is a passion project. Each milestone ends in something you can open and hear.

- **M0 — Scaffold** ✅ repo, docs, conventions, gesture spec, core package with tests.
- **M1 — Test case 1 in** ✅ Chopin MusicXML supplied; bar numbers verified; `reading.yaml` reviewed and corrected.
- **M2 — First real round** ✅ directives for Chopin confirmed and executed; v01 score + report; v02 with Chopin's own markings driving each part's expression.
- **M3 — Previews** ✅ SFZ audio rendering in the workspace (`salieri audio`, Sonatina Symphonic Orchestra through our own sampler); changed-bars views for phone (`salieri changes`).
- **M4 — Round-trip**: re-ingest your edited MusicXML, diff against vNN, keep your edits in later rounds.
- **M5 — Conversation protocol**: dictation → read-back → directives formalised; packaged as a skill.
- **M6 — Test case 2**: Pathétique; new gestures (tremolo, staccato winds, timpani strokes, tutti *sf*).
- **M7 — Conventions engine**: defaults applied automatically and reported; balance checker.
- **Later** — interface; period-instrument mode; larger orchestras; composer-style composition.

## 10. Risks

| Risk | Mitigation |
|---|---|
| Harmonic reading wrong on arpeggiated textures | window = figure group; user corrects `reading.yaml` |
| Voice/line separation in dense piano textures | user-named lines; skyline/lowest as defaults only |
| Claude's taste on creative gestures | explicit notes in directives, checker, your veto; tested early in M2 |
| Mechanical gestures sound mechanical | conventions + report; your edits via round-trip |
| Playback quality misleads judgement | judge on PC with good libraries; workspace audio is only a preview |
| OMR errors from PDFs | prefer MusicXML; check OMR output in MuseScore before use |
| Scope creep | v0 = one piece, one section per round, no UI |
