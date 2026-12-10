# Decisions log

Settled choices, so they are not re-argued. Newest last. Change a decision by adding a new
entry that supersedes it, not by editing the old one.

| # | Date | Decision | Why |
|---|---|---|---|
| D1 | 2026-12-09 | **No audio input.** Sources are MusicXML/MuseScore files (or PDFs via OMR, checked by hand). | Audio-to-score transcription is an unsolved research problem and not the point of the project. |
| D2 | 2026-12-09 | **AI = musically intelligent executor** (Salieri), not co-composer. Ideas come from the user; Salieri realises them with dynamics, feel, tempo, register and idiom. | User's vision: "Mozart explaining to Salieri". |
| D3 | 2026-12-09 | **Orchestrate by gesture, not by voice.** Instructions are textural gestures (ostinato, tremolo, bass pulse, handover…), not SATB-to-instrument assignments. | The first prototype (voice doubling of a Bach chorale) was copy-paste orchestration and was rejected. |
| D4 | 2026-12-09 | **Good = clear roles** (lead / support / colour / rhythm), no unmotivated full-line doubling, every directive audible. | User's Pathétique example: angry string tremolo, staccato winds, timpani on each beat. |
| D5 | 2026-12-09 | **Reading step**: the piano score is analysed into harmony, lines, texture and form, shown to the user, and corrected before orchestrating. | Directives refer to musical landmarks; ambiguity (e.g. "the D♭ shift") must be resolved against the score. |
| D6 | 2026-12-09 | **Read-back before writing**: landmarks resolved to bar ranges, intended defaults, and questions. | Catches misreadings cheaply; shows musical intelligence through stated defaults. |
| D7 | 2026-12-09 | **Classical orchestra** (2 fl, 2 ob, 2 cl, 2 bsn, 2 hn, 2 tpt, timp, strings), **modern instruments, Classical idiom**. Period mode later. | Tight conventions; extend later. |
| D8 | 2026-12-09 | Undictated passages: **current texture continues**; Salieri's additions are flagged. | Predictable; nothing silent. |
| D9 | 2026-12-09 | Salieri may **re-voice, octave-displace, fill harmony** without asking (and reports it); adds **new material only on request**. | Executor role (D2). |
| D10 | 2026-12-09 | Piano-specific expression (rubato, pedal, fioritura) → score markings (*colla parte*, tempo changes, fermatas, sustained notes). Playback approximate. | Notation is the deliverable. |
| D11 | 2026-12-09 | **One section per dictation.** | Small rounds, fast feedback. |
| D12 | 2026-12-09 | **No custom interface in v0.** Claude chat + Python package + MuseScore. | Biggest scope saver; interface after the loop is proven. |
| D13 | 2026-12-09 | **Round-trip required**: user's MuseScore edits become the baseline for the next round. | Otherwise manual fixes are lost. |
| D14 | 2026-12-09 | **Exchange format: MusicXML** (export from MuseScore), not `.mscz`. | `.mscz` cannot be read reliably without MuseScore installed. |
| D15 | 2026-12-09 | **Devices**: dictate and preview on phone; edit and review closely on PC. | Orchestral scores are too dense for a phone screen; previews are phone-friendly. |
| D16 | 2026-12-09 | **Playback**: SFZ library (Sonatina Symphonic Orchestra, fallback VSCO 2 CE) for workspace previews; Muse Sounds or BBC SO Discover in MuseScore on PC. | BBC SO Discover is a Win/Mac plugin and cannot run in the Linux workspace. |
| D17 | 2026-12-09 | Composer-style composition is **vision only**, not v0. | Scope. |
| D18 | 2026-12-09 | **No dates** on milestones; each milestone ends in something to open and hear. | Hobby / passion project. |
| D19 | 2026-12-09 | Test cases: **Chopin Op. 9 No. 1** (opening to reprise) and **Pathétique I, Allegro** (first 16–32 bars). | Contrasting textures: singing line over arpeggios vs driving rhythm with accents. |
| D20 | 2026-12-09 | Repository: `ogrimm26/salieri` (private). Working name "Salieri". | — |

## Test-case-specific decisions

| # | Piece | Decision |
|---|---|---|
| C1 | Chopin Op. 9/1 | "The chord shift to D♭ major" = **bar 6** (not the bar-19 middle section). |
| C2 | Chopin Op. 9/1 | At bar 6 **strings take over completely**, with **light wind accompaniment**. |
| C3 | Chopin Op. 9/1 | Winds lead the **G♭/F♯-minor descent until it resolves to F major**; then the main melody returns **in the strings**, with a **low sustained bassoon alternating B♭ and F** as the harmony changes. |

## Added 2026-12-10

| # | Date | Decision | Why |
|---|---|---|---|
| D21 | 2026-12-10 | Sources: Chopin from Mutopia LilyPond (converted, verified against LilyPond MIDI); Beethoven from the ASAP dataset. See `pieces/SOURCES.md`. | No MusicXML of Op. 9/1 reachable; ASAP has the Pathétique. |
| D22 | 2026-12-10 | Directive positions may be `[bar, beat_offset]`; gestures accept `fold: true`. | Landmarks fall mid-bar (the reprise's upbeat); octave doublings must fold at range limits. |
| C4 | 2026-12-10 | **Chopin bar numbering: upbeat = bar 0.** In this numbering the D♭ shift is **bar 5**; C1's "bar 6" came from a secondary source that counts the upbeat as bar 1. *Pending user confirmation in read-back 01.* | Score check during M1. |
| C5 | 2026-12-10 | Chopin: C4 confirmed — **D♭ shift = bar 5** (supersedes C1's "bar 6"). | Read-back 01. |
| C6 | 2026-12-10 | Chopin: bar-11 run played by Violin I **an octave lower** (top F6). | Read-back 01. |
| C7 | 2026-12-10 | Chopin: bassoon pedal **moves to F** under the F⁷ chords of bars 9 and 11. | Read-back 01. |
| C8 | 2026-12-10 | Chopin round 1 **ends at bar 12**. | Read-back 01. |
| D23 | 2026-12-10 | **The composer's markings are part of the source** (dynamics, hairpins, slurs, pedal, text marks) and **drive each part's expression**: lead at the composer's level, accompaniment one level below (CONVENTIONS §1, §7). | User, M2 feedback: colour and dynamics have a long way to go; Chopin's own markings are the starting point. |
| D24 | 2026-12-10 | **Audio previews use our own small SFZ sampler** (`salieri.audio`, numpy) over Sonatina Symphonic Orchestra, with expression (dynamics, hairpins, *fz*, *con sord.*) read from the score rather than MIDI. | Building sfizz from source in the workspace was not permitted; our sampler covers the SSO opcodes we need and follows hairpins on held notes, which a MIDI render would not. Rough preview only (D16). |
