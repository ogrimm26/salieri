"""Build a two-staff piano MusicXML from a LilyPond event dump (tools/lily_dump.ly).

Usage: python tools/lily_events_to_musicxml.py events.txt out.musicxml \
           --time 6/4 --key "B- minor" --partial 3/4 [--title ...] [--composer ...]

Keeps exact spelling, rational timing (tuplets), ties, grace notes and polyphonic voices, and
the performance markings dumped by tools/lily_dump.ly: dynamics (including \\dynamic inside
markups, e.g. "fz p"), hairpins, slurs and phrasing slurs, sustain pedal, text marks and
articulations. Hairpins and pedal marks are anchored at their exact moments (SpannerAnchor);
slurs and articulations are attached to the notes they belong to.
"""
import argparse
import shlex
from collections import defaultdict
from fractions import Fraction as F

from music21 import (articulations, chord, defaults, clef, duration, dynamics, expressions, key,
                     metadata, meter, note, pitch, spanner, stream, tie)
from music21.common.numberTools import opFrac

NAMES = "CDEFGAB"


ARTICULATIONS = {"staccato": articulations.Staccato, "accent": articulations.Accent,
                 "tenuto": articulations.Tenuto, "staccatissimo": articulations.Staccatissimo,
                 "marcato": articulations.StrongAccent, "trill": expressions.Trill,
                 "fermata": expressions.Fermata}


def parse(path):
    """Notes and ties (as before) plus marking records, all times in quarter notes."""
    notes, ties = [], set()
    for line in open(path):
        f = line.split()
        if not f:
            continue
        if f[0] == "N":
            staff, vid, main, grace, dur, nn, alt, octv = f[1:]
            notes.append(dict(staff=staff, voice=vid, t=F(main) * 4, g=F(grace) * 4,
                              d=F(dur) * 4, step=NAMES[int(nn)], alt=F(alt) * 2,
                              octave=int(octv) + 4))
        elif f[0] == "T":
            ties.add((f[1], f[2], F(f[3]) * 4, F(f[4]) * 4))
    return notes, ties


def parse_marks(path):
    """Marking records of the dump: list of dicts with kind, staff, voice, t, g and fields."""
    out = []
    for line in open(path):
        if not line.strip() or line[0] in "NT":
            continue
        f = shlex.split(line)
        rec = dict(kind=f[0], staff=f[1], voice=f[2], t=F(f[3]) * 4, g=F(f[4]) * 4)
        rest = f[5:]
        if f[0] == "D":
            rec["dyn"] = rest[0]
        elif f[0] == "H":
            rec["what"], rec["dir"] = rest[0], int(rest[1])
        elif f[0] == "S":
            rec["what"], rec["dir"] = rest[0], int(rest[1])
        elif f[0] == "P":
            rec["dir"] = int(rest[0])
        elif f[0] == "X":
            rec["dyn"], rec["text"] = rest[0].strip(), rest[1].strip()
        elif f[0] == "A":
            rec["what"] = rest[0]
        else:
            continue
        out.append(rec)
    return out


def _order(rec):
    """Within one moment: stops first, then dynamics/texts, then starts."""
    d = rec.get("dir", 0)
    return (rec["t"], rec["g"], 0 if d == 1 else 2 if d == -1 else 1)


def mkpitch(n):
    p = pitch.Pitch(n["step"] + str(n["octave"]))
    if n["alt"]:
        p.accidental = pitch.Accidental(float(n["alt"]))
    return p


