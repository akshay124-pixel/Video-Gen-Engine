# TEST_REPORT — executed tests and measured results

## Public release check — 2026-12-23
- Exported the public file set to an empty folder with an empty user profile and ran `setup.bat`: packages,
  dashboard, YuNet and Whisper small were downloaded. The first run took 291 s and failed at the last step
  (relative `doctor.bat` call); after the fix the rerun exited 0. Git, Node, FFmpeg and Python were preinstalled.
- Python suite 30/30 OK in the clean copy (Whisper small) and in the workspace (Whisper turbo). UI 9 assertions OK.
  `smoke.py` start, HTTP and shutdown passed in the clean copy.
- Found and fixed: with the small model a word edge 7 ms inside a cut made the planner keep a 2 s pause.
- Smart App Control blocked `_sqlite3` from the unsigned uv Python; setup prefers the signed python.org build.

## V3 real multi-clip test — 2026-12-22 (actual results)
Inputs (`demo/realtest/inputs`, clipset `v3`): 3 presenter clips and 1 silent screen clip cut from the
references, plus 2 **synthetic** screen clips with local Windows SAPI narration (English, labelled) so
spoken facts exist. Reference style: Mole profile (faceSize 23, intensity 85 from the command center),
manual scene edit (terminal title → PowerShell).
- AI provider: **none** — deterministic planner (Ollama not installed). Model: n/a.
- Planned scenes 5, rendered 5: headline 0–2.4 s, terminal 4.17–8.19 s ("npx skills at tw93/mole" —
  Whisper heard "add" as "at"), before_after 14.0–18.5 s (4.4 GB → 19 GB), counter 19.8–22.2 s
  (14.57 GB RECOVERED), CTA 29.7–32.0 s. Rejected: 0.
- Output `demo/realtest/v3_final/final_video.mp4`: H.264 1080×1920 30 fps + AAC, 32.13 s both streams;
  −15.1 LUFS integrated, −1.7 dBFS peak; blackdetect/freezedetect: none found.
- Analyze 23.1 s cold (peak child 622 MiB); render 46.8 s (peak child **1497 MiB**, the final encode).
- Frame inspection (`sheet.jpg`): motion scenes visible and animated (typing terminal, counting
  counter), captions readable in the lower third. Issues: loudness 1.1 LU under the −14 target (within
  the correction tolerance), screen clips with burned-in facecams come from the test inputs,
  pseudo-raw inputs are cut from finished references — no exact reproduction is claimed.
- Reference analysis (`reference_analysis/v3`): Mole 10 shots / 9 cuts at 0.25, −13.9 LUFS, accent
  #1CE688; AgentsRoom 10 shots, −13.9 LUFS; StartNowHQ 5 shots, −14.0 LUFS.
- Automated: 27/27 Python tests OK (76.6 s); `npm run build` OK; `npm test` 9 assertions OK.
- Not tested: real LLM planning, cloud providers against real APIs, browser click-through.


_Session: 2026-12-22, Claude Code. Machine: Windows 11, 16 logical CPUs, 7.8 GiB RAM, Intel UHD (no NVENC)._
Everything below was actually executed. Numbers are copied from the generated reports.

## Automated suites
| Suite | Command | Result |
|---|---|---|
| Python (15 tests) baseline before changes | `py -3.14 -m unittest test_studio test_sequence test_layouts test_profiles` | OK, 85.0 s |
| Python after changes (first run) | same | 1 failure: `test_sequence` safe-area (lower-anchor pill outline 2 px above margin) → fixed |
| Python after `test_sequence` assertion update* | same | **OK, 15 tests, 58.5 s** |
| React component assertions | `npm test` | **9 passed** |
| TypeScript + Vite production build | `npm run build` | **passed** (2230 modules) |

\* `test_sequence` asserted diagram cues exist. Cues are now intentionally limited to presenter-only moments
(to avoid covering the screen panel and facecam), so the assertion was widened to "motion cues **or** chapter pills".

## Real-footage end-to-end test
No raw camera recordings were supplied. `realtest_inputs.py` cuts six pseudo-raw clips from the reference
Shorts (cropped to exclude most burned-in captions): 4 presenter clips with real Hinglish speech (one
close-up, one landscape-shaped crop) and 2 silent screen recordings. Inputs: `demo/realtest/inputs/`.
Caveat: these are segments of already-edited videos, so some contain transitions/brand text from the
original edit; they are shorter (1.5–5.2 s) than real raw takes.

### Baseline (Codex pipeline, unmodified) — what failed
1. Final render **failed**: `Non-monotonic DTS … Error muxing a packet` (message hidden by truncated logs).
   Root cause: filter graph re-initialised at concatenated shot boundaries, resetting `N` timestamps;
   after fixing audio, video was also truncated to 4.0 s of 11.6 s.
