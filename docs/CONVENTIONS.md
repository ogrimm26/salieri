# Orchestration conventions (Salieri's defaults)

These are the choices Salieri makes on your behalf when a dictation does not specify them.
Every rule applied in a round is listed in that round's report. Your directive always wins.

Scope: Classical orchestra, modern instruments, Classical idiom (D7). Ranges and
transpositions are in [`src/salieri/data/ensemble.yaml`](../src/salieri/data/ensemble.yaml).

## 1. Roles and balance

- Every passage gets explicit roles: **lead**, **support** (harmony), **colour**, **rhythm/pulse**.
- A lead in a single wind instrument needs a **lighter accompaniment**: fewer string parts, *p*/*pp*, mutes or divided strings, nothing in the same register as the lead.
- Instruments are **held in reserve** for contrast: if a later directive brings in a section "fresh", it stays silent before that point unless the dictation says otherwise.
- Accompaniment dynamics are one level below the lead's unless asked.
- **The composer's markings drive the dynamics** when the source has them (`salieri.expression`):
  the lead (a `line` of the melody, or `role: lead`) plays at the composer's level, the
  accompaniment one level below; a gesture's own `dynamic` sets its offset at entry. Dynamics
  are written at every entry (after a bar or more of rest) and at each level change.
- Accents written with a level (*fz p*) go to the lead only, as *fz* on the attack and the level
  just after it. The accompaniment takes only the level.
- Hairpins: all of the composer's hairpins in the lead; in the accompaniment only those at least
  one beat long (short swells shape the melody); each is trimmed to the part's own notes.
- Words: tempo and dynamic words (*smorz.*, *cresc.*, *a tempo*…) to every part playing;
  character words (*espress.*, *legatissimo*…) to the lead.

## 2. Doublings (Classical habits)

- Oboe ↔ Violin I at the unison; flute an octave above oboe/violins in *f*.
- Bassoon ↔ Violoncello at the unison (or bassoon as tenor of the wind choir).
- Contrabass sounds an octave below the cello; it is written on the cello line unless it has its own material.
- Clarinet blends with violas or as the middle of the wind choir.
- Horns: sustained harmony in the middle register, octaves or fifths on tonic/dominant; strength at cadences.
- Trumpets + timpani: tutti, cadences, tonic/dominant; not in quiet passages unless asked.
- **No full-line doubling without a reason** (D4): doublings start and stop with phrases or dynamics.

## 3. Register and spacing

- Wide spacing low, close spacing high; avoid close thirds below about C3.
- The melody keeps its own register clear: accompaniment does not sit in the same octave as the lead.
- Pedal points: in a register where the instrument can sustain softly (e.g. bassoon around B♭2/F2, not its lowest notes, for *pp*).

## 4. Translating piano idioms

| Piano | Orchestral default |
|---|---|
| Sustain pedal | real sustained notes (held chord tones in winds or strings) |
| Wide left-hand arpeggio (spanning > ~1.5 octaves) | split by register across sections (e.g. cellos low part, violas high part), legato |
| Alberti bass / broken chords | repeated chords in strings, or sustained winds + moving inner strings |
| Broken octaves / murmuring bass | string tremolo (measured or unmeasured) |
| Block chords *f* | tutti chord with winds sustaining, strings short |
| Fioritura / free runs | solo wind or Violin I, notated as written, *colla parte*, accompaniment holds |
| Rubato | *rit.*, *a tempo*, fermatas, *colla parte* markings |
| Bass note on each figure group | pizzicato or short arco basses when light; held arco when sustaining |

## 5. Strings

- Mutes (*con sord.*) for nocturne-like *pp* accompaniment; marked at entry, *senza sord.* when removed.
- *Pizz.* decays fast: avoid for long bass notes in slow tempi unless that effect is wanted.
- Divisi only when a section has two clearly separate lines.

## 6. Winds

- Leave breathing room: phrases longer than about 4 bars at slow tempo get rests or are shared between the pair.
- Clarinet key choice: B♭ clarinet in flat keys, A clarinet in sharp keys.
- Light wind accompaniment = sustained chord tones, *pp*, in the middle register, pairs in thirds/sixths.

## 7. Notation

- Spelling of the source is preserved through all transpositions (E♯ stays E♯).
- Transposing instruments are written at written pitch, with transposed key signatures.
- Dynamics, articulation and technique (mutes, pizz./arco) are marked at every entry.
- Phrasing slurs follow the source line: `line` and `figuration` gestures take the slurs of
  the staff they come from, over their own notes, split at the part's rests (a string slur
  never crosses a rest); slurs may touch but not overlap.