def build(events_path, time_sig, key_text, partial, title, composer, marks=True):
    notes, ties = parse(events_path)
    elements = {}                         # (staff, voice, t, g) -> Note/Chord
    bar = F(meter.TimeSignature(time_sig).barDuration.quarterLength)
    total = max(n["t"] + n["d"] for n in notes)
    starts = [F(0)] if partial else []
    t = partial if partial else F(0)
    while t < total:
        starts.append(t)
        t += bar
    bounds = [(s, (starts[i + 1] if i + 1 < len(starts) else s + bar)) for i, s in enumerate(starts)]
    first_num = 0 if partial else 1
    tonic, mode = key_text.split()
    score = stream.Score()
    score.insert(0, metadata.Metadata(title=title, composer=composer))
    for staff_id, cl in (("up", clef.TrebleClef), ("down", clef.BassClef)):
        sn = [n for n in notes if n["staff"] == staff_id]
        by_voice = defaultdict(list)
        for n in sn:
            by_voice[n["voice"]].append(n)
        voices = sorted(by_voice, key=lambda v: -len(by_voice[v]))
        part = stream.PartStaff(id=staff_id)
        pending = defaultdict(dict)       # voice -> {pitch name: time a tie arrives}
        for mi, (a, b) in enumerate(bounds):
            m = stream.Measure(number=first_num + mi)
            if mi == 0:
                m.append([cl(), key.KeySignature(key.Key(tonic, mode).sharps),
                          meter.TimeSignature(time_sig)])
            if partial and mi == 0:
                m.paddingLeft = opFrac(bar - partial)
            for vi, v in enumerate(voices):
                evs = [n for n in by_voice[v] if a <= n["t"] < b]
                if not evs and vi > 0:
                    continue
                voice = stream.Voice(id=str(vi + 1))
                groups = defaultdict(list)
                for n in evs:
                    groups[(n["t"], n["g"], n["d"])].append(n)
                cursor = a
                for (t0, g0, d0) in sorted(groups):
                    grp = groups[(t0, g0, d0)]
                    ps = [mkpitch(n) for n in grp]
                    el = note.Note(ps[0]) if len(ps) == 1 else chord.Chord(ps)
                    elements[(staff_id, v, t0, g0)] = el
                    if g0 != 0:
                        el.duration = duration.Duration(float(d0)).getGraceDuration()
                        voice.insert(opFrac(t0 - a), el)
                        continue
                    if t0 > cursor:
                        r = note.Rest(quarterLength=t0 - cursor)
                        if vi > 0:
                            r.style.hideObjectOnPrint = True
                        voice.insert(opFrac(cursor - a), r)
                    el.quarterLength = min(d0, b - t0)
                    starts_tie = (staff_id, v, t0, g0) in ties
                    names = [p.nameWithOctave for p in ps]
                    continues = any(pending[v].get(nm) == t0 for nm in names)
                    if starts_tie and continues:
                        el.tie = tie.Tie("continue")
                    elif starts_tie:
                        el.tie = tie.Tie("start")
                    elif continues:
                        el.tie = tie.Tie("stop")
                    for nm in names:
                        pending[v].pop(nm, None)
                        if starts_tie:
                            pending[v][nm] = t0 + d0
                    voice.insert(opFrac(t0 - a), el)
                    cursor = max(cursor, t0 + el.quarterLength)
                if cursor < b:
                    r = note.Rest(quarterLength=b - cursor)
                    if vi > 0:
                        r.style.hideObjectOnPrint = True
                    voice.insert(opFrac(cursor - a), r)
                m.insert(0, voice)
            part.append(m)
        for i, m in enumerate(part.getElementsByClass(stream.Measure)):
            part.setElementOffset(m, opFrac(bounds[i][0]))
        score.insert(0, part)
    if marks:
        add_marks(score, parse_marks(events_path), elements, bounds)
    return score


