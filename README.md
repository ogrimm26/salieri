# Salieri

*Mozart dictates, Salieri writes it down.*

An AI-assisted workflow for orchestrating piano pieces: you describe the orchestration in
musical language, and Salieri executes it as an idiomatic Classical-orchestra score.

- **Plan:** [`PROJECT.md`](PROJECT.md)
- **Decisions:** [`docs/DECISIONS.md`](docs/DECISIONS.md)
- **Orchestration defaults:** [`docs/CONVENTIONS.md`](docs/CONVENTIONS.md)
- **Gesture library:** [`docs/GESTURES.md`](docs/GESTURES.md)
- **Test cases:** [`pieces/`](pieces/)

## Quick start

```bash
pip install -e ".[dev]"
salieri read  pieces/chopin_op9no1/source.musicxml -o pieces/chopin_op9no1/reading.yaml
salieri arrange pieces/chopin_op9no1/source.musicxml pieces/chopin_op9no1/directives_01.yaml -o pieces/chopin_op9no1/v01
salieri render pieces/chopin_op9no1/v01.musicxml
pytest
```

Status: M0 (scaffold). Requires Python ≥ 3.10.
