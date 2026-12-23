# ARCHITECTURE

## V3 creative pipeline (added 2026-12-22)
transcript + shots → `scenes.plan` (AI provider via `providers.generate`, or deterministic) →
`scenes.validate` (registry + props schema + fact trace + pacing) → `engine.apply_scene_edit` (manual /
command-center edits) → `mograph.render` (alpha .mov per scene, cached) → FFmpeg overlay in the
video graph before libass captions → `renderLog`. Reference Studio (`refstudio.py`) produces measured
facts + inferred traits that map onto the Style. Command center (`commands.py`) emits validated
operations that the UI applies to Options and re-renders.


## Runtime shape
One local process: `server.py` (FastAPI, Python 3.14) serves the built React dashboard (`dist/`), a JSON API
and an SSE job stream, and runs one serial worker thread. Heavy work runs in short-lived child processes
(FFmpeg, and `analyze.py` under the `.speech` Python 3.12 env for Whisper/OpenCV), so no model stays in memory
between jobs (8 GB target). State lives in `studio-data/studio.sqlite` (jobs, media, drafts, styles, versions);
each media item and job output is a folder under `studio-data/`. Jobs write to `<id>.work` and are renamed on
success; interrupted jobs are requeued at startup; cancel/retry are persistent.

## Auto Edit pipeline (multi-clip)
```
import (copies) ─► director.assemble
   1. batch_speech      one Whisper load for all clips → per-clip words cache (hinglish/auto/hi/en)
   2. per clip          engine.process(action=analyze): probe, vision (YuNet faces, skin fallback,
                        activity box), pauses (silencedetect), pause-trim plan
   3. classify + pair   presenter / screen / voice / still; silent screens attach to adjacent narration
   4. decide            Shot list (frame-accurate, contiguous), layout rotation, word re-timing
   5. render shots      composition.render_shot per shot → cached .mov (key = shot+style+format hash)
   6. concat            ffconcat → assembly.mov
─► engine.process(context)  (with -reinit_filter 0)
   7. plan/brief        captions groups, keywords, overlays, brief
   8. motion            cues (stat/diagram/cards on presenter-only time), chapters, hook, SFX cues
   9. captions.ass      karaoke-style active-word captions + vector graphics (libass)
  10. preflight         raster bbox check of the ASS on black at 10 Hz; auto-shrink once
  11. audio pass        voice chain (HPF, presence EQ, loudnorm) + procedural SFX → mix.wav
  12. video pass        captions burn-in + light grade → H.264, mux mix.wav → AAC
  13. QA                stream/duration/sync, black/freeze vs source, peak; loudness re-trim to target/TP
  14. deliver           metadata (title/description/hashtags), thumbnail, package.zip, quality_report
```

## Key decisions
- **Portrait layouts derived from the references** (composition.py): `main` face-centred full bleed with
  alternating 1.13× punch-in and slow push; `circle` full-width activity-zoomed screen + ringed circle cam
  top-right (AgentsRoom); `circle`+`anchor=lower` floating rounded glowing panel + lower-centre cam
  (StartNowHQ); `stack` screen top / presenter bottom + divider (Mole). Layout rotation across support shots.
- **Static layers via Pillow PNGs** (layers.py) instead of per-pixel `geq`: much cheaper on CPU.
- **Animated scale via `scale:eval=frame` + `overlay:eval=frame`** for pops and push-ins (sub-pixel, smooth).
- **Screen zoom window** from an activity map (frame-difference accumulation) rather than OCR/saliency models.
- **Hinglish** = Whisper `language=hi` + short Roman-Hinglish initial prompt + no-repeat n-gram + loop pruning;
  Devanagari leaks are romanized with a casual Hinglish romanizer (intelligence.py) and loanword table.
- **Procedural SFX** (sfx.py) synthesized by FFmpeg: zero licensing risk, deterministic, tiny.
- **Separate audio and video passes** to avoid FFmpeg 9.1 timestamp issues and reduce peak memory.
- Graphics are ASS vector drawings rendered by libass in the same burn-in pass (no browser renderer).
- Optional Ollama only picks among existing tokens (intelligence.choose); nothing generated is trusted blindly.

## Data contracts
`timeline.Options` (strict pydantic) is the saved recipe; `director.Sequence/Shot` is the validated
frame-accurate edit; `timeline.json` in each job is the full derived plan (tracks, words, captions, graphics,
chapters, hook, sfxCues, brief, sequence, mediaAnalysis, decisions).
