"""S4 Captions.  python tools/captions.py <reel>

Input  <reel>/captions_source.json : {"lines": [[["word", source_start_seconds], ...], ...]}
        Words in the script's wording (speaker's dialect kept, typos fixed), one list per on-screen line.
        Times are in source/working.mp4 seconds, anchored on pauses / lip movement (tools/analyze.py), not raw whisper.
Output <reel>/captions.json : same lines, word starts mapped onto the APPROVED cut's timeline.
Words that fall in cut-out material are reported and dropped (a line left empty is dropped too).
"""
import json
from datetime import date

from common import load, log_stage, reel_dir, save, stage


def main():
    import sys
    reel = reel_dir(sys.argv[1])
    man = load(reel)
    cut = stage(man, "S3-cut")
    fps = cut["fps"]
    src = json.loads((reel / "captions_source.json").read_text(encoding="utf-8"))

    def to_out(t):
        f, acc = t * fps, 0
        for a, b, _ in cut["edl_frames"]:
            if a <= f < b:
                return round((acc + f - a) / fps, 3)
            acc += b - a
        return None

    lines, dropped = [], []
    for ln in src["lines"]:
        words = []
        for w, t in ln:
            o = to_out(t)
            (words.append({"text": w, "start": o, "source_start": t}) if o is not None else dropped.append((w, t)))
        if words:
            lines.append({"words": words})
    out = {"cut_version": cut["version"], "fps": fps, "lines": lines}
    (reel / "captions.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log_stage(man, {"stage": "S4-captions", "version": f"for-cut-{cut['version']}", "status": "built", "file": "captions.json", "date": str(date.today())})
    save(reel, man)
    for i, ln in enumerate(lines):
        print(f"line {i:2d} @ {ln['words'][0]['start']:6.3f}s  " + " ".join(w["text"] for w in ln["words"]))
    if dropped:
        print("\nWARNING, words outside the cut (dropped):", dropped)
    print("\nSet content.anchors in reel.json to these line numbers (which line starts each beat).")


if __name__ == "__main__":
    main()
