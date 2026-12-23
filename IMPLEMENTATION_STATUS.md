# AI Edit Studio — implementation status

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


_Updated 2026-12-22 by Claude Code (took over from Codex). Evidence: TEST_REPORT.md._

## Completed and verified on real footage
- Multi-clip Auto Edit end to end (import → analysis → plan → shot render → captions/graphics → audio → QA → package), via TestClient and via the live HTTP server.
- Fixed: final render failure on FFmpeg 9.1 (filter reinit + audio DTS) — separate audio pass, `-reinit_filter 0`.
- Fixed: hidden FFmpeg errors (now real error lines are reported).
- Hinglish captions in Roman script (`hinglish` language mode, now the default) with loop pruning and hyphen rejoin; Devanagari→Hinglish romanizer.
- Batch transcription: one Whisper load per job (117 s → 45 s cold on the test set).
- YuNet face detection (MIT model in models/), skin fallback; presenter classification from faces.
- Screen activity box → zoom window; reference layouts: AgentsRoom circle, StartNowHQ lower circle + glowing rounded panel, Mole split; layout rotation; face-centred presenter crops with alternating punch-in and push.
- Motion graphics: numbered chapter pills, uppercase hook title with accent rule, SUBSCRIBE + brand CTA lockup, stat cards for spoken numbers, existing diagram/cards/terminal cues (presenter-only moments).
- Heavier caption typography (Arial Black, thick stroke) per DNA marker (ink / block / violet).
- Procedural SFX (whoosh/pop/hit) auto-placed; true peak enforced ≤ −1.5 dBTP; loudness −14.6 LUFS on tests.
- Metadata: hook-based title, deduplicated hashtags with Hinglish filler filtering.
- Dashboard exposes Hinglish, Auto SFX, Chapter pills, new fonts; build + component tests pass.
- Cross-agent docs: AGENTS.md, CLAUDE.md, HANDOVER.md, ARCHITECTURE.md, TEST_REPORT.md.

## Partially implemented
- Reference matching is qualitative (layout, type, colour, motion vocabulary). Pacing comparison on the 10 s test is not meaningful; no similarity score is claimed.
- Hinglish recognition accuracy is moderate (turbo on CPU); manual caption review remains necessary.
- Caption placement does not yet avoid the face on presenter shots whose framing leaves no headroom.
- Screen zoom is one window per shot (slow push); no multi-region zoom path within a long screen shot, no cursor tracking.
- Diagram/stat cues need recognizable terms/numbers in speech; no LLM-written graphics without Ollama.

## Pending / unverified
- Browser click-through of the dashboard (Chrome automation unavailable this session); mobile layout.
- Real raw camera footage (only reference-derived clips tested), long recordings (> 1 min), 4K, GPU/NVENC, Ollama.
- Clean-machine setup (download path), full transitive Python lock.
- Music bed auto-selection (only user-supplied licensed music is mixed).

---

## Codex record (before this session; preserved for history)

# AI Edit Studio • reference-driven release candidate

## Latest verification on this Windows laptop

All three source hashes matched again after the renders. Measurements, visual observations, frame sheets, flow and candidate boundaries are in reference_analysis. The existing React, FastAPI, SQLite and FFmpeg architecture was extended. Single-file requests still work. New batch imports save an ordered recipe, analyze each source independently and render cached shots before a unified caption and audio pass. No model training or external API is required.

Completed workflows include project drafts, clip ordering, trim/split/disable/speed controls, automatic and explicit visual pairing, conditional facecam layouts, screen fit, vector animation, technical captions, local sound assets, profile revision history, report previews, ZIPs, persistent cancellation and retry. Default behavior preserves ambiguous speech. The four DNA presets and six earlier presets coexist.

- The combined Python run passed 12 tests in 164.281 seconds. Three additional tests passed for reference analysis and reanalysis, version history and invalid draft handling. Three media and layout tests passed again after the geometry and composition changes. Nine React component assertions passed. TypeScript and Vite production builds passed. TestClient emitted an httpx deprecation warning.
- Windows setup on the prepared installation, doctor, start, loopback HTTP and stop passed. The upgraded service is running on 127.0.0.1 port 8765. Its seeded three-clip render completed, with HTTP 200 for HTML, JS, CSS and draft, and 206 for an MP4 range request. Each of the three showcase ZIPs passed integrity verification after the metadata fix.
- Synthetic presenter A, silent demo and closing B used generated gradients, text and Flite speech. A and B test framing and masks, not human face recognition. The first synthetic spoken line needed a manual correction from “I -Agent” to “AI agent”. Saved demo settings use corrected words. No original camera recordings were available.
- The StartNowHQ render has 227 frames at 30 fps, 1080 × 1920 H.264/AAC, 22 caption words and matching 7.566667 s streams. The 1.60 s pause trim preserved both speech sections. The loudness correction reduced −12.32 to −14.00 LUFS with −3.85 dBTP. The raster check found 76 samples. No black or frozen intervals were detected. Initial inspection caught a CTA conflict, a mask flash at a trim and a Mole list covering screen content. Regenerated frame sheets show the fixes.
- See demo/multiclip/{StartNowHQ,Mole,AgentsRoom}/final_video.mp4 and package.zip. Mole and AgentsRoom are 720 × 1280 previews. Each folder includes its timing and review reports. Comparison frames are in demo/multiclip/comparison.jpg. The observed synthetic mean interval was 3.78 s versus 3.55, 4.10 and 2.61 s in AgentsRoom, Mole and StartNowHQ. This short synthetic test has lower motion and less visual detail than the references.
- Hardware reported 7.8 GiB RAM, 16 logical CPUs and Intel UHD Graphics. NVENC was unavailable. One cold turbo inference failed to allocate memory under pressure. A sequential retry succeeded. The worker now retries once on memory errors. The largest observed speech process peaked near 1.83 GiB. No claim about total memory or sustained throughput. Use the small model for tighter memory budgets.
- Final warm runs reused speech and shot caches. For StartNowHQ the elapsed time was 10.23 s with 12.41 child CPU seconds and 261.6 MiB peak single child. Mole used 8.71 s, 7.92 CPU seconds, 193.1 MiB. AgentsRoom used 10.88 s, 8.72 CPU seconds, 191.5 MiB. Initial materialization and inference take longer.
- Approximate measured dependency footprints in decimal MB are 1,622 for the cached turbo snapshot, 231 each for FFmpeg and FFprobe, 141 for node_modules, 0.27 for dist and 4.6 for the local speech environment. Shared package paths referenced by that environment contain about 546 MB including multiple package versions. These numbers exclude the operating system and Python runtimes. Setup uses existing binaries and packages where possible.

