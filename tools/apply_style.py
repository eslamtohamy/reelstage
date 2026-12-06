"""S6 Style.  python tools/apply_style.py <reel> <style> [--version v1] [--still T] [--render]

Takes the APPROVED cut (S3) + captions.json (S4) + reel.json content (S5) + brand.json, and builds
reels/<reel>/stages/S6-style/<style>-<version>/ from styles/<style>/template.html.

  --still T   grade ONE frame at T seconds -> still-T.png. Check the grade (and tools/measure_color.py) before rendering.
  --render    hyperframes check + render; logs stage S6-style as "review".

Grades (styles/<style>/style.json "grade.mode"):
  none     cut used as-is
  whole    one filter chain on the whole frame (only when the footage already resembles the reference's lighting)
  subject  person and background graded separately through a person matte (made once per cut, local AI, ~5 min / 20 s on CPU)
"""
import argparse
import json
import shutil
from datetime import date

from common import HF, KIT, brand, load, log_stage, reel_dir, run, save, stage


def matte(reel, cut):
    m = reel / "matte" / f"{cut['version']}-mask.mp4"
    if m.exists():
        return m
    m.parent.mkdir(exist_ok=True)
    mov = reel / "matte" / f"{cut['version']}-subject.mov"
    run(f'npx -y {HF} remove-background "{reel / cut["file"]}" -o "{mov}" --device cpu', cwd=reel)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(mov), "-vf", "alphaextract,format=gray", "-c:v", "libx264", "-crf", "12",
         "-pix_fmt", "yuv420p", "-r", str(cut["fps"]), str(m)])
    mov.unlink()
    return m


def graph(g, crop):
    tail = f",crop={crop[0]}:{crop[1]}:{crop[2]}:{crop[3]}" if crop else ""
    if g["mode"] == "none":
        return f"[0:v]null{tail},format=yuv420p[v]"
    if g["mode"] == "whole":
        return f"[0:v]{g['finish']}{tail},format=yuv420p[v]"
    m = "erosion," * g.get("erode", 0) + "dilation," * g.get("dilate", 0) + (f"gblur=sigma={g['feather']}," if g.get("feather") else "")
    return (f"[0:v]format=gbrp,split=2[s0][b0];[s0]{g['subject']},format=gbrp[s];[b0]{g['background']},format=gbrp[b];"
            f"[1:v]format=gray,{m}format=gbrp[m];[b][s][m]maskedmerge,{g['finish']}{tail},format=yuv420p[v]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("reel")
    ap.add_argument("style")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--still")
    ap.add_argument("--render", action="store_true")
    a = ap.parse_args()

    reel = reel_dir(a.reel)
    sdir = KIT / "styles" / a.style
    style = json.loads((sdir / "style.json").read_text(encoding="utf-8"))
    man = load(reel)
    b = brand(man)
    cut = stage(man, "S3-cut")
    caps = json.loads((reel / "captions.json").read_text(encoding="utf-8"))
    if caps["cut_version"] != cut["version"]:
        raise SystemExit(f"captions.json is for cut {caps['cut_version']}, approved cut is {cut['version']}: run tools/captions.py")
    out = reel / "stages" / "S6-style" / f"{a.style}-{a.version}"
    (out / "assets").mkdir(parents=True, exist_ok=True)

    g = style["grade"]
    fg = graph(g, style.get("frame", {}).get("crop"))
    srcs = [reel / cut["file"]] + ([matte(reel, cut)] if g["mode"] == "subject" else [])

    if a.still:
        png = out / f"still-{a.still}.png"
        ins = sum((["-ss", a.still, "-i", str(s)] for s in srcs), [])
        run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", fg, "-map", "[v]", "-frames:v", "1", str(png)])
        print(png)
        return

    ins = sum((["-i", str(s)] for s in srcs), [])
    run(["ffmpeg", "-y", "-v", "error", "-threads", "2", *ins, "-filter_complex", fg, "-map", "[v]", "-map", "0:a", "-c:v", "libx264",
         "-crf", "17", "-preset", "medium", "-r", str(cut["fps"]), "-c:a", "copy", "-movflags", "+faststart", str(out / "assets" / "reel.mp4")])
    mid = f"{cut['duration'] * 0.4:.2f}"
    run(["ffmpeg", "-y", "-v", "error", "-ss", mid, "-i", str(out / "assets/reel.mp4"), "-frames:v", "1", "-q:v", "3", str(out / "assets/still.jpg")])
    run(["ffmpeg", "-y", "-v", "error", "-ss", mid, "-i", str(out / "assets/reel.mp4"), "-frames:v", "1",
         "-vf", "boxblur=18:2,eq=brightness=-0.12", "-q:v", "3", str(out / "assets/still-blur.jpg")])
    for d in ("fonts", "vendor"):
        shutil.copytree(KIT / d, out / "assets" / d, dirs_exist_ok=True)
    (out / "assets" / "brand").mkdir(exist_ok=True)
    logo = KIT / "brand" / b.get("logo", "")
    has_logo = logo.is_file()
    if has_logo:
        shutil.copy2(logo, out / "assets" / "brand" / "logo.png")

    content = man["content"]
    content.setdefault("cta", {}).setdefault("handle", b.get("handle", ""))
    lines = caps["lines"]
    data = {"vend": cut["duration"], "endDur": style.get("end_card_seconds", 2.5), "shots": cut["shot_starts"],
            "lines": [[[w["text"], w["start"]] for w in ln["words"]] for ln in lines], "content": content,
            "at": {k: lines[v]["words"][0]["start"] for k, v in content.get("anchors", {}).items()},
            "brand": {"name": b.get("name", ""), "wordmark": b.get("wordmark", []), "colors": b.get("colors", {}), "hasLogo": has_logo},
            "dir": b.get("direction", "rtl")}
    html = (sdir / "template.html").read_text(encoding="utf-8")
    html = (html.replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace("__TOTAL__", f"{data['vend'] + data['endDur']:.3f}")
                .replace("__VEND__", f"{data['vend']:.3f}").replace("__ENDDUR__", f"{data['endDur']:.3f}"))
    (out / "index.html").write_text(html, encoding="utf-8")
    print(f"built {out}")

    entry = {"stage": "S6-style", "version": f"{a.style}-{a.version}", "style": a.style, "status": "built", "from_cut": cut["version"],
             "dir": str(out.relative_to(reel)).replace("\\", "/"), "date": str(date.today())}
    if a.render:
        run(f"npx -y {HF} check", cwd=out)
        mp4 = out / f"{man['reel']} - S6 {style['name']} {a.version}.mp4"
        run(f'npx -y {HF} render --workers 2 --quality high --fps {cut["fps"]} --output "{mp4}"', cwd=out)
        entry.update(status="review", file=str(mp4.relative_to(reel)).replace("\\", "/"))
        print(mp4)
    log_stage(man, entry)
    save(reel, man)


if __name__ == "__main__":
    main()
