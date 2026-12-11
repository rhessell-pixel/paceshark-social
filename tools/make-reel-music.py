#!/usr/bin/env python3
"""UPBEAT reel music for the PaceShark Instagram reels (11 Dec 2026, Ruan: the flyover tracks were too slow). 126-138 BPM, major keys, energy from the first bar.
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

# I-V-vi-IV style major progressions, (root, third, fifth, seventh) midi notes
C1 = [(48, 52, 55, 59), (55, 59, 62, 66), (57, 60, 64, 67), (53, 57, 60, 64)]   # C  G  Am F
G1 = [(55, 59, 62, 66), (50, 54, 57, 61), (52, 55, 59, 62), (48, 52, 55, 59)]   # G  D  Em C
D1 = [(50, 54, 57, 61), (57, 61, 64, 68), (59, 62, 66, 69), (55, 59, 62, 66)]   # D  A  Bm G
leads = [[[(0, 76), (1, 79), (2, 76), (3, 74)], [(0, 72), (1.5, 74), (2.5, 76)]], [[(0, 79), (0.5, 76), (1, 79), (2, 81)], [(0, 76), (2, 74), (3, 72)]]]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music"); os.makedirs(out, exist_ok=True)
for i, (prog, bpm) in enumerate([(C1, 128), (G1, 132), (D1, 138)], 1):
    pcm = (track(prog, bpm, i * 17, dur=40.0, lead=leads[i % 2]) * 32767).astype("<i2")
    p = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "aac", "-b:a", "160k",
                        os.path.join(out, f"track-{i}.m4a")], input=pcm.tobytes()); print("made", i, p.returncode)