def add_marks(score, recs, elements, bounds):
    """Place marking records into the parts built by build(). Returns counts per kind."""
    parts = {p.id: p for p in score.parts}
    measures = {pid: list(p.getElementsByClass(stream.Measure)) for pid, p in parts.items()}
    counts = defaultdict(int)

    def where(staff, t):
        for i, (a, b) in enumerate(bounds):
            if a <= t < b:
                return measures[staff][i], t - a
        return measures[staff][-1], bounds[-1][1] - bounds[-1][0]

    def anchor(staff, t):
        m, local = where(staff, t)
        sa = spanner.SpannerAnchor()
        m.insert(opFrac(local), sa)
        return sa

    def put(staff, t, obj):
        m, local = where(staff, t)
        m.insert(opFrac(local), obj)

    open_wedge = {}                       # (staff, voice) -> (kind, t)
    open_slurs = defaultdict(list)        # (staff, voice, kind) -> [(t, g)]
    open_pedal = {}                       # staff -> t

    def close_wedge(k, t_end):
        kind, t0 = open_wedge.pop(k)
        if t_end <= t0:
            counts["hairpin_empty"] += 1
            return
        cls = dynamics.Crescendo if kind == "cresc" else dynamics.Diminuendo
        parts[k[0]].insert(0, cls(anchor(k[0], t0), anchor(k[0], t_end)))
        counts["hairpin"] += 1

    for r in sorted(recs, key=_order):
        st, k = r["staff"], (r["staff"], r["voice"])
        if st not in parts:
            counts["unplaced"] += 1
            continue
        if r["kind"] in ("D", "X"):
            dyn = r.get("dyn", "")
            if dyn:
                if k in open_wedge:       # an absolute dynamic ends a running hairpin
                    close_wedge(k, r["t"])
                put(st, r["t"], dynamics.Dynamic(dyn))
                counts["dynamic"] += 1
            if r.get("text"):
                put(st, r["t"], expressions.TextExpression(r["text"]))
                counts["text"] += 1
        elif r["kind"] == "H":
            if r["dir"] == 1:
                if k in open_wedge:
                    close_wedge(k, r["t"])
                else:
                    counts["hairpin_stray_stop"] += 1
            else:
                if k in open_wedge:
                    close_wedge(k, r["t"])
                open_wedge[k] = (r["what"], r["t"])
        elif r["kind"] == "S":
            sk = (st, r["voice"], r["what"])
            if r["dir"] == -1:
                open_slurs[sk].append((r["t"], r["g"]))
                continue
            if not open_slurs[sk]:
                counts["slur_stray_stop"] += 1
                continue
            t0, g0 = open_slurs[sk].pop()
            n1 = elements.get((st, r["voice"], t0, g0))
            n2 = elements.get((st, r["voice"], r["t"], r["g"]))
            if n1 is None or n2 is None:
                counts["slur_unplaced"] += 1
                continue
            sl = spanner.Slur(n1, n2)       # MusicXML has one slur type for both kinds
            parts[st].insert(0, sl)
            counts[r["what"]] += 1
        elif r["kind"] == "P":
            if r["dir"] == -1:
                if st in open_pedal:      # down while down: change the pedal here
                    parts[st].insert(0, expressions.PedalMark(anchor(st, open_pedal.pop(st)),
                                                              anchor(st, r["t"])))
                    counts["pedal"] += 1
                open_pedal[st] = r["t"]
            elif st in open_pedal:
                t0 = open_pedal.pop(st)
                if r["t"] > t0:
                    parts[st].insert(0, expressions.PedalMark(anchor(st, t0), anchor(st, r["t"])))
                    counts["pedal"] += 1
            else:
                counts["pedal_stray_up"] += 1
        elif r["kind"] == "A":
            el = elements.get((st, r["voice"], r["t"], r["g"]))
            cls = ARTICULATIONS.get(r["what"])
            if el is None or cls is None:
                counts["articulation_unplaced"] += 1
                continue
            obj = cls()
            (el.expressions if r["what"] in ("trill", "fermata") else el.articulations).append(obj)
            counts["articulation"] += 1
    for k in list(open_wedge):
        counts["hairpin_unclosed"] += 1
        open_wedge.pop(k)
    counts["slur_unclosed"] += sum(len(v) for v in open_slurs.values())
    counts["pedal_unclosed"] += len(open_pedal)
    score.markCounts = dict(counts)
    return dict(counts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events")
    ap.add_argument("out")
    ap.add_argument("--time", default="4/4")
    ap.add_argument("--key", default="C major")
    ap.add_argument("--partial", default="0", help="pickup length in quarter notes")
    ap.add_argument("--title", default="")
    ap.add_argument("--composer", default="")
    ap.add_argument("--no-marks", action="store_true", help="notes and ties only")
    a = ap.parse_args()
    s = build(a.events, a.time, a.key, F(a.partial), a.title, a.composer, marks=not a.no_marks)
    print("markings placed:", getattr(s, "markCounts", {}))
    # MusicXML durations are integers of 1/divisions quarter; music21's default (10080 =
    # 2^5*3^2*5*7) cannot hold 11- or 13-note tuplets exactly, so widen it.
    defaults.divisionsPerQuarter = 10080 * 11 * 13
    s.write("musicxml", fp=a.out)


if __name__ == "__main__":
    main()
