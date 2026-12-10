"""Gesture realisers (docs/GESTURES.md).

Each realiser takes (gesture dict, span start, span end, reading, key, ensemble) and returns
(dict instrument -> list[Event], list of log lines). Events are at SOUNDING pitch.
"""
from __future__ import annotations

import copy
import statistics

from music21 import pitch as m21pitch

from .events import Event, clip

ARTICULATIONS = {"legato", "staccato", "tenuto", "accent"}
TECHNIQUES = {"arco", "pizz", "con_sord"}


def _targets(g):
    t = g.get("to", [])
    return [t] if isinstance(t, str) else list(t)


def _mark_first(events, g):
    """Dynamic/technique on the first event, articulation on all."""
    art = g.get("articulation")
    if art and art not in ARTICULATIONS:
        raise ValueError(f"unknown articulation {art!r}")
    tech = g.get("technique")
    if tech and tech not in TECHNIQUES:
        raise ValueError(f"unknown technique {tech!r}")
    out = []
    for i, e in enumerate(events):
        marks = {}
        if art and art != "legato":
            marks["articulation"] = art
        if i == 0:
            if g.get("dynamic"):
                marks["dynamic"] = g["dynamic"]
            if tech:
                marks["technique"] = tech
        out.append(e.with_marks(**marks))
    return out


def _fold(events, spec, logs, inst):
    """Move out-of-range pitches by octaves into the instrument's range, logging each move."""
    out = []
    for e in events:
        ps = []
        for p in e.pitches:
            q = copy.deepcopy(p)
            while q.ps < spec.low.ps and q.ps + 12 <= spec.high.ps:
                q.octave += 1
            while q.ps > spec.high.ps and q.ps - 12 >= spec.low.ps:
                q.octave -= 1
            if q.nameWithOctave != p.nameWithOctave:
                logs.append(f"{inst}: folded {p.nameWithOctave} -> {q.nameWithOctave} at {float(e.offset)}")
            ps.append(q)
        out.append(Event(e.offset, e.dur, tuple(ps), dict(e.marks)))
    return out


def apply_fold(g, out, ens, logs):
    if g.get("fold"):
        for inst in list(out):
            out[inst] = _fold(out[inst], ens[inst], logs, inst)
    return out


def _merge_held(events):
    """Join consecutive events with identical pitches and no gap into one held event."""
    out = []
    for e in events:
        if out and abs(out[-1].end - e.offset) < 1e-9 and \
                [p.nameWithOctave for p in out[-1].pitches] == [p.nameWithOctave for p in e.pitches]:
            out[-1] = Event(out[-1].offset, out[-1].dur + e.dur, out[-1].pitches, out[-1].marks)
        else:
            out.append(e)
    return out


def line(g, start, end, reading, key, ens):
    src = g.get("source", "melody")
    if src not in reading.lines:
        raise KeyError(f"line source {src!r} not in reading (have {sorted(reading.lines)})")
    ev = clip(reading.lines[src], start, end)
    octv = int(g.get("octave", 0))
    if octv:
        ev = [e.shifted(octv) for e in ev]
    out = {inst: _mark_first(ev, g) for inst in _targets(g)}
    return out, [f"line[{src}] -> {', '.join(out)}: {len(ev)} notes"
                 + (f", octave {octv:+d}" if octv else "")]


def bass_pulse(g, start, end, reading, key, ens):
    every = float(g.get("every", 1.0))
    hold = bool(g.get("hold", True))
    bass = reading.lines["bass"]
    ev = []
    for m in reading.measures:
        if m.end <= start or m.start >= end:
            continue
        t = m.start
        while t < m.end - 1e-9:
            if start <= t < end:
                hit = next((b for b in bass if abs(b.offset - t) < 1e-6), None) or \
                      next((b for b in bass if b.offset < t < b.end), None)
                if hit:
                    dur = min(every, m.end - t) if hold else min(1.0, every)
                    ev.append(Event(t, dur, tuple(copy.deepcopy(p) for p in hit.pitches)))
            t += every
    octv = int(g.get("octave", 0))
    if octv:
        ev = [e.shifted(octv) for e in ev]
    out = {inst: _mark_first(ev, g) for inst in _targets(g)}
    return out, [f"bass_pulse every {every} ({'held' if hold else 'short'}) -> "
                 f"{', '.join(out)}: {len(ev)} notes"]


