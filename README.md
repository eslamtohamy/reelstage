# reelstage

**Turn raw talking-head footage into a styled vertical reel, one approved stage at a time, with Claude Code as your editor.**

reelstage is a small set of local Python tools that an AI coding agent (built and used with [Claude Code](https://claude.com/claude-code)) drives from start to finish. Every stage writes a versioned result into the reel's `reel.json`. Nothing moves to the next stage until you approve it, so you can always see what was decided, by whom, and why.

It runs on your machine: ffmpeg for cutting, grading and analysis, whisper.cpp for transcripts, and [HyperFrames](https://www.npmjs.com/package/hyperframes) to render HTML motion-graphics templates into the final MP4.

## Why it exists

AI editors guess cut points from transcript timestamps, which drift by up to a second. You get clipped words, doubled syllables, jump cuts in the middle of a breath. reelstage makes the agent work from evidence instead:

- **Cuts land in measured pauses.** `analyze.py` gives silence maps, 20 ms loudness bars and labelled frame sheets, so every cut goes on a real gap or a closed mouth.
- **Sync is measured, not assumed.** `measure_sync.py` pixel-matches every output frame to the source and cross-correlates the audio, then reports the drift in milliseconds.
- **Colour is matched by numbers.** `measure_color.py` reads face and background brightness, warmth and saturation. Styles store target *relationships* (for example "background at or below face level"), not hex values copied from someone else's lighting.
- **Subject and background are graded separately** through a local AI person matte, so a warm look doesn't turn a face orange.
- **Right-to-left text works.** Arabic captions, RTL layout and the font pitfalls are handled (see each style's `learned` notes).

## Pipeline

| Stage | Tool | What you approve |
|---|---|---|
| S1 Ingest | `ingest.py <video> <reel> --lang en` | working copy, 16 kHz audio, raw transcript |
| S2 Takes | `analyze.py <reel> silences / loudness / words / frames` | which takes to keep |
| S3 Cut | `cut.py <reel> v1 --edl '[[in,out,zoom],...]'` | the edit (frame-exact, 12 ms declick, -14 LUFS) |
| S4 Captions | `captions.py <reel>` | caption lines mapped onto the approved cut |
| S5 Graphics | fill `content` in `reel.json` | hook, beats, call to action |
| S6 Style | `apply_style.py <reel> <style> --still 4.2` then `--render` | grade check on one still, then the full render |
| S7 Deliver | `stage.py <reel> approve S6-style <version>` | the final file |

Record decisions with `stage.py <reel> approve|reject|review <stage> <version> "reason"`, and see the history with `stage.py <reel> list`.

## Styles

| Style | Look |
|---|---|
| `classic` | full frame, dark pill cards (hook, count badge, numbered points), word-by-word highlighted captions, logo end card |
| `warm-cinematic` | warm subject/background grade, stacked serif intro title, key phrases with a hand-drawn underline, subtitles on a black pill, slow push-in per shot |
| `podcast-band` | letterboxed band on black, muted cool grade, one word at a time, stacking white cards, faint wordmark |

Each style is a `style.json` (grade, measured targets, content fields used, lessons learned) plus a `template.html`. To build your own, run `add_style_ref.py <channel> <name>`. It studies the most-viewed and most-recent Shorts of a reference channel (downloaded for analysis only, never republished) and writes a report of cut rhythm, frames and colour measurements for Claude to work from.

## Setup

Requirements: Python 3.10+ with numpy, ffmpeg/ffprobe, Node 18+ (for `npx hyperframes`), [whisper.cpp](https://github.com/ggerganov/whisper.cpp) (`whisper-cli`), and optionally yt-dlp.

```bash
git clone https://github.com/<you>/reelstage && cd reelstage
pip install numpy
export HYPERFRAMES_WHISPER_PATH=/path/to/whisper-cli
python tools/setup.py          # checks tools, downloads GSAP into vendor/
```

Then fill in `brand/brand.json` (name, handle, colours, text direction, optional `logo.png`), open the folder in Claude Code and say: *"Make a reel from ~/Videos/take1.mp4 in the warm-cinematic style."* `CLAUDE.md` tells the agent how to run the stages.

## License

MIT for the code (see `LICENSE`). The fonts in `fonts/` (Amiri, Cairo, Inter) are under the SIL Open Font License 1.1, and their license texts are in that folder. GSAP is downloaded at setup under [its own license](https://gsap.com/standard-license). HyperFrames is fetched by `npx` under its own license.
