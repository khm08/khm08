---
name: edit-reel
description: Edit a raw talking-head clip into a finished 9:16 reel (1080x1920, 30fps, <60s) with cuts, captions, zooms, motion graphics and mastered audio. Use when Ghost says "edit raw/<file>", drops footage in raw/, or asks for a reel/short/TikTok edit from his own footage. Not for writing scripts or filming packs (that is mac-shortform-data-creator).
---

# edit-reel — the local video studio

Pipeline: ffmpeg + faster-whisper + OpenCV + Remotion (project in `motion/`,
official Remotion agent skills in `motion/.claude/skills/`). All style knobs
live in **`style.json`** (Datametrician brand: Ink background, Signal Lime
accent, Violet secondary, Space Grotesk + JetBrains Mono).

**Hard rule: never modify, move, re-encode or delete anything in `raw/`.**
Every derived file goes to `work/` (intermediates) or `out/` (finals).

## 0. Preflight (once per session)

- If `.venv/` or `motion/node_modules/` is missing, run `scripts/setup.sh`.
- The clip must be in `raw/`. If the user points elsewhere, copy it into
  `raw/` first (never move the original).

## 1. Analyse — run and read

```bash
./edit raw/<clip>.mp4        # probe -> transcribe -> reframe -> cut list, then stops
```

- Probe prints duration/resolution/fps/rotation/HDR/loudness. Flag anything
  odd (no audio, >90s source, rotation surprises) before continuing.
- Reframe reports how many frames had a detected face. If it says NO face,
  tell the user a centre crop was used and ask if that's acceptable.
- The cut list prints silences/fillers/retakes/false starts. **Show the user
  this summary and WAIT for their approval before cutting.** They may ask to
  keep a take or adjust thresholds (edit `style.json` → `cuts`, rerun
  `./edit cuts raw/<clip>.mp4`).

## 2. Retention pass — before rendering, WAIT for a choice

```bash
.venv/bin/python scripts/retention.py raw/<clip>.mp4
```

Read `work/<clip>.txt` (the transcript) and give the user, in one message:

1. **Three hook options** for the first 3 seconds (rewrite the opening in
   Ghost's voice — mistake hook / metric hook / mentor hook, per
   `mac-shortform-data-creator`). Each must be true to what the clip says.
2. **Slow sections** worth trimming (from retention.py), with timestamps.
3. **Stretches >5s without visual change** (from retention.py) and what you'd
   do (extra zoom, b-roll from assets/broll, or trim).

Wait for the user to pick a hook (or confirm defaults). Extra trims = edit
`work/<clip>.cuts.json` segments (or style thresholds) and rerun from `cuts`.

## 3. Finish

```bash
./edit resume raw/<clip>.mp4 --hook "<chosen hook>" --accent <word>
# or step by step: apply -> audio -> props -> render -> check
# music: --music assets/music/<track>.mp3 | --music none  (auto-picks first file in assets/music)
```

This cuts (8ms declick fades at joins), masters audio (denoise, compress,
-14 LUFS, music ducked under voice), builds captions/zooms/callouts, renders
`out/<clip>_final.mp4` (H.264/AAC 1080x1920 30fps) and runs `post_checks.py`.

## 4. Verify — after EVERY render

`./edit check` already ran ffprobe assertions (resolution, fps, codecs,
duration, a/v sync, loudness, black frames). On top of that:

1. **Look at the 6 extracted frames** in `work/checks/<clip>/` with the Read
   tool. Confirm: captions don't cover the face, nothing is cut off at the
   edges, text sits inside safe zones, keyword highlight is visible.
2. Tell the user exactly what was checked and the results (the check table +
   what you saw in the frames). If a caption collides with the face, lower
   `captions.centerYFrac` in style.json (or raise it if too low) and re-render
   (`./edit props ... && ./edit render ... && ./edit check ...`).

## Style changes

Everything visual is in `style.json`: colors, fonts, caption size/position/
words-per-group, zoom strength/cadence, music volume/duck depth, safe zones,
hook/lower-third/end-card text, fade durations. Edit it, then rerun from
`props` (visual-only change) or from `audio` (volume change). The Remotion
preview (`cd motion && npx remotion studio`) shows changes live.

## Troubleshooting

- Whisper model download needs huggingface.co + its CDN hosts; transcribe.py
  sets `HF_HUB_DISABLE_XET=1` already. Model cache: `.models/`.
- Leave `transcription.initialPrompt` empty — a prompt can make Whisper drop
  the opening sentence.
- `assets/music/placeholder_pad.m4a` is a generated placeholder. Remind the
  user to drop a licensed track into assets/music/ for real posts.
- Remotion Studio for manual tweaking: `cd motion && npx remotion studio`.
