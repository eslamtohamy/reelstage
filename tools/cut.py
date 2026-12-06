"""S3 Cut.  python tools/cut.py <reel> <version> --edl '[[in,out,zoom],...]' [--note "..."] [--raw-audio]

EDL = source frame numbers of source/working.mp4 (end exclusive) + zoom (1.0 / 1.08 alternating hides jump cuts).
Straight cuts only: picture and sound switch on the same frame. 12 ms declick fade at every join.
Audio is cleaned once at the end (highpass 80 Hz, light denoise, loudness -14 LUFS) unless --raw-audio.
Writes cuts/cut-<version>.mp4 and logs stage S3-cut <version> as "built" (approve with tools/stage.py).
"""
import argparse
import json
from datetime import date

from common import load, log_stage, reel_dir, run, save

FADE = 0.012


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel")
    ap.add_argument("version")
    ap.add_argument("--edl", required=True)
    ap.add_argument("--note", default="")
    ap.add_argument("--raw-audio", action="store_true")
    a = ap.parse_args()
    reel = reel_dir(a.reel)
    man = load(reel)
    fps = man["source"]["fps"]
    w, h = (1080, 1920) if man["source"]["height"] >= man["source"]["width"] else (1920, 1080)
    edl = json.loads(a.edl)

    parts, labels, t, starts = [], "", 0, []
    for i, (fa, fb, z) in enumerate(edl):
        v = f"[0:v]trim=start_frame={fa}:end_frame={fb},setpts=PTS-STARTPTS"
        if z != 1:
            v += f",scale=iw*{z}:ih*{z},crop={w}:{h}"
        parts.append(v + f",setsar=1[v{i}]")
        d = (fb - fa) / fps
        parts.append(f"[0:a]atrim=start={fa / fps:.6f}:end={fb / fps:.6f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d={FADE},afade=t=out:st={d - FADE:.6f}:d={FADE}[a{i}]")
        labels += f"[v{i}][a{i}]"
        starts.append(round(t / fps, 3))
        t += fb - fa
    clean = "" if a.raw_audio else ";[ac]highpass=f=80,afftdn=nf=-25,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    parts.append(f"{labels}concat=n={len(edl)}:v=1:a=1[v][{'a' if a.raw_audio else 'ac'}]" + clean)

    out = reel / "cuts" / f"cut-{a.version}.mp4"
    out.parent.mkdir(exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-threads", "2", "-i", str(reel / "source/working.mp4"), "-filter_complex", ";".join(parts),
         "-map", "[v]", "-map", "[a]", "-r", str(fps), "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out)])
    dur = round(t / fps, 3)
    log_stage(man, {"stage": "S3-cut", "version": a.version, "status": "built", "file": str(out.relative_to(reel)).replace("\\", "/"),
                    "edl_frames": edl, "fps": fps, "shot_starts": starts, "duration": dur, "note": a.note, "date": str(date.today())})
    save(reel, man)
    for i, (fa, fb, z) in enumerate(edl):
        print(f"shot {i + 1}: out {starts[i]:6.3f}s  src {fa / fps:7.3f}-{fb / fps:7.3f}s  zoom {z}")
    print(f"{out}  ({dur}s)")


if __name__ == "__main__":
    main()