def figuration(g, start, end, reading, key, ens):
    src = g.get("source", "lh")
    ev = clip(reading.lines[src], start, end)
    logs = []
    if "split" in g:
        sp = g["split"]
        if sp.get("at", "auto") == "auto":
            ps = [p.ps for e in ev for p in e.pitches]
            at = m21pitch.Pitch(ps=round(statistics.median(ps))) if ps else m21pitch.Pitch("C4")
            if at.accidental is not None and at.accidental.alter > 0 and key.sharps < 0:
                at = at.getEnharmonic()          # spell the split point in the key's direction
            logs.append(f"figuration split point auto = {at.nameWithOctave} (median)")
        else:
            at = m21pitch.Pitch(sp["at"])
        below, above = [], []
        for e in ev:
            lo = tuple(p for p in e.pitches if p.ps < at.ps)
            hi = tuple(p for p in e.pitches if p.ps >= at.ps)
            if lo:
                below.append(Event(e.offset, e.dur, lo))
            if hi:
                above.append(Event(e.offset, e.dur, hi))
        out = {sp["below"]: _mark_first(below, g), sp["above"]: _mark_first(above, g)}
        logs.append(f"figuration[{src}] split at {at.nameWithOctave}: "
                    f"{sp['below']} {len(below)}, {sp['above']} {len(above)} notes")
    else:
        out = {inst: _mark_first(ev, g) for inst in _targets(g)}
        logs.append(f"figuration[{src}] -> {', '.join(out)}: {len(ev)} notes")
    return out, logs


def pedal(g, start, end, reading, key, ens):
    mapping = {int(k): m21pitch.Pitch(v) for k, v in g["pitches"].items()}
    wins = reading.windows_in(start, end)
    ev, logs, cur = [], [], None
    for w in wins:
        deg = key.getScaleDegreeFromPitch(w.root, comparisonAttribute="pitchClass") \
            if w.root is not None else None
        if deg in mapping:
            cur = mapping[deg]
        elif cur is None:
            cur = mapping.get(1, next(iter(mapping.values())))
            logs.append(f"pedal: harmony at {w.start} not in {sorted(mapping)}; starting on "
                        f"{cur.nameWithOctave}")
        ev.append(Event(w.start, min(w.end, end) - w.start, (copy.deepcopy(cur),)))
    ev = _merge_held(ev)
    out = {inst: _mark_first(ev, g) for inst in _targets(g)}
    logs.append(f"pedal -> {', '.join(out)}: " + " ".join(e.pitches[0].nameWithOctave for e in ev))
    return out, logs


def sustain_chords(g, start, end, reading, key, ens):
    """Close voicing of each window's chord tones under the melody, top-down over `to`."""
    insts = _targets(g)
    melody = reading.lines["melody"]
    per_inst = {i: [] for i in insts}
    for w in reading.windows_in(start, end):
        if not w.pitches:
            continue
        mel = [e.pitches[0].ps for e in melody if e.offset < w.end and e.end > w.start]
        # CONVENTIONS §3: accompaniment stays out of the lead's octave (default), or just
        # under the melody with ceiling: melody
        gap = 1 if g.get("ceiling") == "melody" else 13
        ceiling = (min(mel) - gap) if mel else 127
        pcs = []
        for p in sorted(w.pitches, key=lambda p: -p.ps):
            if p.pitchClass not in [q.pitchClass for q in pcs]:
                pcs.append(p)
        prev_ps = ceiling + 1
        used = set()
        for inst in insts:
            spec = ens[inst]
            best = None
            for want_new in (True, False):
                for base in pcs:
                    if want_new and base.pitchClass in used:
                        continue
                    q = copy.deepcopy(base)
                    q.octave = 9
                    while q.ps >= min(prev_ps, spec.high.ps + 1):
                        q.octave -= 1
                    if q.ps >= spec.low.ps and (best is None or q.ps > best.ps):
                        best = q
                if best is not None:
                    break
            if best is None:
                continue
            used.add(best.pitchClass)
            prev_ps = best.ps
            per_inst[inst].append(Event(w.start, min(w.end, end) - w.start, (best,)))
    out = {i: _mark_first(_merge_held(ev), g) for i, ev in per_inst.items()}
    return out, [f"sustain_chords -> {', '.join(insts)} "
                 f"{'just under the melody' if g.get('ceiling') == 'melody' else 'below the octave of the melody'}: "
                 + ", ".join(f"{i} {len(e)}" for i, e in out.items())]


_BASE = {"line": line, "bass_pulse": bass_pulse, "figuration": figuration,
         "pedal": pedal, "sustain_chords": sustain_chords}


def _with_fold(fn):
    def realise(g, start, end, reading, key, ens):
        out, logs = fn(g, start, end, reading, key, ens)
        return apply_fold(g, out, ens, logs), logs
    realise.__name__ = fn.__name__
    return realise


REALISERS = {name: _with_fold(fn) for name, fn in _BASE.items()}
