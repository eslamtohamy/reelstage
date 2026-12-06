"""Study a reference channel before building a new style.  python tools/add_style_ref.py <channel-url-or-@handle> <style-name>

Downloads (analysis only, never republish) the 3 most-viewed and 2 most-recent Shorts into refs/<style-name>/,
then for each: upload date, duration, number of cuts and their times, a 1.5 fps contact sheet, 4 full frames,
and face/background colour measurements. Writes refs/<style-name>/REPORT.md for Claude to read.
Watch for: a channel's viral look and its current look can differ (check upload dates) - say which one you build.
"""
import re
import subprocess
import sys
from pathlib import Path

from common import KIT, run


def main():
    chan, name = sys.argv[1], sys.argv[2]
    url = chan if chan.startswith("http") else f"https://www.youtube.com/{chan if chan.startswith('@') else '@' + chan}"
    ref = KIT / "refs" / name
    ref.mkdir(parents=True, exist_ok=True)
    lst = run(["yt-dlp", "--no-update", "--flat-playlist", "--playlist-end", "40", "--print", "%(view_count)s|%(id)s|%(title)s", url + "/shorts"],
              capture=True).strip().splitlines()
    rows = [r.split("|", 2) for r in lst if r.count("|") >= 2]
    recent = [r[1] for r in rows[:2]]
    top = [r[1] for r in sorted(rows, key=lambda r: -int(r[0]) if r[0].isdigit() else 0)[:3]]
    ids = list(dict.fromkeys(top + recent))
    run(["yt-dlp", "--no-update", "-q", "-f", "bv*[height<=1280][ext=mp4]+ba[ext=m4a]/b[height<=1280]", "--merge-output-format", "mp4",
         "-o", str(ref / "%(id)s.%(ext)s"), *ids])
    rep = [f"# Reference: {url}\n", "Most viewed: " + ", ".join(top), "Most recent: " + ", ".join(recent), ""]
    for i in ids:
        f = ref / f"{i}.mp4"
        if not f.exists():
            continue
        meta = run(["yt-dlp", "--no-update", "--print", "%(upload_date)s|%(view_count)s|%(title)s", f"https://www.youtube.com/shorts/{i}"], capture=True).strip()
        dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture=True))
        err = subprocess.run(["ffmpeg", "-v", "info", "-i", str(f), "-vf", "select='gt(scene,0.2)',showinfo", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        cuts = [round(float(x), 1) for x in re.findall(r"pts_time:([\d.]+)", err)]
        run(["ffmpeg", "-y", "-v", "error", "-i", str(f), "-vf", "fps=1.5,scale=130:-1,tile=10x5", "-frames:v", "1", str(ref / f"sheet-{i}.jpg")])
        for k, t in enumerate([dur * .1, dur * .35, dur * .6, dur * .85]):
            run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(f), "-frames:v", "1", "-vf", "scale=540:-1", str(ref / f"frame-{i}-{k}.png")])
        col = run([sys.executable, str(KIT / "tools" / "measure_color.py"), str(f), "--t", f"{dur * .35:.2f}"], capture=True)
        rep += [f"## {i}  ({meta})", f"- duration {dur:.1f}s, {len(cuts)} cuts: {cuts}", f"- sheet: sheet-{i}.jpg, frames: frame-{i}-0..3.png",
                "- colour at 35%:\n```\n" + col.strip() + "\n```", ""]
    (ref / "REPORT.md").write_text("\n".join(rep), encoding="utf-8")
    print(ref / "REPORT.md")


if __name__ == "__main__":
    main()
