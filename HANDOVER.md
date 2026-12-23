# HANDOVER — current context for the next agent

## Public release preparation — 2026-12-23 (Claude Code)
- `setup.bat` is now a complete fresh-machine install into `.venv` (packages, dashboard, YuNet and Whisper
  small models, doctor). The `.speech` worker broke when the uv cache was cleared; `engine.WORKER` prefers `.venv`.
- `Samples/`, contact sheets and breakdown sheets are private and gitignored. The API returns 404 and the UI
  hides the links when they are absent. The measured JSON profiles stay in the repository.
- README is the public landing page; the detailed manual moved to `docs/GUIDE.md`.
- Older `py -3.14` commands below also work as `.venv/Scripts/python.exe`.

## V3 milestone — 2026-12-22 (Claude Code)

**Diagnosis of the "captions-only" output:** single-project renders bypassed the director entirely (no
layouts), the default style was a non-reference preset (so `motion.cues` returned nothing), and
graphics were limited to libass text cards. There was no AI planning and no animated component engine.

**Implemented (all executed by the renderer, not just declared):**
- `providers.py` — provider gateway: Ollama (default), OpenAI, Gemini, Anthropic, OpenAI-compatible.
  Model discovery, connection test, schema-validated JSON, retry/backoff, cancellation, error
  normalisation, usage + spend-limit tracking. Keys in Windows Credential Manager (never in SQLite,
  logs or the frontend). Config in `studio-data/providers.json` (no secrets). No silent cloud fallback.
- `mograph.py` — motion graphics engine: 11 allowlisted components with strict pydantic props
  (headline, counter, terminal, agent_network, workflow, feature_list, progress, github_card,
  before_after, cta, callout). Keyframes/easing (out-back, spring, cubic), opacity/scale/position,
  staggered text, typing, drawn connectors, ambient gradient backdrop. Pillow frames → alpha qtrle
  `.mov`, cached by hash, rendered at half scale and upscaled (bounded CPU/RAM).
- `scenes.py` — Creative Director/Motion Designer: AI planner (any provider) or labelled
  deterministic planner. Shared validator clamps, de-overlaps, paces and **fact-checks** every number,
  command, repo and value against the transcript/brief; rejections are recorded with reasons.
- `engine.py` — plans scenes (step 48), applies manual `sceneEdits`, renders scenes (step 55) and
  overlays them in the video graph; drops conflicting ASS cues; logs every rendered scene
  (`renderLog`). A failed scene fails the job (no silent downgrade). Captions move to the lower third
  during dedicated scenes; SFX whoosh/pop follow scene entrances.
- `director.py` — all renders go through the director (`server.py`); a small face (<18% width) is an
  embedded webcam bubble → screen recording, not a presenter punch-in.
- `commands.py` + `/api/command` — AI command center: instruction → validated style/option/scene
  operations with preview; deterministic parser without a provider.
- `refstudio.py` + `/api/references` — Reference Studio: measured cuts (scene 0.25), shot lengths,
  EBU R128 loudness, k-means palette, motion energy; inferred pacing/accent/theme with confidence;
  breakdown sheets in `reference_analysis/v3/`. "Apply" maps facts onto the style.
- UI: new **Director** page (`aistudio.tsx`): Quick / AI Flagship / Reference modes, provider setup,
  instructions, Reference Studio, editable scene plan (jump, edit props/timing, remove, add), command
  center with preview, undo/redo, re-render.
- Options: `editMode` (default flagship), `instructions`, `provider`, `sceneEdits`. Default style is
  Studio DNA.

**Not done / limitations:** Ollama is not installed on this machine, so no real LLM plan has been
run — only the deterministic planner (labelled) and the AI path against a local mock server. No
multimodal frame review, no music library, no resizable NLE panels/drag timeline, no browser
click-through (Chrome extension not connected). Whisper still mis-hears some words ("add"→"at").

**Claude provider (2026-12-22):** `Claude` (`claude-opus-5-6`, $5 limit, 300 s timeout) is saved in `studio-data/providers.json`;
the API key must be added by the user in Director → AI providers → Edit. Anthropic calls now reserve at least 16k output tokens
(thinking counts towards it) and report refusals/truncation without retrying. Provider Edit → Save no longer returns 422.
Not yet verified against the real API. The spend counter is in memory and resets when the server restarts.

