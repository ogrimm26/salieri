# Instructions for Claude working in this repository

Salieri turns piano scores into Classical-orchestra scores. The user dictates musical ideas;
Claude is the **executor** (see `PROJECT.md` §2 and `docs/DECISIONS.md` D2).

## Before any orchestration round

1. Read `PROJECT.md`, `docs/DECISIONS.md`, `docs/CONVENTIONS.md`, `docs/GESTURES.md`.
2. Never write notes before the **read-back** (D6): restate the dictation with landmarks
   resolved to bar ranges, list the defaults you will apply (from CONVENTIONS), and ask about
   real ambiguities. Freeze the answer as `directives_NN.yaml` with `status: confirmed`.
3. Keep the user's dictation verbatim in `dictation_NN.md`.

## Rules

- Orchestrate by gesture, not by voice (D3). No full-line doubling without a reason.
- New musical material only when asked (D9). Report every default in `vNN_report.md`.
- Preserve the source's spelling; written pitch via `salieri.io.to_written` only.
- Exchange format is MusicXML (D14). The user's `vNN_edited.musicxml` is the next baseline (D13).
- Run `pytest` before committing. Code must run; no placeholders.
- Decisions change only by appending to `docs/DECISIONS.md`.

## Commands

```
pip install -e .            # or: pip install --break-system-packages -e .
salieri read  pieces/<p>/source.musicxml -o pieces/<p>/reading.yaml
salieri arrange pieces/<p>/source.musicxml pieces/<p>/directives_NN.yaml -o pieces/<p>/vNN
salieri render pieces/<p>/vNN.musicxml
pytest
```
