"""Shared helpers for reelstage. Everything is local: KIT = this folder's parent, reels live in KIT/reels/<name>/."""
import json
import os
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
REELS = KIT / "reels"
HF = "hyperframes@0.8.162"  # pinned so renders stay reproducible
ENV = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1"}


def run(cmd, cwd=None, capture=False):
    """Run a command (list or string). Raises on failure."""
    r = subprocess.run(cmd, cwd=cwd, env=ENV, shell=isinstance(cmd, str), check=True,
                       capture_output=capture, text=capture, encoding="utf-8" if capture else None)
    return r.stdout if capture else None


def reel_dir(name_or_path):
    p = Path(name_or_path)
    return p if p.is_dir() and (p / "reel.json").exists() else REELS / name_or_path


def load(reel):
    return json.loads((reel / "reel.json").read_text(encoding="utf-8"))


def save(reel, man):
    (reel / "reel.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")


def brand(man):
    """Kit brand.json, overridden field by field by the reel's own "brand" block."""
    b = json.loads((KIT / "brand" / "brand.json").read_text(encoding="utf-8"))
    for k, v in man.get("brand", {}).items():
        b[k] = {**b.get(k, {}), **v} if isinstance(v, dict) else v
    return b


def stage(man, name, status="approved"):
    rows = [s for s in man["stages"] if s["stage"] == name and (status is None or s["status"] == status)]
    if not rows:
        sys.exit(f"no {'approved ' if status == 'approved' else ''}{name} stage in reel.json")
    return rows[-1]


def log_stage(man, entry):
    """Add or replace a stage entry (same stage + version)."""
    man["stages"] = [s for s in man["stages"] if not (s["stage"] == entry["stage"] and s["version"] == entry["version"])] + [entry]


def whisper_cli():
    p = os.environ.get("HYPERFRAMES_WHISPER_PATH")
    if p and Path(p).exists():
        return p
    sys.exit("whisper-cli not found: run the setup script (sets HYPERFRAMES_WHISPER_PATH)")


def whisper_model(size="small"):
    for d in [Path.home() / ".cache" / "hyperframes" / "whisper" / "models", KIT / "models"]:
        m = d / f"ggml-{size}.bin"
        if m.exists():
            return m
    d = KIT / "models"
    d.mkdir(exist_ok=True)
    m = d / f"ggml-{size}.bin"
    print(f"downloading whisper model {size} (once)...")
    run(["curl", "-sSL", "-o", str(m), f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-{size}.bin"])
    return m


def probe(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height,r_frame_rate,color_transfer:stream_side_data=rotation:format=duration",
               "-of", "json", str(path)], capture=True)
    j = json.loads(out)
    s = j["streams"][0]
    num, den = map(int, s["r_frame_rate"].split("/"))
    rot = 0
    for sd in s.get("side_data_list", []):
        rot = int(sd.get("rotation", 0))
    w, h = s["width"], s["height"]
    if abs(rot) == 90:
        w, h = h, w
    return {"width": w, "height": h, "fps": round(num / den, 3), "rotation": rot,
            "hdr": s.get("color_transfer") in ("smpte2084", "arib-std-b67"), "duration": float(j["format"]["duration"])}
