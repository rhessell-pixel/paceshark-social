#!/usr/bin/env python3
"""UPBEAT reel music for the Instagram reels (11 Dec 2026, Ruan: the flyover tracks were too slow). Major keys, energy from the first bar.
14 Dec 2026 (Ruan: "the same song is being used, needs to be different every time"): every reel gets its OWN track, made at build time
from a seed (brand + date + post), so key, chords, tempo, drum feel and melody all change. Usage:
  make-reel-music.py --seed ps-2026-12-14-1 --dur 22 --out reel-music.m4a [--brand ps|lh]
Synthesised from scratch (pads, bass, plucks, soft kick), so there is nothing to license. Needs numpy and ffmpeg."""
import numpy as np, subprocess, sys, os
SR = 44100
def midi(n): return 440.0 * 2 ** ((n - 69) / 12)
def env(n, a, r, sr=SR):
    t = np.arange(n) / sr; e = np.minimum(t / max(a, 1e-4), 1.0); e *= np.exp(-t / r) if r else 1; return e
def saw(f, n, det=(0.0, 0.07, -0.07)):
    t = np.arange(n) / SR; out = np.zeros(n)
    for d in det: out += 2 * ((t * f * (1 + d / 100 * 3)) % 1.0) - 1
    return out / len(det)
def lowpass(x, cutoff):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / (1 + (f / cutoff) ** 4); return np.fft.irfft(X, len(x))
def reverb(x, secs=2.2, mix=0.28, seed=1):
    rng = np.random.default_rng(seed); n = int(SR * secs); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 3.0); ir = lowpass(ir, 5000)
    L = len(x) + n; y = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)[:len(x)]
    y /= np.max(np.abs(y)) + 1e-9; return x * (1 - mix) + y * mix * 1.6
