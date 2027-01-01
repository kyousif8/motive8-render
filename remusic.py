"""Take the claimed Creatomate demo track out of finished renders and put Motive8's own music in.

usage: remusic.py yt-48 yt-49 ...   -> clean/<name>.mp4 (picture untouched, only the sound changes)
The old track was mixed at a known level, so the exact same bed is rebuilt and subtracted from the sound,
which leaves the voice. Each file is then checked: it fails if any of the old track can still be measured.
"""
import os, subprocess, sys, numpy as np
from scipy.signal import correlate
import render2

OLD = "https://cdn.creatomate.com/demo/music3.mp3"
SR = 24000


def pcm(args):
    r = subprocess.run(["ffmpeg", "-v", "error", *args, "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], check=True, capture_output=True)
    return np.frombuffer(r.stdout, "<f4").astype(np.float64)


def match(x, bed):
    """Best alignment of bed in x: (lag, gain, correlation)."""
    c = correlate(x, bed, mode="full", method="fft")
    mid = len(bed) - 1
    w = c[mid - 4000:mid + 4001]
    lag = int(np.argmax(np.abs(w))) - 4000
    b = np.roll(bed, lag)
    return lag, float(x @ b / (b @ b)), float(x @ b / np.sqrt((x @ x) * (b @ b)))


def quiet(x, n=2400):
    """Level (dB) of the quietest tenth of the 0.1 s windows: the music under the pauses in the voice."""
    f = x[:len(x) // n * n].reshape(-1, n)
    return 20 * np.log10(np.percentile(np.sqrt((f ** 2).mean(1)), 10) + 1e-9)


def main(name):
    src, out = f"work/{name}.mp4", f"clean/{name}.mp4"
    render2.fetch(f"https://github.com/kyousif8/motive8-render/releases/download/renders/{name}.mp4", src)
    total = render2.duration(src)
    x = pcm(["-i", src])
    best = None
    for tot in (total, total - 0.02, total + 0.02):  # the fade point depends on the exact length
        af = (f"[1:a]volume=0.12,afade=t=out:st={max(tot - 2, 0):.2f}:d=2[m];[0:a]anull[v];"
              "[v][m]amix=inputs=2:duration=first:normalize=0[a]")
        bed = pcm(["-f", "lavfi", "-t", f"{total:.3f}", "-i", f"anullsrc=r={SR}:cl=mono", "-stream_loop", "-1",
                   "-i", "work/old", "-filter_complex", af, "-map", "[a]"])
        bed = np.pad(bed, (0, max(0, len(x) - len(bed))))[:len(x)]
        lag, g, rho = match(x, bed)
        y = x - g * np.roll(bed, lag)
        if best is None or quiet(y) < best[0]:
            best = (quiet(y), y, lag, g, rho, bed)
    q, y, lag, g, rho, bed = best
    _, g2, rho2 = match(y, bed)
    print(f"{name}: lag {lag}, gain {g:.3f}, old-track match {rho:.3f} -> {rho2:.4f}, pauses {quiet(x):.1f} -> {q:.1f} dB")
    if not 0.9 < g < 1.1 or abs(rho2) > 0.02 or q > quiet(x) - 15:
        raise SystemExit(f"{name}: old track not cleanly removed; nothing published")
    # A soft gate drops what is left in the pauses, then the new bed goes under the voice as in render2.
    music = render2.own_music(name + ".mp4")
    af = (f"[1:a]agate=threshold=0.004:ratio=6:attack=5:release=120:range=0.02[v];"
          f"[2:a]volume=0.12,afade=t=out:st={max(total - 2, 0):.2f}:d=2[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-stream_loop", "-1", "-i", music, "-filter_complex", af, "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "128k", "-t", f"{total:.3f}", "-movflags", "+faststart", out],
                   input=y.astype("<f4").tobytes(), check=True)
    _, _, rho3 = match(pcm(["-i", out]), bed)
    print(f"{name}: final file, old-track match {rho3:.4f}, {render2.duration(out):.2f} s (was {total:.2f} s)")
    if abs(rho3) > 0.03 or abs(render2.duration(out) - total) > 0.1:
        raise SystemExit(f"{name}: final check failed")


if __name__ == "__main__":
    os.makedirs("work", exist_ok=True)
    os.makedirs("clean", exist_ok=True)
    render2.fetch(OLD, "work/old")
    bad = []
    for n in sys.argv[1:]:
        try:
            main(n)
        except (Exception, SystemExit) as e:
            bad.append(n)
            if os.path.exists(f"clean/{n}.mp4"):
                os.remove(f"clean/{n}.mp4")
            print("::error::" + str(e))
    print("failed:", bad or "none")
