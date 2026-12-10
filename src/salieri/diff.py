"""Bar-by-bar difference between two versions of an orchestral score (vNN vs vMM).

Compares, per part and bar: notes (onset, length, pitches, ties), dynamics, hairpins, slurs and
words. Used for "what changed" summaries and the changed-bars previews (M3), and later for the
round-trip (M4).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from music21 import converter, stream

from .marks import read_part_marks

CATEGORIES = ("notes", "dynamics", "hairpins", "slurs", "words")


@dataclass
class ScoreDiff:
    a: str
    b: str
    # bar -> part -> category -> (removed, added)
    changes: dict = field(default_factory=lambda: defaultdict(lambda: defaultdict(dict)))
    parts_only_in_a: list = field(default_factory=list)
    parts_only_in_b: list = field(default_factory=list)

    @property
    def bars(self) -> list[int]:
        return sorted(self.changes)

    def parts_in(self, bars) -> list[str]:
        seen = []
        for b in bars:
            for p in self.changes.get(b, {}):
                if p not in seen:
                    seen.append(p)
        return seen

    def groups(self, max_gap: int = 0) -> list[tuple[int, int]]:
        """Changed bars as (first, last) runs; runs closer than max_gap bars are joined."""
        out = []
        for b in self.bars:
            if out and b - out[-1][1] <= max_gap + 1:
                out[-1] = (out[-1][0], b)
            else:
                out.append((b, b))
        return out

    def count(self, part: str, category: str) -> tuple[int, int]:
        rem = add = 0
        for parts in self.changes.values():
            r, a = parts.get(part, {}).get(category, ((), ()))
            rem, add = rem + len(r), add + len(a)
        return rem, add

    def markdown(self) -> str:
        lines = [f"# Changes {Path(self.a).stem} → {Path(self.b).stem}", ""]
        if not self.changes:
            return "\n".join(lines + ["No differences.", ""])
        parts = self.parts_in(self.bars)
        lines += ["| Part | " + " | ".join(CATEGORIES) + " |",
                  "|---|" + "---|" * len(CATEGORIES)]
        for p in parts:
            cells = []
            for c in CATEGORIES:
                r, a = self.count(p, c)
                cells.append("" if not (r or a) else
                             ("changed" if c == "notes" else f"+{a} −{r}" if r else f"+{a}"))
            lines.append(f"| {p} | " + " | ".join(cells) + " |")
        lines += ["", "## By bar"]
        for b in self.bars:
            items = []
            for p, cats in self.changes[b].items():
                bits = []
                for c, (r, a) in cats.items():
                    if c == "notes":
                        bits.append("notes")
                    else:
                        bits += [f"+{x}" for x in a] + [f"−{x}" for x in r]
                items.append(f"{p}: {', '.join(bits)}")
            lines.append(f"- **bar {b}** — " + "; ".join(items))
        if self.parts_only_in_a or self.parts_only_in_b:
            lines += ["", f"Parts removed: {', '.join(self.parts_only_in_a) or '—'}; "
                          f"added: {', '.join(self.parts_only_in_b) or '—'}"]
        return "\n".join(lines) + "\n"


def _q(x) -> str:
    # durations written with too few MusicXML divisions are rounded; snap to simple fractions
    return str(_snap(x))


def _snap(x) -> Fraction:
    """Nearest simple fraction (denominator <= 200: covers 3-, 7-, 11-, 20-, 22-note tuplets)."""
    return Fraction(x).limit_denominator(200)


def _bars(marks: dict):
    """[(number, start, end)] from the MusicXML's own clock (music21 stretches a pickup bar
    that holds a whole-bar rest to a full bar)."""
    first = next(iter(marks.values()))
    b = first.bars
    return [(n, a, b[i + 1][1] if i + 1 < len(b) else a + 10**6) for i, (n, a) in enumerate(b)]


def _bar_of(bars, t):
    t = _snap(t)
    for n, a, b in bars:
        a, b = _snap(a), _snap(b)
        if a <= t < b:
            return n, t - a
    n, a, b = bars[-1]
    return n, t - a


def _items(score, marks) -> dict:
    """part -> bar -> category -> set of descriptions."""
    bars = _bars(marks)
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for part in score.parts:
        name = part.partName or part.id
        for m in part.getElementsByClass(stream.Measure):
            for n in m.flatten().notes:
                pitches = "+".join(p.nameWithOctave for p in n.pitches)
                tie = f"~{n.tie.type}" if n.tie is not None else ""
                out[name][m.number]["notes"].add(
                    f"{pitches}@{_q(n.offset)}/{_q(n.quarterLength)}{tie}")
        mk = marks.get(name)
        if mk is None:
            continue
        for d in mk.dynamics:
            bar, off = _bar_of(bars, d.offset)
            out[name][bar]["dynamics"].add(f"{d.text}@{_q(off)}")
        for x in mk.texts:
            bar, off = _bar_of(bars, x.offset)
            out[name][bar]["words"].add(f"{x.text}@{_q(off)}")
        for h in mk.hairpins:
            bar, off = _bar_of(bars, h.start)
            out[name][bar]["hairpins"].add(f"{'<' if h.kind == 'cresc' else '>'}@{_q(off)}+{_q(h.end - h.start)}")
        for s in mk.slurs:
            bar, off = _bar_of(bars, s.start)
            out[name][bar]["slurs"].add(f"slur@{_q(off)}+{_q(s.end - s.start)}")
    return out


def diff_scores(a: str | Path, b: str | Path) -> ScoreDiff:
    sa, sb = converter.parse(str(a)), converter.parse(str(b))
    ia, ib = _items(sa, read_part_marks(a)), _items(sb, read_part_marks(b))
    d = ScoreDiff(str(a), str(b))
    d.parts_only_in_a = [p for p in ia if p not in ib]
    d.parts_only_in_b = [p for p in ib if p not in ia]
    for part in list(ib) + [p for p in ia if p not in ib]:
        bars = set(ia.get(part, {})) | set(ib.get(part, {}))
        for bar in sorted(bars):
            for c in CATEGORIES:
                x = ia.get(part, {}).get(bar, {}).get(c, set())
                y = ib.get(part, {}).get(bar, {}).get(c, set())
                if x != y:
                    d.changes[bar][part][c] = (sorted(x - y), sorted(y - x))
    return d
