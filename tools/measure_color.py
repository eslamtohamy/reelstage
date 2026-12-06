"""Measure face vs background brightness, warmth and saturation, so a style's colour is matched by numbers, not by eye.

  python tools/measure_color.py <video-or-image> [--t 8] [--matte <mask.mp4>]

With --matte (from apply_style's matte/ folder), face = person pixels in the upper half, background = the rest.
Without it, face = centre box, background = top-right box (good enough for a centred talking head).
Prints luma (0-255), R-B (warmth: + warm, - cool) and chroma (saturation) for each region.
Rule from experience: match the RELATIONSHIP the reference has (e.g. background at or below face brightness),
never paste the reference's absolute colours onto different lighting.
"""
import argparse
import subprocess

import numpy as np


def frame(path, t, w, h, gray=False):
    args = ["ffmpeg", "-v", "error"] + (["-ss", str(t)] if t is not None else []) + ["-i", path, "-frames:v", "1",
            "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray" if gray else "rgb24", "-"]
    raw = subprocess.run(args, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape((h, w) if gray else (h, w, 3)).astype(float)


def stats(px):
    l = 0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]
    m = px.mean(0)
    return f"luma {l.mean():5.0f}   R-B {m[0] - m[2]:+5.0f}   chroma {(px.max(1) - px.min(1)).mean():4.0f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--t", type=float)
    ap.add_argument("--matte")
    a = ap.parse_args()
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", a.src],
                           capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h = (int(probe[0]) // 2) * 2, (int(probe[1]) // 2) * 2
    img = frame(a.src, a.t, w, h)
    if a.matte:
        m = frame(a.matte, a.t, w, h, gray=True) > 128
        upper = np.zeros_like(m)
        upper[: h // 2] = True
        face, bg = img[m & upper], img[~m]
    else:
        face = img[int(h * .33):int(h * .52), int(w * .37):int(w * .63)].reshape(-1, 3)
        bg = img[int(h * .08):int(h * .26), int(w * .65):int(w * .97)].reshape(-1, 3)
    print(f"face        {stats(face)}\nbackground  {stats(bg)}")


if __name__ == "__main__":
    main()
