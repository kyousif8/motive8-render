"""Compose Motive8's own background music (original, synthesised here from scratch, nobody else's recording or sample).

Run once: writes music/bed-1.mp3 ... bed-4.mp3 (soft piano over a warm pad, 84 s each).
"""
import subprocess, numpy as np
from scipy.signal import fftconvolve, butter, sosfilt

SR = 44100
LEN = 84.0
# (seed, bpm, root midi, chord degrees as semitone stacks, major?)
BEDS = [
    (811, 66, 57, [(0, 3, 7, 14), (8, 12, 15, 19), (3, 7, 10, 17), (10, 14, 17, 24), (5, 8, 12, 19), (3, 7, 10, 14)], (0, 2, 3, 7, 10)),
    (422, 72, 60, [(0, 4, 7, 14), (9, 12, 16, 23), (5, 9, 12, 16), (2, 5, 9, 12), (7, 12, 14, 19)], (0, 2, 4, 7, 9)),
    (937, 60, 55, [(0, 4, 7, 11), (4, 7, 11, 14), (9, 12, 16, 19), (5, 9, 12, 19), (0, 5, 7, 14), (7, 11, 14, 17), (5, 9, 12, 16)], (0, 2, 4, 7, 9)),
    (268, 76, 62, [(0, 3, 7, 10), (5, 8, 12, 15), (10, 14, 17, 21), (3, 7, 10, 14), (8, 12, 15, 22)], (0, 2, 3, 7, 10)),
]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def piano(m, vel, dur):
    t = np.arange(int(dur * SR)) / SR
    f, y = hz(m), np.zeros(int(dur * SR))
    for k in range(1, 9):
        fk = f * k * np.sqrt(1 + 0.0004 * k * k)
        if fk > 9000:
            break
        y += np.sin(2 * np.pi * fk * t) * np.exp(-t * (0.9 + 0.55 * k)) / k ** (1.9 - 0.5 * vel)
    y *= np.minimum(1, t / 0.006) * np.minimum(1, (dur - t) / 0.08)
    return y * vel


def pad(ms, dur, rng):
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros((len(t), 2))
    for m in ms:
        for c in (0, 1):
            for det in (-0.06, 0.05):
                ph = rng.uniform(0, 2 * np.pi)
                f = hz(m + det + rng.normal(0, 0.015))
                out[:, c] += np.sin(2 * np.pi * f * t + ph) + 0.28 * np.sin(4 * np.pi * f * t + ph) + 0.08 * np.sin(6 * np.pi * f * t)
    env = np.minimum(1, t / 1.6) * np.minimum(1, (dur - t) / 1.6)
    return out * env[:, None] * (1 + 0.12 * np.sin(2 * np.pi * 0.13 * t))[:, None]


def add(buf, y, at, pan=0.5):
    i = int(at * SR)
    n = min(len(y), len(buf) - i)
    if n <= 0:
        return
    if y.ndim == 1:
        y = np.stack([y * np.cos(pan * np.pi / 2), y * np.sin(pan * np.pi / 2)], 1)
    buf[i:i + n] += y[:n]


def compose(seed, bpm, root, chords, scale):
    rng = np.random.default_rng(seed)
    N = int(LEN * SR)
    dry, pads = np.zeros((N, 2)), np.zeros((N, 2))
    beat = 60 / bpm
    bar, t, i, last = 4 * beat, 0.0, 0, root + 12
    while t < LEN:
        ch = chords[i % len(chords)]
        add(pads, pad([root - 12 + ch[0]] + [root + x for x in ch[:3]], bar + 1.6, rng), t)
        add(dry, piano(root - 12 + ch[0], 0.55, 4.5), t, 0.42)
        pattern = rng.choice([0, 1, 2, 3, 2, 1], 6) if i % 2 else np.array([0, 1, 2, 3, 2, 1])
        for j, p in enumerate(pattern):
            add(dry, piano(root + ch[int(p)], 0.34 + 0.1 * rng.random(), 3.0), t + (0.5 + j * 0.5) * beat + rng.normal(0, 0.008), 0.35 + 0.3 * rng.random())
        if i >= 2:  # sparse melody from the scale, moving by small steps
            for b in sorted(rng.choice([0, 1, 1.5, 2, 3, 3.5], rng.integers(1, 4), replace=False)):
                opts = [root + 12 + 12 * o + s for o in (0, 1) for s in scale]
                near = [o for o in opts if 0 < abs(o - last) <= 5]
                last = int(rng.choice(near or opts))
                add(dry, piano(last, 0.5 + 0.15 * rng.random(), 3.8), t + b * beat + rng.normal(0, 0.01), 0.6)
        t += bar
        i += 1
    ir_t = np.arange(int(2.6 * SR)) / SR
    ir = rng.normal(0, 1, (len(ir_t), 2)) * np.exp(-ir_t * 2.4)[:, None]
    ir = sosfilt(butter(2, 3800, "low", fs=SR, output="sos"), ir, axis=0)
    ir /= np.sqrt((ir ** 2).sum(0))
    wet = np.stack([fftconvolve(dry[:, c], ir[:, c])[:N] for c in (0, 1)], 1)
    pads = sosfilt(butter(2, 1500, "low", fs=SR, output="sos"), pads, axis=0)
    mix = dry / np.abs(dry).max() + 0.45 * wet / np.abs(wet).max() + 0.42 * pads / np.abs(pads).max()
    tt = np.arange(N) / SR
    mix *= (np.minimum(1, tt / 0.4) * np.minimum(1, (LEN - tt) / 2.5))[:, None]
    return 0.85 * mix / np.abs(mix).max()


if __name__ == "__main__":
    for n, b in enumerate(BEDS, 1):
        y = (compose(*b) * 32767).astype("<i2").tobytes()
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                        "-af", "loudnorm=I=-17:TP=-1.5:LRA=7", "-ar", str(SR), "-b:a", "160k",
                        "-metadata", "title=Motive8 original bed %d" % n, "-metadata", "artist=Motive8", f"music/bed-{n}.mp3"],
                       input=y, check=True)
        print("music/bed-%d.mp3" % n)
