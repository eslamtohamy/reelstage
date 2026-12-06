"""Record a decision on a stage version, so every result stays traceable.

  python tools/stage.py <reel> list
  python tools/stage.py <reel> approve  <stage> <version>
  python tools/stage.py <reel> reject   <stage> <version> "<reason>"
  python tools/stage.py <reel> review   <stage> <version>          (sent to the person, waiting)
Stages: S1-ingest S2-takes S3-cut S4-captions S5-graphics S6-style S7-deliver
"""
import sys
from datetime import date

from common import load, reel_dir, save


def main():
    reel = reel_dir(sys.argv[1])
    man = load(reel)
    cmd = sys.argv[2]
    if cmd == "list":
        for s in man["stages"]:
            print(f"{s['stage']:12} {s['version']:22} {s['status']:9} {s.get('file', ''):40} {s.get('reason', s.get('note', ''))}")
        return
    st, ver = sys.argv[3], sys.argv[4]
    rows = [s for s in man["stages"] if s["stage"] == st and s["version"] == ver]
    if not rows:
        sys.exit(f"no {st} {ver}")
    s = rows[0]
    s["status"] = {"approve": "approved", "reject": "rejected", "review": "review"}[cmd]
    s["decided"] = str(date.today())
    if cmd == "reject":
        s["reason"] = sys.argv[5] if len(sys.argv) > 5 else ""
    save(reel, man)
    print(f"{st} {ver} -> {s['status']}")


if __name__ == "__main__":
    main()
