"""Audio previews: render an orchestral MusicXML with SFZ sample libraries (M3, D16).

A small sampler written for previews, not a general SFZ player. It supports the subset that
Sonatina Symphonic Orchestra (SSO) uses for the patches below: regions with key and velocity
ranges, pitch_keycenter/transpose/tune, volume, offset, loops (loop_continuous/loop_sustain),
round robins (seq_length/seq_position), amplitude envelope (attack, vel2attack, decay,
sustain, release), a one-pole low-pass with velocity and key tracking, #define and #include.
Vibrato LFOs, CC modulation, key switches and release triggers are ignored.

Expression comes from the score itself, not from MIDI: each part's dynamics and hairpins
(salieri.marks) make a level curve; the level at a note's onset picks its velocity (sample
layer, brightness) and the curve during the note scales its gain, so hairpins swell on held
notes. "con sord." darkens and softens a string part (SSO has no muted strings); "pizz." and
staccato switch to those patches.

Positions are read with the MusicXML's own clock (music21 stretches a pickup bar that holds a
whole-bar rest, which would shift some parts against others).
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np

from .marks import LEVELS, read_part_marks

SR = 44100
NOTE_PCS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
VELOCITY = [22, 36, 50, 64, 78, 92, 108, 124]          # ppp .. fff
TARGET_RMS_DB = -20.0                                   # per-patch loudness calibration

# part-name keyword -> (sustain patch, {technique: patch}, pan -1..1)
SSO = {
    "Piccolo": ("Woodwinds - Notation/Piccolo Solo Sustain (looped).sfz", {}, 0.0),
    "Flute": ("Woodwinds - Notation/Flute Solo 1 Sustain (looped).sfz", {}, -0.15),
    "Oboe": ("Woodwinds - Notation/Oboe Solo Sustain (looped).sfz", {}, 0.1),
    "Clarinet": ("Woodwinds - Notation/Clarinet Solo Sustain (looped).sfz", {}, -0.2),
    "Bassoon": ("Woodwinds - Notation/Bassoon Solo Sustain (looped).sfz", {}, 0.2),
    "Horn": ("Brass - Notation/Horn Solo Sustain (looped).sfz", {}, -0.35),
    "Trumpet": ("Brass - Notation/Trumpet Solo Sustain (looped).sfz", {}, 0.35),
    "Timpani": ("Percussion/Timpani.sfz", {}, 0.0),
    "Violin I": ("Strings - Notation/1st Violins Sustain.sfz",
                 {"pizz": "Strings - Notation/1st Violins Pizzicato.sfz",
                  "staccato": "Strings - Notation/1st Violins Staccato.sfz"}, -0.6),
    "Violin II": ("Strings - Notation/2nd Violins Sustain.sfz",
                  {"pizz": "Strings - Notation/2nd Violins Pizzicato.sfz",
                   "staccato": "Strings - Notation/2nd Violins Staccato.sfz"}, -0.3),
    "Viola": ("Strings - Notation/Violas Sustain.sfz",
              {"pizz": "Strings - Notation/Violas Pizzicato.sfz",
               "staccato": "Strings - Notation/Violas Staccato.sfz"}, 0.2),
    "Violoncello": ("Strings - Notation/Celli Sustain.sfz",
                    {"pizz": "Strings - Notation/Celli Pizzicato.sfz",
                     "staccato": "Strings - Notation/Celli Staccato.sfz"}, 0.45),
    "Contrabass": ("Strings - Notation/Basses Sustain.sfz",
                   {"pizz": "Strings - Notation/Basses Pizzicato.sfz",
                    "staccato": "Strings - Notation/Basses Staccato.sfz"}, 0.6),
}
LIBRARY_DIRS = [os.environ.get("SALIERI_SSO", ""),
                str(Path.home() / ".cache" / "salieri" / "sso"),
                str(Path.home() / ".cache" / "salieri" / "sso" / "Sonatina Symphonic Orchestra")]


class LibraryMissing(RuntimeError):
    pass


def find_library(path: str | Path | None = None) -> Path:
    """The SSO folder (the one holding 'Strings - Notation'). Set SALIERI_SSO or pass path."""
    for c in ([str(path)] if path else []) + LIBRARY_DIRS:
        if c and (Path(c) / "Strings - Notation").is_dir():
            return Path(c)
    raise LibraryMissing(
        "Sonatina Symphonic Orchestra not found. Get it with\n"
        "  git clone --depth 1 https://github.com/peastman/sso ~/.cache/salieri/sso-repo\n"
        "  ln -s '~/.cache/salieri/sso-repo/Sonatina Symphonic Orchestra' ~/.cache/salieri/sso\n"
        "or set SALIERI_SSO to the 'Sonatina Symphonic Orchestra' folder.")


# --------------------------------------------------------------------------- SFZ

def note_number(v: str) -> int:
    v = v.strip().lower()
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    m = re.fullmatch(r"([a-g])([#b]?)(-?\d+)", v)
    if not m:
        raise ValueError(f"bad SFZ note {v!r}")
    pc = NOTE_PCS[m.group(1)] + (1 if m.group(2) == "#" else -1 if m.group(2) == "b" else 0)
    return 12 * (int(m.group(3)) + 1) + pc


def _expand(path: Path, root: Path, defines: dict) -> str:
    text = path.read_text("utf-8", errors="replace")
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    out = []
    for line in text.splitlines():
        line = line.split("//", 1)[0].rstrip()
        m = re.match(r"\s*#define\s+(\$\w+)\s+(.*)", line)
        if m:
            defines[m.group(1)] = m.group(2).strip()
            continue
        for k in sorted(defines, key=len, reverse=True):
            line = line.replace(k, defines[k])
        m = re.match(r'\s*#include\s+"([^"]+)"', line)
        if m:
            out.append(_expand(root / m.group(1), root, defines))
            continue
        out.append(line)
    return "\n".join(out)


@dataclass
class Region:
    op: dict
    sample: Path

    def get(self, k, default=None):
        return self.op.get(k, default)

    def f(self, k, default=0.0) -> float:
        return float(self.op.get(k, default))


@dataclass
class Patch:
    path: Path
    regions: list
    trim: float = 1.0
    rr: dict = field(default_factory=dict)

    def pick(self, key: int, vel: int):
        cands = []
        for r in self.regions:
            if r.get("trigger", "attack") != "attack":
                continue
            if any(k.startswith(("sw_", "on_lo", "on_hi")) for k in r.op):
                continue
            lo = note_number(r.get("lokey", r.get("key", "0")))
            hi = note_number(r.get("hikey", r.get("key", "127")))
            vlo = int(r.get("lovel", r.get("xfin_lovel", 1)))
            vhi = int(r.get("hivel", r.get("xfout_hivel", 127)))
            if lo <= key <= hi and vlo <= vel <= vhi:
                cands.append(r)
        if not cands:
            return None
        seq = [r for r in cands if "seq_length" in r.op]
        if seq:
            n = int(seq[0].get("seq_length"))
            k = (key, n)
            pos = self.rr.get(k, 0) % n + 1
            self.rr[k] = pos
            hit = [r for r in seq if int(r.get("seq_position", 1)) == pos]
            if hit:
                return hit[0]
        return cands[0]


def parse_sfz(path: str | Path) -> Patch:
    path = Path(path)
    text = _expand(path, path.parent, {})
    levels = {"control": {}, "global": {}, "master": {}, "group": {}}
    order = ["control", "global", "master", "group", "region"]
    regions, current, cur_head = [], None, None

    def flush():
        if cur_head == "region" and current is not None and "sample" in current:
            op = {}
            for h in ("global", "master", "group"):
                op.update(levels[h])
            op.update(current)
            base = path.parent / levels["control"].get("default_path", "")
            regions.append(Region(op, (base / op["sample"].replace("\\", "/")).resolve()))

    for tok in re.split(r"(<\w+>)", text):
        m = re.fullmatch(r"<(\w+)>", tok)
        if m:
            flush()
            cur_head = m.group(1)
            if cur_head == "region":
                current = {}
            elif cur_head in levels:
                for h in order[order.index(cur_head):-1]:
                    levels[h] = {}
                current = levels[cur_head]
            else:                      # <curve>, <effect>, ...: not used here
                current = None
            continue
        if current is None:
            continue
        for line in tok.splitlines():
            for part in re.split(r"\s+(?=[A-Za-z_0-9]+=)", line.strip()):
                if "=" in part:
                    k, v = part.split("=", 1)
                    current[k.strip()] = v.strip()
    flush()
    return Patch(path, regions)


@lru_cache(maxsize=512)
def _sample(path: str) -> tuple:
    import soundfile as sf
    data, sr = sf.read(path, dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    return data[:, :2], sr


def _lowpass(x: np.ndarray, fc: float) -> np.ndarray:
    from scipy.signal import lfilter
    fc = min(max(fc, 20.0), SR * 0.45)
    a = math.exp(-2 * math.pi * fc / SR)
    return lfilter([1 - a], [1, -a], x, axis=0)


def render_note(region: Region, key: int, vel: int, hold_s: float, gain=None,
                dark: float = 1.0) -> np.ndarray:
    """One note as a stereo float array (hold + release). gain: callable(t_seconds) -> factor."""
    data, sr0 = _sample(str(region.sample))
    semis = key - note_number(region.get("pitch_keycenter", str(key))) + region.f("transpose")
    ratio = 2 ** (semis / 12 + region.f("tune") / 1200) * sr0 / SR
    release = max(region.f("ampeg_release", 0.05), 0.02)
    n = int((hold_s + release) * SR)
    pos = region.f("offset") + ratio * np.arange(n)
    L = len(data) - 1
    ls, le = int(region.f("loop_start", 0)), int(region.f("loop_end", 0))
    looped = region.get("loop_mode", "no_loop") in ("loop_continuous", "loop_sustain") and le > ls
    if not looped and pos[-1] >= L and L > SR // 4 and region.get("loop_mode") != "one_shot" \
            and region.f("ampeg_sustain", 100) > 0:
        ls, le, looped = int(L * 0.55), int(L * 0.9), True       # long note on a short sample
    if looped:
        over = pos >= le
        pos[over] = ls + np.mod(pos[over] - ls, le - ls)
    pos = np.minimum(pos, L)
    i = pos.astype(np.int64)
    frac = (pos - i)[:, None]
    out = data[i] * (1 - frac) + data[np.minimum(i + 1, L)] * frac
    t = np.arange(n) / SR
    att = max(region.f("ampeg_attack") + region.f("ampeg_vel2attack") * vel / 127, 0.002)
    env = np.minimum(t / att, 1.0)
    dec = region.f("ampeg_decay") + region.f("ampeg_vel2decay") * vel / 127
    sus = region.f("ampeg_sustain", 100) / 100
    if dec > 0 and sus < 1:
        env *= sus + (1 - sus) * np.exp(-np.maximum(t - att, 0) / (dec / 5))
    rel = t > hold_s
    env[rel] *= np.exp(-(t[rel] - hold_s) / (release / 5))
    amp = 10 ** (region.f("volume") / 20) * (vel / 127) ** 2
    if gain is not None:
        env = env * gain(t)
    out = out * (env * amp)[:, None]
    if region.get("fil_type", "").startswith("lpf"):
        cents = region.f("fil_veltrack") * vel / 127 + region.f("fil_keytrack") * (
            key - note_number(region.get("fil_keycenter", "60")))
        out = _lowpass(out, region.f("cutoff", 20000) * 2 ** (cents / 1200) * dark)
    elif dark < 1:
        out = _lowpass(out, 6000 * dark)
    return out.astype(np.float32)


@lru_cache(maxsize=64)
def load_patch(path: str) -> Patch:
    p = parse_sfz(path)
    keys = []
    for r in p.regions:
        try:
            keys.append(note_number(r.get("pitch_keycenter", r.get("lokey", "60"))))
        except ValueError:
            pass
    if keys:   # calibrate: a middle note at mf for one second to TARGET_RMS_DB
        k = sorted(keys)[len(keys) // 2]
        r = p.pick(k, 78)
        if r is not None:
            x = render_note(r, k, 78, 1.0)
            rms = float(np.sqrt(np.mean(x[: SR] ** 2))) or 1e-6
            p.trim = 10 ** (TARGET_RMS_DB / 20) / rms
        p.rr.clear()
    return p


# --------------------------------------------------------------------------- score

@dataclass
class PNote:
    onset: Fraction
    dur: Fraction
    key: int
    staccato: bool = False
    technique: str = "arco"
    muted: bool = False


def _local(tag):
    return tag.rsplit("}", 1)[-1]


STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def read_part_notes(path: str | Path) -> dict[str, list[PNote]]:
    """Sounding notes of every part (ties merged, graces skipped), MusicXML clock."""
    root = ET.parse(str(path)).getroot()
    names = {}
    for sp in root.iter():
        if _local(sp.tag) == "score-part":
            pn = next((c for c in sp if _local(c.tag) == "part-name"), None)
            names[sp.get("id")] = (pn.text or "").strip() if pn is not None else sp.get("id")
    out = {}
    for part in (p for p in root if _local(p.tag) == "part"):
        notes, open_ties = [], {}
        divisions, transpose, m_start = 1, 0, Fraction(0)
        tech, muted = "arco", False
        for meas in (m for m in part if _local(m.tag) == "measure"):
            cur = longest = last_onset = Fraction(0)
            for el in meas:
                tag = _local(el.tag)
                if tag == "attributes":
                    d = el.find("divisions")
                    if d is not None:
                        divisions = int(d.text)
                    tr = el.find("transpose")
                    if tr is not None:
                        ch = tr.find("chromatic")
                        oc = tr.find("octave-change")
                        transpose = (int(ch.text) if ch is not None else 0) + \
                            12 * (int(oc.text) if oc is not None else 0)
                elif tag == "backup":
                    cur -= Fraction(int(el.find("duration").text), divisions)
                elif tag == "forward":
                    cur += Fraction(int(el.find("duration").text), divisions)
                    longest = max(longest, cur)
                elif tag == "direction":
                    for w in el.iter():
                        txt = (w.text or "").strip().lower() if _local(w.tag) == "words" else ""
                        if txt.startswith("pizz"):
                            tech = "pizz"
                        elif txt.startswith("arco"):
                            tech = "arco"
                        elif "senza sord" in txt:
                            muted = False
                        elif "con sord" in txt:
                            muted = True
                elif tag == "note":
                    if el.find("grace") is not None:
                        continue
                    chord = el.find("chord") is not None
                    dur = Fraction(int(el.find("duration").text), divisions) \
                        if el.find("duration") is not None else Fraction(0)
                    onset = last_onset if chord else cur
                    p = el.find("pitch")
                    if p is not None:
                        alter = p.find("alter")
                        key = 12 * (int(p.find("octave").text) + 1) + STEPS[p.find("step").text] + \
                            (round(float(alter.text)) if alter is not None else 0) + transpose
                        ties = {t.get("type") for t in el.findall("tie")}
                        t0 = m_start + onset
                        if "stop" in ties and key in open_ties:
                            n = open_ties[key]
                            n.dur = t0 + dur - n.onset
                            if "start" not in ties:
                                del open_ties[key]
                        else:
                            n = PNote(t0, dur, key, el.find(".//staccato") is not None, tech, muted)
                            notes.append(n)
                            if "start" in ties:
                                open_ties[key] = n
                    if not chord:
                        last_onset = cur
                        cur += dur
                        longest = max(longest, cur)
            m_start += longest
        out[names.get(part.get("id"), part.get("id"))] = sorted(notes, key=lambda n: n.onset)
    return out


def level_curve(marks, end_q: float, step: float = 0.125):
    """Level (0 = ppp .. 7 = fff, float) on a grid of `step` quarters, and the grid."""
    grid = np.arange(0, end_q + 4, step)
    base = np.full(len(grid), float(LEVELS.index("p")))
    dyn = sorted(marks.dynamics, key=lambda d: d.offset)
    for d in dyn:
        if d.level:
            base[grid >= float(d.offset) - 1e-9] = LEVELS.index(d.level)
    delta = np.zeros(len(grid))
    for h in marks.hairpins:
        a, b = float(h.start), float(h.end)
        B = np.interp(a, grid, base)
        nxt = next((d for d in dyn if d.level and b - 1e-9 <= float(d.offset) <= b + 1.0), None)
        T = LEVELS.index(nxt.level) if nxt else B + (1 if h.kind == "cresc" else -1)
        ramp = (grid >= a) & (grid < b)
        delta[ramp] += (grid[ramp] - a) / max(b - a, 1e-6) * (T - B)
        if nxt:
            hold = (grid >= b) & (grid < float(nxt.offset))
            delta[hold] += T - B
        else:   # a swell without a new dynamic returns to the level over a beat
            back = (grid >= b) & (grid < b + 1.5)
            delta[back] += (T - B) * (1 - (grid[back] - b) / 1.5)
    for d in dyn:
        if d.accent:
            a = float(d.offset)
            win = (grid >= a) & (grid < a + 0.75)
            delta[win] += 2 * (1 - (grid[win] - a) / 0.75)
    return grid, np.clip(base + delta, 0, len(LEVELS) - 1)


def _velocity(level: float) -> float:
    return float(np.interp(level, range(len(VELOCITY)), VELOCITY))


def _patch_for(name: str):
    for kw in sorted(SSO, key=len, reverse=True):
        if kw in name:
            return SSO[kw]
    return None


def _reverb(x: np.ndarray, seconds: float = 2.2, wet: float = 0.22) -> np.ndarray:
    from scipy.signal import fftconvolve
    rng = np.random.default_rng(7)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-t * 6.9 / seconds)[:, None]
    ir = _lowpass(ir, 5000)
    ir[: int(0.02 * SR)] = 0
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))
    tail = np.stack([fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], axis=1)
    return (1 - wet) * x + wet * tail


@dataclass
class AudioResult:
    wav: Path
    mp3: Path | None
    log: list


def render_audio(musicxml: str | Path, out_stem: str | Path, tempo: float = 100.0,
                 library: str | Path | None = None, parts: list[str] | None = None,
                 bars: tuple[float, float] | None = None, mp3: bool = True,
                 gain_db: float | None = None) -> AudioResult:
    """Render the score (or some parts / a quarter-note window) to WAV (+ MP3).

    tempo: quarter notes per minute. bars: (start, end) in quarter offsets.
    gain_db: fixed master gain instead of normalising the peak to -1 dBFS (for comparing
    renders, e.g. stems).
    """
    lib = find_library(library)
    notes = read_part_notes(musicxml)
    marks = read_part_marks(musicxml)
    sec = 60.0 / tempo
    lo, hi = bars if bars else (0.0, max((float(n.onset + n.dur) for ns in notes.values()
                                          for n in ns), default=0.0))
    total = int(((hi - lo) * sec + 4.0) * SR)
    mix = np.zeros((total, 2), np.float32)
    log = [f"tempo ♩ = {tempo:g}; library: Sonatina Symphonic Orchestra (SFZ, own sampler)"]
    for name, ns in notes.items():
        if parts and name not in parts:
            continue
        spec = _patch_for(name)
        if spec is None:
            log.append(f"{name}: no patch, skipped")
            continue
        sus_path, alt, pan = spec
        grid, lvl = level_curve(marks[name], hi)
        stem = np.zeros_like(mix)
        used = set()
        for n in ns:
            if not lo - 1e-9 <= float(n.onset) < hi - 1e-9:
                continue
            kind = "pizz" if n.technique == "pizz" else "staccato" if n.staccato else "sus"
            ppath = lib / (alt.get(kind) or sus_path)
            patch = load_patch(str(ppath))
            used.add(ppath.stem)
            on = float(n.onset)
            L0 = float(np.interp(on, grid, lvl))
            vel = int(round(_velocity(L0)))
            r = patch.pick(n.key, vel)
            if r is None:
                log.append(f"{name}: no sample for key {n.key} at bar offset {on}")
                continue
            hold = float(n.dur) * sec * (0.5 if n.staccato and kind == "sus" else 1.0)
            v0 = _velocity(L0)

            def gain(t, on=on, v0=v0):
                q = on + t / sec
                return (np.interp(np.interp(q, grid, lvl), range(len(VELOCITY)), VELOCITY) / v0) ** 2

            x = render_note(r, n.key, vel, hold, gain, dark=0.55 if n.muted else 1.0)
            x *= patch.trim * (0.7 if n.muted else 1.0)
            s = int((on - lo) * sec * SR)
            e = min(s + len(x), total)
            stem[s:e] += x[: e - s]
        lpan = math.cos((pan + 1) * math.pi / 4)
        rpan = math.sin((pan + 1) * math.pi / 4)
        stem[:, 0] *= lpan * math.sqrt(2)
        stem[:, 1] *= rpan * math.sqrt(2)
        mix += stem
        log.append(f"{name}: {', '.join(sorted(used))}; pan {pan:+.2f}")
    mix = _reverb(mix)
    if gain_db is None:
        peak = float(np.max(np.abs(mix))) or 1.0
        mix *= 10 ** (-1 / 20) / peak
    else:
        mix *= 10 ** (gain_db / 20)
    out_stem = Path(out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    wav = out_stem.with_suffix(".wav")
    import soundfile as sf
    sf.write(str(wav), mix, SR, subtype="PCM_16")
    mp3_path = None
    if mp3 and shutil.which("ffmpeg"):
        mp3_path = out_stem.with_suffix(".mp3")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-codec:a",
                        "libmp3lame", "-b:a", "160k", str(mp3_path)], check=True)
    return AudioResult(wav, mp3_path, log)
