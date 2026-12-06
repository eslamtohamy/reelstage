"""Evidence for S2 (take map) and S3 (cut points). Never set cut points from whisper word times: they drift up to 1 s.

  python tools/analyze.py <reel> silences [T0 T1] [--db -32] [--min 0.12]   pauses (where clean cuts can go)
  python tools/analyze.py <reel> loudness T0 T1                            20 ms loudness bars (cut points in connected speech)
  python tools/analyze.py <reel> words T0 T1                               transcribe ONE short slice to see which words sit there
  python tools/analyze.py <reel> frames T0 T1 [--crop eyes|mouth|full]     contact sheet, 1 tile per frame, labelled with frame numbers
All times are seconds in source/working.mp4. Output images go to <reel>/analysis/.
"""
import argparse
import math
import re
import struct
import wave

from common import load, probe, reel_dir, run, whisper_cli, whisper_model


def silences(reel, t0, t1, db, mind):
    args = ["ffmpeg", "-v", "info"] + (["-ss", str(t0), "-to", str(t1)] if t1 else []) + \
           ["-i", str(reel / "source/audio.wav"), "-af", f"silencedetect=noise={db}dB:d={mind}", "-f", "null", "-"]
    import subprocess
    err = subprocess.run(args, capture_output=True, text=True).stderr
    off = t0 or 0
    s = [float(x) + off for x in re.findall(r"silence_start: ([\d.]+)", err)]
    e = [float(x) + off for x in re.findall(r"silence_end: ([\d.]+)", err)]
    for i, a in enumerate(s):
        b = e[i] if i < len(e) else None
        print(f"pause {a:7.2f} - {b:7.2f}  ({(b - a):.2f}s)" if b else f"pause {a:7.2f} - end")


def loudness(reel, t0, t1):
    w = wave.open(str(reel / "source/audio.wav"))
    sr = w.getframerate()
    w.setpos(int(t0 * sr))
    n = int((t1 - t0) * sr)
    d = struct.unpack("<%dh" % n, w.readframes(n))
    step = int(0.02 * sr)
    for i in range(0, n - step, step):
        a = d[i:i + step]
        v = 20 * math.log10(math.sqrt(sum(x * x for x in a) / len(a)) / 32768 + 1e-9)
        print(f"{t0 + i / sr:7.2f} {v:6.1f} " + "#" * max(0, int((v + 60) / 1.5)))


def words(reel, t0, t1, lang):
    seg = reel / "analysis" / "slice.wav"
    seg.parent.mkdir(exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(t0), "-to", str(t1), "-i", str(reel / "source/audio.wav"),
         "-af", "apad=pad_dur=0.6", str(seg)])
    print(run([whisper_cli(), "-m", str(whisper_model()), "-l", lang, "-t", "4", "-np", "-nt", "-f", str(seg)], capture=True).strip())


def frames(reel, t0, t1, crop):
    info = probe(reel / "source/working.mp4")
    fps, w, h = info["fps"], info["width"], info["height"]
    f0, f1 = int(t0 * fps), int(t1 * fps)
    crops = {"eyes": f"crop={int(w*0.42)}:{int(h*0.13)}:{int(w*0.29)}:{int(h*0.32)},", "mouth": f"crop={int(w*0.28)}:{int(h*0.1)}:{int(w*0.36)}:{int(h*0.45)},", "full": ""}
    out = reel / "analysis" / f"frames-{f0}-{f1}-{crop}.jpg"
    out.parent.mkdir(exist_ok=True)
    cols = min(8, f1 - f0 + 1)
    rows = math.ceil((f1 - f0 + 1) / cols)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(reel / "source/working.mp4"), "-vf",
         f"select='between(n\\,{f0}\\,{f1})',{crops[crop]}scale=220:-1,drawtext=text='%{{frame_num}}':start_number={f0}:x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.5,tile={cols}x{rows}",
         "-vsync", "0", "-frames:v", "1", str(out)])
    print(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel")
    ap.add_argument("cmd", choices=["silences", "loudness", "words", "frames"])
    ap.add_argument("t0", nargs="?", type=float)
    ap.add_argument("t1", nargs="?", type=float)
    ap.add_argument("--db", type=float, default=-32)
    ap.add_argument("--min", type=float, default=0.12)
    ap.add_argument("--crop", default="full", choices=["eyes", "mouth", "full"])
    a = ap.parse_args()
    reel = reel_dir(a.reel)
    if a.cmd == "silences":
        silences(reel, a.t0, a.t1, a.db, a.min)
    elif a.cmd == "loudness":
        loudness(reel, a.t0, a.t1)
    elif a.cmd == "words":
        words(reel, a.t0, a.t1, load(reel).get("language", "ar"))
    else:
        frames(reel, a.t0, a.t1, a.crop)


if __name__ == "__main__":
    main()
