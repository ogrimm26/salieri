"""Verify the markings of a converted source against the LilyPond file and the event dump.

Usage: python tools/verify_marks.py source.ly events.txt out.musicxml

Three independent views must agree:
  1. the .ly text: hairpin, pedal, slur and dynamic tokens counted with regular expressions;
  2. the event dump written by LilyPond (tools/lily_dump.ly);
  3. the MusicXML, read back with salieri.marks (positions compared one by one with the dump).
Exit code 1 on any mismatch.
"""
import re
import sys
from collections import Counter
from fractions import Fraction as F

sys.path.insert(0, __file__.rsplit("/tools/", 1)[0] + "/tools")
from lily_events_to_musicxml import parse_marks, _order  # noqa: E402

from salieri.marks import read_marks  # noqa: E402

DYN = r"(?:ppp|pp|p|mp|mf|f|ff|fff|fz|sf|sfz)"


def ly_counts(text):
    text = re.sub(r"%[^\n]*", "", text)                                # comments
    text = text.split("\\header")[0]                                   # music only
    text = re.sub(r"(?<=[\s#])'\([^)]*\)", "", text)                     # scheme quoted lists
    text = re.sub(r"^\s*\w+\s*=\s*\\sustain(?:Down|Up)\s*$", "", text, flags=re.M)  # \pd/\pu macros
    text = re.sub(r"#\([^)]*\)", "", text)                             # scheme calls
    music = re.sub(r"\\markup\s*\{(?:[^{}]|\{[^{}]*\})*\}", "", text)  # markups
    c = Counter()
    c["cresc"] = len(re.findall(r"\\<", music))
    c["decresc"] = len(re.findall(r"\\>", music))
    c["hairpin stop"] = len(re.findall(r"\\!", music))
    c["pedal down"] = len(re.findall(r"\\(?:pd|sustainDown)\b", music))
    c["pedal up"] = len(re.findall(r"\\(?:pu|sustainUp)\b", music))
    c["phrasing start"] = len(re.findall(r"\\\(", music))
    c["phrasing stop"] = len(re.findall(r"\\\)", music))
    bare = re.sub(r"\\[()]", "", music)
    acc = len(re.findall(r"\\acciaccatura", music))                     # automatic grace slurs
    c["slur start"] = bare.count("(") + acc
    c["slur stop"] = bare.count(")") + acc
    c["absolute dynamic"] = len(re.findall(r"\\" + DYN + r"(?![a-z])", music))
    c["markup dynamic"] = len(re.findall(r"\\dynamic\s*(?:\{[^}]*\}|" + DYN + ")", text))
    return c


def dump_counts(recs):
    c = Counter()
    for r in recs:
        k, d = r["kind"], r.get("dir")
        if k == "H":
            c["hairpin stop" if d == 1 else r["what"]] += 1
        elif k == "P":
            c["pedal down" if d == -1 else "pedal up"] += 1
        elif k == "S":
            c[f"{'slur' if r['what'] == 'slur' else 'phrasing'} {'start' if d == -1 else 'stop'}"] += 1
        elif k == "D":
            c["absolute dynamic"] += 1
        elif k == "X" and r["dyn"]:
            c["markup dynamic"] += 1
    return c


def dump_spans(recs):
    """Hairpins and pedal marks paired the way the converter pairs them."""
    hp, ped, ow, op = [], [], {}, {}
    for r in sorted(recs, key=_order):
        k = (r["staff"], r["voice"])
        if r["kind"] in ("D", "X") and r.get("dyn") and k in ow:
            kind, t0 = ow.pop(k)
            hp.append((t0, r["t"], kind))
        elif r["kind"] == "H":
            if k in ow:
                kind, t0 = ow.pop(k)
                hp.append((t0, r["t"], kind))
            if r["dir"] == -1:
                ow[k] = ("cresc" if r["what"] == "cresc" else "dim", r["t"])
        elif r["kind"] == "P":
            st = r["staff"]
            if st in op:
                ped.append((op.pop(st), r["t"]))
            if r["dir"] == -1:
                op[st] = r["t"]
    return sorted(hp), sorted(p for p in ped if p[1] > p[0])


def main(ly, events, xml):
    ok = True
    lc = ly_counts(open(ly).read())
    recs = parse_marks(events)
    dc = dump_counts(recs)
    print(f"{'marking':18} {'.ly':>5} {'dump':>5}")
    for k in sorted(set(lc) | set(dc)):
        flag = "" if lc[k] == dc[k] else "  <-- MISMATCH"
        ok &= not flag
        print(f"{k:18} {lc[k]:5} {dc[k]:5}{flag}")
    m = read_marks(xml)
    hp, ped = dump_spans(recs)
    got_hp = sorted((s.start, s.end, s.kind) for s in m.hairpins)
    got_ped = sorted((s.start, s.end) for s in m.pedal)
    want_dyn = sorted((r["t"], r["dyn"]) for r in recs if r["kind"] in ("D", "X") and r.get("dyn"))
    got_dyn = sorted((d.offset, d.text) for d in m.dynamics)
    want_txt = sorted((r["t"], r["text"]) for r in recs if r["kind"] == "X" and r.get("text"))
    got_txt = sorted((x.offset, x.text) for x in m.texts)
    n_slurs = sum(1 for r in recs if r["kind"] == "S" and r["dir"] == -1)
    for name, want, got in (("hairpins", hp, got_hp), ("pedal", ped, got_ped),
                            ("dynamics", want_dyn, got_dyn), ("texts", want_txt, got_txt),
                            ("slurs (count)", [n_slurs], [len(m.slurs)])):
        same = want == got
        ok &= same
        print(f"MusicXML {name}: {len(got) if name[0] != 's' else got[0]} "
              f"{'= dump' if same else '!= dump  <-- MISMATCH'}")
        if not same:
            print("  missing:", sorted(set(want) - set(got))[:8])
            print("  extra:  ", sorted(set(got) - set(want))[:8])
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
