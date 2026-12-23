# AGENTS.md — shared instructions for coding agents (Claude Code, Codex, others)

## Product
Local-first AI video editing studio. Multiple raw clips → analysis (speech, faces, screen activity) →
automatic clip selection/trim → narrative assembly → reference-driven layouts and motion graphics →
animated Roman-Hinglish captions → procedural SFX + loudness mastering → QA → ready-to-post MP4 +
thumbnail/title/description/hashtags. The creator's identity is defined by three reference Shorts in
`Samples/` (AgentsRoom, Mole, StartNowHQ). It must never degrade into a plain merger or subtitle tool.

## Hard constraints
- Zero mandatory paid runtime APIs. No Claude/OpenAI/Gemini calls during editing. Optional local Ollama only.
- Windows, CPU-first, target 8 GB RAM. GPU (NVENC) optional with CPU fallback. No resident model between jobs.
- `Samples/` and frames taken from it are private: gitignored, never commit or publish them.
- Never modify or delete `Samples/*` or imported originals (imports are copies under `studio-data/<id>/source`).
- Preserve `studio-data/` (SQLite queue, library, drafts) and existing working behaviour.
- No placeholder features or fake success states. Report test results honestly in TEST_REPORT.md.
- Ask the user before destructive operations, privileged installs, or anything with external side effects.

## Environment (this machine)
- Python 3.12 in `.venv` (created by `setup.bat`) runs the server, tests and Whisper/OpenCV worker.
  `.speech` is a legacy worker that depended on the uv cache; it is only used when `.venv` is absent.
- FFmpeg 9.1 full (gyan.dev) on PATH. Node 24 for the Vite/React dashboard (`npm run build`).
- Models: Whisper large-v3-turbo in `~/.cache/huggingface` (auto-discovered), YuNet face model in
  `models/face_detection_yunet_2023mar.onnx` (MIT, OpenCV zoo). `models/` and `.cache/` are gitignored.

## Code map (flat layout, terse style — keep it consistent)
- `server.py` FastAPI + SQLite + serial job worker (persistent jobs, cancel, retry, recovery).
- `director.py` multi-clip planner: batch speech, classification, pairing, `Shot`/`Sequence` model, shot cache.
- `composition.py` per-shot FFmpeg compositor (portrait reference layouts; landscape legacy path).
- `layers.py` Pillow PNG layers (background glow, circle mask/ring, rounded panel mask/frame).
- `engine.py` single-clip pipeline, final render (separate audio + video passes), QA.
- `analyze.py` worker: YuNet faces, skin fallback, screen activity box, Whisper (hinglish/batch).
- `timeline.py` Style/Options models, pause cuts, caption grouping, script conversion.
- `captions.py`, `capsules.py`, `motion.py` ASS captions, chapter pills, hook, CTA, stat/diagram cues, SFX cues.
- `sfx.py` procedural SFX (FFmpeg lavfi). `publishing.py` QA metering, package, metadata.
- `dna.py` + `reference_analysis/` measured reference profiles. `main.tsx`/`workspace.tsx`/`components.tsx` UI.
- `realtest_inputs.py` + `realtest.py` real-footage end-to-end test harness (outputs in `demo/realtest/`).

## Known FFmpeg 9.1 pitfalls (do not regress)
- Concatenated shot input must use `-reinit_filter 0`, otherwise the graph re-initialises at shot
  boundaries and `N`-based `setpts/asetpts` restart → truncated video / non-monotonic audio DTS.
- Audio is mastered to `mix.wav` in its own pass, then muxed with the encoded picture.
- `scale=...:eval=frame` + `overlay=...:eval=frame` is the supported way to animate size (pop/push-in).

## Workflow
- Read HANDOVER.md first, then IMPLEMENTATION_STATUS.md. Update both after each milestone.
- Verify with: `py -3.14 -m unittest test_studio test_sequence test_layouts test_profiles`,
  `npm run build`, `npm test`, `py -3.14 realtest.py AgentsRoom <label>` and inspect `demo/realtest/<label>/sheet.jpg`.
- Record executed tests and real numbers in TEST_REPORT.md. Never claim unverified results.

## V3 modules
providers.py (AI gateway) · mograph.py (motion components) · scenes.py (scene planner + fact check) ·
commands.py (command center) · refstudio.py (reference analysis) · aistudio.tsx (Director page) ·
test_v3.py. Never let a model emit executable code: only registry components with validated props.