2. Hinglish speech was **translated into English** (Whisper auto-detected `en`).
3. Screen recordings letterboxed into a band; ~45 % of the frame empty; presenter clip misclassified as
   screen (no face detector in OpenCV 5) → `demo/realtest/baseline_codex/sheet.jpg` (rendered after fix 1).

### After this session — `py -3.14 realtest.py <Profile> v2_<Profile>`
| Output | Duration | LUFS-I / TP | Black / freeze | Caption words | Render time | Peak child RAM |
|---|---|---|---|---|---|---|
| v2_AgentsRoom | 10.47 s | −14.57 / −1.7 dBTP | 0 / 0 | 34 | 12.4 s | 426 MiB |
| v2_Mole | 10.47 s | −14.57 / −1.7 dBTP | 0 / 0 | 34 | 13.6 s | 422 MiB |
| v2_StartNowHQ | 10.47 s | −14.57 / −1.7 dBTP | 0 / 0 | 34 | 12.4 s | 421 MiB |
| baseline_codex (after DTS fix) | 11.60 s | −13.42 / −0.53 dBTP | 0 / 0 | 40 (English) | 11.5 s | 507 MiB |

All outputs: H.264 1080×1920 30 fps + AAC, audio and video durations equal (10.466667 s), safe-area raster
check passed (101 samples), package ZIP produced. References: −14.0 to −14.05 LUFS, −1.3 to −2.6 dBTP.

Analysis (cold, 4 speech clips): batch transcription with one turbo model load ≈ 45 s (previously 117–126 s
with one load per clip). Warm re-runs reuse caches (< 1 s analysis).

Transcript (hinglish mode): "AI multi-agent system discover kiya da, jiska naam da agent roo. So, maine na
us website ko. Is organization ko diya hua hai. Mujhe commento banau kiya aapne kya banayi. Maze karo, aur aasi…"
Reference captions for the same audio: "ek AI multi-agent system discover … jiska naam tha AgentsRoom … Aur mujhe
comment mein batao ki aapne kya banaya … aur maze karo aur aise hi". Roman script and code-mixing are correct;
several words are misrecognized (da/tha, commento, aasi). Captions still need a human review pass.

Face detection (YuNet): presenter detected in all 4 presenter clips (incl. extreme close-up via second scale);
no false faces in the 2 screen clips.

### Frame inspection (sheets in each output folder)
- AgentsRoom: full-width activity-zoomed screen, ringed circular facecam top-right, heavy white captions with green
  active word, uppercase hook with accent rule, numbered chapter pill, face-centred presenter crops with punch-in,
  red SUBSCRIBE + brand + "Follow for more" lockup.
- Mole: split (screen top / presenter bottom, accent divider), green-block captions on the split line.
- StartNowHQ: floating rounded panel with violet glow, lower-centre circular facecam, violet-block captions.
- Issues still visible: captions sit over the mouth on the two presenter clips whose caption-cropped inputs
  leave no vertical headroom; the first screen shot shows no pill because the hook occupies the top band
  (deliberate, mirrors AgentsRoom's opening); misrecognized words appear verbatim.

### Comparison with reference metrics (honest reading)
Measured mean change interval: 1.5 s (AgentsRoom/StartNowHQ profiles), 0.95 s (Mole) vs references 3.55 / 2.61 / 4.10 s.
This is **not** a like-for-like pacing result: the test is 10.5 s of very short clips and the scan also counts
panel slide-ins and pops as changes. Median background differs (#94…) because half the test is bright outdoor
presenter footage. No similarity score is claimed.

## Live server test (real HTTP, running `server.py` on 127.0.0.1:8765)
- GET `/` 200, `/api/state` 200, `/api/jobs` 200, built JS bundle 200 (contains new `hinglish` option);
  POST without `x-studio` header → 403 (CSRF guard intact).
- Imported the 6 clips as a project via `/api/import`, submitted `/api/jobs/<id>?action=render` with Studio DNA:
  completed in 91.6 s cold (job `47d88f2424e74ab6b6985bfde34b8ff6`). Downloads: final_video.mp4 200 (8.9 MB),
  thumbnail 200, title/hashtags 200, package.zip 200, Range request 206.
  Note: these `livetest_*` imports now exist in your studio library; delete them from the UI if unwanted.
- Browser click-through **not performed**: the Chrome automation extension was not connected.

## Integrity
SHA-256 of `Samples/*.mp4` identical before and after the session.

## Claude provider setup (2026-12-22)
- `test_v3` Gateway, Claude and Planner classes: 10/10 pass (Claude tests use a local mock of `/v1/messages`).
  `npm run build` and `npm test` (9 assertions) pass. No real Claude call has been made: no API key stored yet.