## Outstanding scope and risks

- Production certification is pending. Browser automation previously timed out. Static serving and component rendering do not prove every interaction or mobile layout. A clean download-based install, GPU path, optional Ollama, prolonged 4K work, real Hinglish and real faces are unverified. Registry access was restricted. The prepared worker depends on local uv cache paths. Python direct dependencies are pinned, not a full transitive lock.
- OpenCV 5 here lacks the Haar classifier. Scene type uses orientation, local edge and skin-color signals, with manual overrides. No reliable identity tracking, OCR-based UI saliency or automatic per-region zoom. Full visual fit prioritizes source readability.
- The planner is deterministic and heuristic. It flags repeated speech, pairs silent supporting visuals by role, adjacency and lexical cues and preserves uncertain order. It does not reason about every application state, select a best take semantically or transcribe unseen action. Explicit Support mutes that clip. One support per primary, with offsets, is not a full J/L cut editor. Structural edits require fresh analysis and caption review.
- The timeline is a versioned validated recipe plus derived tracks. It is not an arbitrary keyframe editor. Motion includes word plates, animated diagram nodes, connectors, typed technical terms, pre-timed feature cards, arrow badges, cue lines, progress and CTA accents. No general chart generator, arbitrary custom typeface import, browser compositions, or complete transition catalog. Silence joins use fades and short blends. Split and masked layouts are driven by profile and clip overrides.
- Caption transliteration, confidence and language mixing are approximations. Safe-zone checks sample the raster and use placement policies. They cannot rule out brief overlaps, bad recognition, unreadable source code, lip-sync problems or poor taste. Automatic corrections are bounded to specific faults such as detected loudness and text bounds. No extracted soundtrack, generated factual claims or publication.
- Local single-user tool. Existing projects and original media remain intact. Cached intermediates persist for reuse. There is no automatic storage eviction. See README for operation and licensing.

---

## Earlier single-clip verification record



## Delivered
At initial implementation the workspace was empty. Built six original style presets, local import, persistent serial jobs, cached CPU recognition, conservative pause edits, technical captions and correction workflow, reference sampling, licensed asset metadata, audio mix, FFmpeg exports and local publishing packages. React uses component state. The single FastAPI process launches disposable analysis and encoding workers. No paid service is required.

## Evidence
- Windows setup.bat on prepared dependencies, doctor.bat and live start.bat/stop.bat smoke test passed. HTTP 200 on dashboard and 206 on sample video range request.
- TypeScript and Vite production build passed. Five React server-render assertions passed. The nine Python tests passed in 36.2 seconds before the final audio-duration adjustment. They cover invalid inputs, timeline checks, conversion, cancellation, recovery and retry, real CPU transcription, corrected API render, proxy, music, image overlay, sound effect and landscape export.
- Test speech produced 14 words. The phrase AI agent was misrecognized and manually corrected using the known fixture script. No user-supplied footage was available.
- Final master in demo/master passed standalone render QA after audio trimming. Source 6.44 s. Output 1080 × 1920 at 30 fps, audio and video 4.833333 s each, peak −4.1 dB, no detected black or freeze events. Earlier live API export had an audio tail of 72 ms. Four sampled frames of that export were inspected.
- Hardware reported 16 logical processors, 7.8 GiB RAM, Intel UHD Graphics, no available NVIDIA encoder. A Python worker observed during testing peaked near 1.83 GiB working set. This is not total system or pipeline memory.

## Remaining verification and limitations
- Browser automation timed out. End-to-end API and component checks do not establish complete click-through or mobile usability. Fresh network setup, standalone pinned dependency set, actual GPU encoding, Ollama, long recordings and Hindi/Hinglish accuracy remain unverified.
- The available OpenCV 5 build lacks CascadeClassifier. Auto uses Fit here. OpenCV 4.11 is pinned for fresh setups. Face detection uses a static stable center where available. Screen, topic, hook and repetition analysis use heuristics. No semantic scene tracking or automatic sentence deletion.
- Script conversion uses dictionary rules and optional transliteration. Devanagari conversion is limited. Review captions manually. No automatic external stock fetching. Motion accents and B-roll are deliberately restrained.
- QA checks stream durations and starts, decode, sample peaks, safe placement rules and event counts against source when flagged. It cannot guarantee lip sync, glyph bounds, perceptual quality or detect every artifact. QA failures are surfaced for retry.
- Local single-user release candidate. Production certification and full acceptance testing remain pending.