def track(prog, bpm, seed, dur=75.0, lead=None):
    rng = np.random.default_rng(seed); beat = 60 / bpm; bar = beat * 4; N = int(SR * dur)
    L = np.zeros(N); R = np.zeros(N)
    def add(buf, s, x, pan=0.5):
        a = int(s * SR); b = min(N, a + len(x))
        if a >= N or b <= a: return
        L[a:b] += x[:b - a] * (1 - pan) * 2 * 0.5; R[a:b] += x[:b - a] * pan * 2 * 0.5
    nbars = int(dur / bar) + 1
    for bi in range(nbars):
        root, third, fifth, seventh = prog[bi % len(prog)]
        t0 = bi * bar; section = min(bi // 4 + 1, 3)   # builds up every 4 bars
        n = int(SR * bar * 1.15)
        pad = sum(saw(midi(m), n) for m in (root + 12, third + 12, fifth + 12, seventh + 12)) / 4
        pad = lowpass(pad, 900 + 600 * section) * env(n, 0.8, 0) * np.minimum(1, (n - np.arange(n)) / (SR * 0.5))
        add(None, t0, pad * (0.30 + 0.05 * section), 0.5)
        if section >= 1:   # bass, 8th notes
            for k in range(8):
                nn = int(SR * beat / 2 * 1.9); bt = np.sin(2 * np.pi * midi(root - 12) * np.arange(nn) / SR) * env(nn, 0.005, 0.35)
                add(None, t0 + k * beat / 2, bt * 0.42, 0.5)
        if section >= 0:   # soft kick on every beat
            for k in range(4):
                nn = int(SR * 0.28); tt = np.arange(nn) / SR; f = 48 + 90 * np.exp(-tt * 30)
                kick = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 11)
                add(None, t0 + k * beat, kick * 0.9, 0.5)
        for k in (1, 3):   # clap on beats 2 and 4
            nn = int(SR * 0.12); cl = rng.standard_normal(nn) * np.exp(-np.arange(nn) / SR * 38)
            add(None, t0 + k * beat, lowpass(cl, 6000) * 0.22, 0.45)
        if section >= 1:   # hats on every 8th note
            for k in range(8):
                nn = int(SR * 0.05); h = rng.standard_normal(nn) * np.exp(-np.arange(nn) / SR * 90)
                add(None, t0 + k * beat / 2 + (beat / 2 if k % 2 == 0 else 0) * 0, h * (0.10 if k % 2 else 0.05), 0.62)
        if section >= 1:   # 16th plucked arpeggio, panned left/right
            chord = [root + 12, third + 12, fifth + 12, seventh + 12, fifth + 12, third + 12]
            for k in range(16):
                m = chord[k % len(chord)] + (12 if section >= 3 and k % 8 == 7 else 0); nn = int(SR * 0.45)
                tt = np.arange(nn) / SR; f = midi(m)
                p = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(4 * np.pi * f * tt) + 0.15 * np.sin(6 * np.pi * f * tt)) * np.exp(-tt * 7)
                add(None, t0 + k * beat / 4, p * 0.16, 0.25 + 0.5 * (k % 2))
        if lead and section >= 2 and bi % 2 == 0:   # simple lead line over every second bar
            for j, (off, m) in enumerate(lead[(bi // 2) % len(lead)]):
                nn = int(SR * beat * 1.6); tt = np.arange(nn) / SR
                s = lowpass(saw(midi(m), nn, (0, 0.05, -0.05)), 2600) * env(nn, 0.03, 0.9)
                add(None, t0 + off * beat, s * 0.20, 0.5)
    m = np.stack([reverb(L, seed=seed), reverb(R, seed=seed + 7)], 1)
    peak = np.max(np.abs(m)); m = m / peak * 0.89
    fade = np.minimum(1, np.arange(len(m)) / (SR * 1.0)); m *= fade[:, None]
    return m

# Chord progressions as scale degrees in a major key: (root, third, fifth, seventh) offsets from the key's tonic.
DEG = {"I": (0, 4, 7, 11), "ii": (2, 5, 9, 12), "iii": (4, 7, 11, 14), "IV": (5, 9, 12, 16), "V": (7, 11, 14, 17), "vi": (9, 12, 16, 19)}
PROGS = [["I", "V", "vi", "IV"], ["vi", "IV", "I", "V"], ["I", "IV", "vi", "V"], ["IV", "I", "V", "vi"], ["I", "vi", "IV", "V"],
         ["ii", "V", "I", "vi"], ["I", "iii", "IV", "V"], ["IV", "V", "iii", "vi"], ["vi", "V", "IV", "V"], ["I", "V", "IV", "IV"]]
LEAD_SHAPES = [[[(0, 12), (1, 16), (2, 12), (3, 11)], [(0, 7), (1.5, 9), (2.5, 12)]], [[(0, 16), (0.5, 12), (1, 16), (2, 19)], [(0, 12), (2, 11), (3, 7)]],
               [[(0, 7), (0.5, 9), (1, 12), (2, 14), (3, 12)], [(0, 16), (2, 14)]], [[(0, 19), (1, 16), (1.5, 14), (2, 12)], [(0, 9), (1, 11), (2, 12), (3, 14)]],
               [[(0, 12), (0.75, 14), (1.5, 16), (3, 19)], [(0, 21), (1, 19), (2, 16)]], [[(0, 4), (1, 7), (2, 12), (2.5, 11), (3, 7)], [(0, 9), (2, 7)]]]
def make(seed_text, dur, brand="ps"):
    import hashlib
    h = int(hashlib.sha256(seed_text.encode()).hexdigest(), 16)
    r = np.random.default_rng(h % (2 ** 32))
    lo, hi = (126, 142) if brand == "ps" else (112, 128)   # PaceShark: faster, running energy. Lekker Hustle: groovier.
    bpm = int(r.integers(lo, hi + 1))
    tonic = 45 + int(r.integers(0, 12))                    # any key from A2 up to G#3
    prog = [tuple(tonic + d for d in DEG[x]) for x in PROGS[int(r.integers(0, len(PROGS)))]]
    lead = [[(o, tonic + 24 + n) for o, n in bar] for bar in LEAD_SHAPES[int(r.integers(0, len(LEAD_SHAPES)))]]
    return track(prog, bpm, int(r.integers(1, 10 ** 6)), dur=dur, lead=lead), bpm, tonic

def write(pcm, path):
    pcm = (pcm * 32767).astype("<i2")
    p = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "aac", "-b:a", "160k", path], input=pcm.tobytes())
    return p.returncode

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed"); ap.add_argument("--dur", type=float, default=30.0); ap.add_argument("--out"); ap.add_argument("--brand", default="ps")
    a = ap.parse_args()
    if not a.seed or not a.out: sys.exit("need --seed and --out")
    pcm, bpm, tonic = make(a.seed, max(6.0, a.dur + 1.0), a.brand)
    rc = write(pcm, a.out); print(f"music {a.seed}: {bpm} BPM, key {tonic % 12}, rc {rc}"); sys.exit(rc)
