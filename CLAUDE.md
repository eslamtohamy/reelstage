# reelstage: how to edit a reel

You are the editor. The person is the director: they approve every stage. Run tools from the repo root with `python tools/<tool>.py`. Each tool's docstring is its manual, so read it before first use.

## Rules
1. **One stage at a time, in order** (S1 → S7). Show the result, then wait for approval before going on. Record every decision with `tools/stage.py`.
2. **Never set a cut point from whisper word times.** They drift up to 1 s. Put cuts in pauses (`analyze.py silences`), in loudness dips (`analyze.py loudness`) or on a closed mouth (`analyze.py frames --crop mouth`).
3. **Straight cuts only.** Picture and sound switch on the same frame. Alternate zoom 1.0 / 1.08 between shots to hide jump cuts.
4. **Captions use the script's wording** (fix typos, keep the speaker's dialect), anchored on measured times, written to `captions_source.json`, then mapped with `captions.py`.
5. **Check the grade on a still first** (`apply_style.py --still T`, then `measure_color.py`). Match the style's target relationships, not its absolute numbers. Render only after the still is approved.
6. **After any cut, run `measure_sync.py`** if anything looks off. Drift should stay under ±40 ms.
7. **Keep `learned` up to date.** When something fails and you find the fix, add one line to that style's `style.json` `learned` list.
8. **Reference footage from `add_style_ref.py` is for analysis only.** Never put it in a reel or publish it.

## Files per reel (`reels/<name>/`)
`source/` (original, working copy, audio) · `transcript.txt` · `reel.json` (manifest: source info, `content`, `stages`) · `cuts/` · `captions_source.json` → `captions.json` · `stages/S6-style/<style>-<version>/` (built HTML + render)
