"""Measure A/V sync of an edited cut against its source.

For each output frame: which source frame is it (pixel match)?
For each output audio window: which source moment is it (cross-correlation)?
drift = audio_source_time - video_source_time. 0 = in sync. +ve = audio is late vs picture.

usage: python measure_sync.py <source.mp4> <cut.mp4> [zoom]
"""
import subprocess
import sys

import numpy as np

W, H = 54, 96
SR = 16000


def frames(path, fps, zoom=1.0):
    vf = f"fps={fps}"
    if zoom != 1.0:
        vf += f",scale=iw*{zoom}:ih*{zoom},crop=iw/{zoom}:ih/{zoom}"
    vf += f",scale={W}:{H},format=gray"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", vf, "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H * W).astype(np.float32)


def audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def match_frames(src, cut):
    # squared distance via ||a||^2 + ||b||^2 - 2ab
    d = (cut ** 2).sum(1)[:, None] + (src ** 2).sum(1)[None, :] - 2 * cut @ src.T
    return d.argmin(1), np.sqrt(d.min(1) / src.shape[1])


def locate_audio(src, win):
    n = len(src) + len(win)
    nfft = 1 << (n - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(src, nfft) * np.conj(np.fft.rfft(win, nfft)), nfft)[: len(src) - len(win)]
    energy = np.sqrt(np.convolve(src ** 2, np.ones(len(win)), "valid")[: len(c)]) + 1e-9
    ncc = c / energy / (np.linalg.norm(win) + 1e-9)
    i = int(ncc.argmax())
    return i / SR, float(ncc[i])


def main():
    src_path, cut_path = sys.argv[1], sys.argv[2]
    src_v, src_a, cut_a = frames(src_path, 24), audio(src_path), audio(cut_path)
    cut_fps = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=r_frame_rate", "-of", "csv=p=0", cut_path],
                                   capture_output=True, text=True).stdout.strip().split("/")[0])
    cut_v = frames(cut_path, cut_fps)
    idx, err = match_frames(src_v, cut_v)
    # zoomed segments: also try matching against the source scaled up
    if len(sys.argv) > 3:
        z = float(sys.argv[3])
        zidx, zerr = match_frames(frames(src_path, 24, z), cut_v)
        better = zerr < err
        idx, err = np.where(better, zidx, idx), np.where(better, zerr, err)

    win = int(0.4 * SR)
    print(f"{'out_t':>6} {'vid_src':>8} {'aud_src':>8} {'drift_ms':>9} {'ncc':>5} {'pix':>5}")
    t = 0.0
    while t + 0.4 < len(cut_a) / SR and int(t * cut_fps) < len(idx):
        seg = cut_a[int(t * SR): int(t * SR) + win]
        if np.sqrt((seg ** 2).mean()) > 0.005:  # skip silence
            a_src, ncc = locate_audio(src_a, seg)
            fi = int(round((t + 0.2) * cut_fps))
            fi = min(fi, len(idx) - 1)
            v_src = idx[fi] / 24 - (fi / cut_fps - t)  # video source time at window start
            print(f"{t:6.2f} {v_src:8.3f} {a_src:8.3f} {(a_src - v_src) * 1000:9.0f} {ncc:5.2f} {err[fi]:5.1f}")
        t += 0.25


if __name__ == "__main__":
    main()