**Exact next steps**
1. With user approval install Ollama + a small model (e.g. a 3–4B instruct model, ~2–3 GB) and run
   `realtest.py` with `provider` set; compare AI vs deterministic plans.
2. Multimodal post-render review (sample frames → vision model) feeding bounded `sceneEdits`.
3. Peak RAM of the final encode is ~1.5 GB with 5 alpha overlays — pre-composite scenes if needed.
4. Resizable panels and drag-to-retime on the timeline (currently numeric edits in Director page).

**Verify:** `py -3.14 -m unittest discover -p "test_*.py"` (27 tests) · `npm run build && npm test` ·
`py -3.14 realtest.py Mole v3_final v3` then read `demo/realtest/v3_final/sheet.jpg`.


_Last updated: 2026-12-22 (Claude Code session taking over from Codex)._

## State in one paragraph
Codex built a working local studio (FastAPI + SQLite queue + React dashboard + FFmpeg + Faster-Whisper)
with multi-clip planning, DNA presets and QA, but tested it only on synthetic clips. On real footage
the Codex pipeline (a) failed the final render on FFmpeg 9.1, (b) translated Hinglish into English,
(c) letterboxed screen recordings and misclassified presenters (no face detector). This session fixed
those and added reference-style composition and graphics. The real-footage end-to-end render now
succeeds: `demo/realtest/v2_AgentsRoom/final_video.mp4`.

## Changes made this session (see IMPLEMENTATION_STATUS.md for full list)
- engine.py: real FFmpeg error lines in exceptions; `-reinit_filter 0` on assembled input; audio
  mastered in a separate pass (`mix.wav`) then muxed; true-peak enforcement (≤ −1.5 dBTP); hyphen
  token rejoin; procedural SFX mix; vision cache key `vision3`.
- analyze.py: YuNet face detection (2 scales), skin-centroid fallback, screen activity box,
  `hinglish` Whisper mode (Roman prompt, no-repeat n-gram, loop pruning), `batch` mode (one model load).
- director.py: batch speech before analysis, face-based classification, layout rotation, `variant`.
- composition.py: new portrait compositor (main / circle / lower circle / stack / screen layouts,
  activity-zoomed screen windows, push-in, ringed popping facecam, slide-in panels).
- layers.py (new), sfx.py (new), motion.py (chapters, hook, CTA lockup, stat cards, SFX cues),
  captions.py (heavier stroke, no watermark for DNA styles), timeline.py (`hinglish` default language,
  `roman` default script, `autoSfx`, `chapters`, heavy fonts), intelligence.py (Hinglish romanizer).
- server.py: `STUDIO_KEEP_FAILED` debug switch.
- Test harness: realtest_inputs.py, realtest.py. Docs: AGENTS.md, CLAUDE.md, this file, ARCHITECTURE.md, TEST_REPORT.md.

## Done since the first checkpoint
- Regression suite green (15/15), test_sequence assertion widened to "cues or chapter pills".
- Mole and StartNowHQ rendered and inspected (`demo/realtest/v2_Mole`, `v2_StartNowHQ`).
- Dashboard exposes Hinglish/Auto SFX/Chapter pills/heavy fonts; `npm run build` + `npm test` pass.
- Live HTTP Auto Edit on the running server succeeded (job 47d88f24…, files under studio-data/).
- Hashtags/title improved. Samples hashes verified unchanged. Server stopped afterwards.

## Exact next steps
1. Test on genuine raw clips from the user (long takes, real screen recordings at 1920×1080).
2. Caption placement: avoid the face box on presenter shots (use visualAnalysis.face y/w per shot).
3. Long screen shots: split into multiple zoom windows following activity over time (per-second activity).
4. Browser click-through of the dashboard when Chrome automation is available.
5. Optional: download the small Whisper model for lower RAM/faster analysis; compare accuracy.

## Verification commands
```
py -3.14 -m unittest test_studio test_sequence test_layouts test_profiles
npm run build && npm test
py -3.14 realtest.py AgentsRoom v2_AgentsRoom   # then Read demo/realtest/v2_AgentsRoom/sheet.jpg
```

## Blockers / cautions
- No raw camera footage was supplied; realtest inputs are crops of the reference Shorts (documented).
- Whisper turbo on this CPU ≈ 45 s for 4 short clips incl. model load; Hinglish accuracy is moderate.
