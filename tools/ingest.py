"""S1 Ingest + S2 raw transcript.  python tools/ingest.py <video> <reel-name> [--lang ar]

Creates reels/<reel-name>/ with:
  source/original.<ext>   copy of the video (untouched)
  source/working.mp4      1080-wide working copy at the source fps (HDR is tone-mapped to SDR)
  source/audio.wav        16 kHz mono for analysis
  transcript.txt          whisper segments with times: the starting point of the take map (S2)
  reel.json               manifest skeleton (content to be filled in S5)
"""
import argparse
import shutil
from datetime import date

from common import REELS, log_stage, probe, run, save, whisper_cli, whisper_model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("name")
    ap.add_argument("--lang", default="ar")
    ap.add_argument("--model", default="small")
    a = ap.parse_args()

    reel = REELS / a.name
    src = reel / "source"
    src.mkdir(parents=True, exist_ok=True)
    from pathlib import Path
    vid = Path(a.video)
    orig = src / f"original{vid.suffix.lower()}"
    if not orig.exists():
        shutil.copy2(vid, orig)
    info = probe(orig)
    print("source:", info)

    # long side 1920, short side 1080 (vertical or horizontal kept as shot); HDR -> SDR
    vf = "scale=1080:1920" if info["height"] >= info["width"] else "scale=1920:1080"
    if info["hdr"]:
        vf = "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv," + vf
    work = src / "working.mp4"
    if not work.exists():
        run(["ffmpeg", "-y", "-v", "error", "-threads", "2", "-i", str(orig), "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf,
             "-r", str(info["fps"]), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(work)])
    wav = src / "audio.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(work), "-vn", "-ac", "1", "-ar", "16000", str(wav)])

    out = run([whisper_cli(), "-m", str(whisper_model(a.model)), "-l", a.lang, "-t", "4", "-np", "-f", str(wav)], capture=True)
    (reel / "transcript.txt").write_text(out, encoding="utf-8")
    print(out)

    man = {"reel": a.name, "language": a.lang, "created": str(date.today()),
           "source": {"original": str(orig.relative_to(reel)), "working_copy": "source/working.mp4", **info},
           "content": {}, "stages": []}
    log_stage(man, {"stage": "S1-ingest", "version": "v1", "status": "approved", "file": "source/working.mp4", "date": str(date.today())})
    save(reel, man)
    print(f"\nreel ready: {reel}\nNext (S2): map the takes from transcript.txt with tools/analyze.py, show the keep-list for approval.")


if __name__ == "__main__":
    main()
