"""One-time setup.  python tools/setup.py

Checks the tools reelstage calls (ffmpeg, ffprobe, node/npx, yt-dlp, whisper-cli) and downloads GSAP
into vendor/ (GSAP ships under its own license, https://gsap.com/standard-license, so it is not in this repo).
"""
import os
import shutil
import urllib.request

from common import KIT

GSAP = "3.15.0"
URLS = [f"https://cdn.jsdelivr.net/npm/gsap@{GSAP}/dist/gsap.min.js",
        f"https://cdnjs.cloudflare.com/ajax/libs/gsap/{GSAP}/gsap.min.js"]


def main():
    for tool, why in [("ffmpeg", "cutting, grading, analysis"), ("ffprobe", "reading video info"),
                      ("npx", "HyperFrames render (Node 18+)"), ("yt-dlp", "optional: tools/add_style_ref.py")]:
        print(f"{'ok     ' if shutil.which(tool) else 'MISSING'} {tool:8} {why}")
    w = os.environ.get("HYPERFRAMES_WHISPER_PATH")
    print(f"{'ok     ' if w and os.path.exists(w) else 'MISSING'} whisper  set HYPERFRAMES_WHISPER_PATH to your whisper-cli (whisper.cpp)")

    dest = KIT / "vendor" / "gsap.min.js"
    if dest.exists():
        print("ok      gsap     already in vendor/")
        return
    dest.parent.mkdir(exist_ok=True)
    for url in URLS:
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"ok      gsap     {GSAP} downloaded to vendor/")
            return
        except OSError as e:
            print(f"retry   gsap     {url}: {e}")
    raise SystemExit("could not download GSAP; put gsap.min.js in vendor/ by hand")


if __name__ == "__main__":
    main()
