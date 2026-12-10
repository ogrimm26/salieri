"""Shape each orchestral part's dynamics, hairpins, slurs and expression words from the
composer's own markings (salieri.marks), following docs/CONVENTIONS.md:

- Roles: a `line` of the melody is the **lead**; every other gesture is **accompaniment**
  (a gesture may say `role: lead|accompaniment`).
- Level: the composer's level in force at each note, shifted by the gesture's offset. The
  offset is the gesture's own `dynamic` measured against the composer's level where the
  gesture starts (the directive wins at entry); without one, lead 0 and accompaniment -1
  ("accompaniment one level below the lead", CONVENTIONS §1). Clamped to ppp..fff.
- A dynamic is written at every entry (after a rest of a bar or more) and wherever the level
  changes. Accents written with the level (Chopin's "fz p") go to the lead only.
- Hairpins: the lead gets every hairpin of the composer while it plays; accompaniment only
  hairpins at least one beat long (short swells shape the melody, not the harmony). Each
  hairpin is trimmed to the part's own notes.
- Slurs: `line` and `figuration` gestures take the slurs of the staff they come from, over
  their own notes: split at the part's rests, at least two notes, outermost first; slurs may
  touch but not overlap.
- Words: tempo and dynamic words (smorz., cresc., a tempo, ...) go to every part playing;
  character words (espress., legatissimo, ...) to the lead.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .marks import LEVELS, Marks

EPS = 1e-6
ROLE_OFFSET = {"lead": 0, "accompaniment": -1}
ALL_PARTS_WORDS = ("smorz", "cresc", "dim", "rall", "rit", "a tempo", "accel", "stretto",
                   "calando", "morendo", "sempre")


@dataclass
class GestureMeta:
    role: str
    type: str
    source: str | None
    offset: int
    explicit: bool


@dataclass
class PartShape:
    dynamics: dict = field(default_factory=dict)     # offset -> text
    hairpins: list = field(default_factory=list)     # (start, end, 'cresc'|'dim')
    slurs: list = field(default_factory=list)        # (first onset, last onset)
    texts: list = field(default_factory=list)        # (offset, text)
    log: list = field(default_factory=list)


def gesture_role(g: dict) -> str:
    if g.get("role") in ROLE_OFFSET:
        return g["role"]
    if g.get("role"):
        raise ValueError(f"role must be lead or accompaniment, got {g['role']!r}")
    return "lead" if g["type"] == "line" and g.get("source", "melody") == "melody" else "accompaniment"


def gesture_meta(g: dict, first_onset, marks: Marks) -> GestureMeta:
    role = gesture_role(g)
    if g.get("dynamic") in LEVELS:
        ref = marks.level_at(first_onset)
        off = LEVELS.index(g["dynamic"]) - LEVELS.index(ref)
        return GestureMeta(role, g["type"], g.get("source"), off, True)
    return GestureMeta(role, g["type"], g.get("source"), ROLE_OFFSET[role], False)


def _level(marks: Marks, t, off: int) -> tuple[str, bool]:
    base = LEVELS.index(marks.level_at(t)) + off
    clamped = min(max(base, 0), len(LEVELS) - 1)
    return LEVELS[clamped], clamped != base


def _fmt(t, bar_of) -> str:
    return f"bar {bar_of(t)}"


def shape_part(inst: str, events, meta: dict[int, GestureMeta], marks: Marks,
               bar_len: float, beat: float, bar_of) -> PartShape:
    """events: merged events of one instrument, each with marks['_g'] = gesture id."""
    out = PartShape()
    if not events:
        return out
    accents = {float(d.offset): d.accent for d in marks.dynamics if d.accent}
    last_level, last_end = None, None
    clamps = 0
    for e in events:
        gm = meta[e.marks["_g"]]
        lvl, clamped = _level(marks, e.offset, gm.offset)
        clamps += clamped
        entry = last_end is None or e.offset - last_end >= bar_len - EPS
        acc = accents.get(float(e.offset)) if gm.role == "lead" else None
        if entry or lvl != last_level:
            out.dynamics[e.offset] = f"{acc} {lvl}" if acc else lvl
        elif acc:
            out.dynamics[e.offset] = acc
        last_level, last_end = lvl, max(last_end or e.end, e.end)
    if clamps:
        out.log.append(f"{inst}: {clamps} note(s) clamped to {LEVELS[0]}/{LEVELS[-1]}")

    def role_at(t0, t1):
        hit = [e for e in events if e.offset < t1 - EPS and e.end > t0 + EPS]
        return hit, (meta[hit[0].marks["_g"]].role if hit else None)

    short = 0
    for h in marks.hairpins:
        hit, role = role_at(h.start, h.end)
        if not hit:
            continue
        if role == "accompaniment" and h.end - h.start < beat - EPS:
            short += 1
            continue
        a, b = max(h.start, hit[0].offset), min(h.end, hit[-1].end)
        if b - a > EPS:
            out.hairpins.append((a, b, h.kind))
    if short:
        out.log.append(f"{inst}: {short} short hairpin(s) (< one beat) left to the lead")

    staff_of = {"melody": "rh", "rh": "rh", "bass": "lh", "lh": "lh"}
    placed = []
    for s in sorted(marks.slurs, key=lambda s: (s.start, -(s.end - s.start))):
        mine = [e for e in events if s.start - EPS <= e.offset < s.end - EPS
                and meta[e.marks["_g"]].type in ("line", "figuration")
                and staff_of.get(meta[e.marks["_g"]].source or
                                 ("melody" if meta[e.marks["_g"]].type == "line" else "lh")) == s.staff]
        # a slur never crosses a rest in the part: split the notes into legato runs
        runs, run = [], []
        for e in mine:
            if run and e.offset > run[-1].end + EPS:
                runs.append(run)
                run = []
            run.append(e)
        runs.append(run)
        for run in runs:
            if len(run) < 2:
                continue
            a, b = run[0].offset, run[-1].offset
            # slurs may touch (one ends on the note where the next begins) but not overlap
            if any(a < pb - EPS and pa < b - EPS for pa, pb in placed):
                continue
            placed.append((a, b))
    out.slurs = sorted(placed)

    for x in marks.texts:
        hit = [e for e in events if e.offset <= x.offset + EPS and e.end > x.offset + EPS] or \
              [e for e in events if x.offset < e.offset < x.offset + beat]   # entering just after
        role = meta[hit[0].marks["_g"]].role if hit else None
        if not hit:
            continue
        general = any(w in x.text.lower() for w in ALL_PARTS_WORDS)
        if general or role == "lead":
            out.texts.append((max(x.offset, hit[0].offset), x.text))

    dyn = ", ".join(f"{t} ({_fmt(o, bar_of)})" for o, t in sorted(out.dynamics.items()))
    out.log.insert(0, f"{inst}: dynamics {dyn}; {len(out.hairpins)} hairpin(s), "
                      f"{len(out.slurs)} slur(s)"
                   + (f", words {', '.join(t for _, t in out.texts)}" if out.texts else ""))
    return out


RULES = [
    "Expression from the composer's markings (CONVENTIONS §1, §7): lead = melody lines, at the "
    "composer's level; accompaniment one level below; a gesture's own dynamic sets its offset "
    "at entry.",
    "Dynamics written at each entry (after a bar or more of rest) and at every level change; "
    "accents written with a level (fz p) go to the lead only.",
    "Hairpins: all of them in the lead; accompaniment only those of a beat or longer; each "
    "trimmed to the part's own notes.",
    "Slurs follow the source staff for line and figuration gestures; tempo/dynamic words to "
    "every part playing, character words to the lead.",
]
