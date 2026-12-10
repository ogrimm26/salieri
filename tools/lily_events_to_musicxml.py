"""Build a two-staff piano MusicXML from a LilyPond event dump (tools/lily_dump.ly).

Usage: python tools/lily_events_to_musicxml.py events.txt out.musicxml \
           --time 6/4 --key "B- minor" --partial 3/4 [--title ...] [--composer ...]

Keeps exact spelling, rational timing (tuplets), ties, grace notes and polyphonic voices.
Dynamics, slurs and pedalling are not transferred.
"""
import argparse
from collections import defaultdict
from fractions import Fraction as F

from music21 import (chord, defaults, clef, duration, key, metadata, meter, note, pitch, stream, tie)
from music21.common.numberTools import opFrac

NAMES = "CDEFGAB"


def parse(path):
    notes, ties = [], set()
    for line in open(path):
        f = line.split()
        if f[0] == "N":
            staff, vid, main, grace, dur, nn, alt, octv = f[1:]
            notes.append(dict(staff=staff, voice=vid, t=F(main) * 4, g=F(grace) * 4,
                              d=F(dur) * 4, step=NAMES[int(nn)], alt=F(alt) * 2,
                              octave=int(octv) + 4))
        elif f[0] == "T":
            ties.add((f[1], f[2], F(f[3]) * 4, F(f[4]) * 4))
    return notes, ties


def mkpitch(n):
    p = pitch.Pitch(n["step"] + str(n["octave"]))
    if n["alt"]:
        p.accidental = pitch.Accidental(float(n["alt"]))
    return p


def build(events_path, time_sig, key_text, partial, title, composer):
    notes, ties = parse(events_path)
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
    return score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("events")
    ap.add_argument("out")
    ap.add_argument("--time", default="4/4")
    ap.add_argument("--key", default="C major")
    ap.add_argument("--partial", default="0", help="pickup length in quarter notes")
    ap.add_argument("--title", default="")
    ap.add_argument("--composer", default="")
    a = ap.parse_args()
    s = build(a.events, a.time, a.key, F(a.partial), a.title, a.composer)
    # MusicXML durations are integers of 1/divisions quarter; music21's default (10080 =
    # 2^5*3^2*5*7) cannot hold 11- or 13-note tuplets exactly, so widen it.
    defaults.divisionsPerQuarter = 10080 * 11 * 13
    s.write("musicxml", fp=a.out)


if __name__ == "__main__":
    main()
