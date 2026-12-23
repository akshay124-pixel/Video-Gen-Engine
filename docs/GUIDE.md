# AI Edit Studio user guide

Installation is covered in the [README](../README.md).

Run `download-model.bat` to prefer the small CPU speech model in `models/small`. Without it the worker looks for local Faster Whisper small, turbo or medium snapshots. To skip recognition choose Off under Captions. Optional environment variables are in `.env.example`; set them in the shell that launches the studio. `STUDIO_OLLAMA_MODEL` enables keyword selection with a locally installed Ollama model.

## Editing DNA and multi-clip projects

**Quick path** — Import several clips together, select Studio DNA, AgentsRoom, Mole or StartNowHQ in Edit, click Auto Edit, compare Original and Edited, then download the MP4 or package.zip.

**Sequence** lists the clips in input order. Reorder with arrows, split at the midpoint then refine in/out points, toggle clips, adjust speed and horizontal crop center, inspect each source, save or undo. Use Add clips to append more. Use Import or drop a group for a new project. One batch can have up to 40 entries and one hour of final material. Add stills as JPEG or PNG and use WAV, FLAC, M4A or MP3 for narration.

**Roles** — The first pass examines each file separately. Auto can attach an adjacent silent landscape recording or screenshot to narration or a presenter, with filename and speech term matching as an additional signal. More than one speaking take stays in supplied order. Similar text is flagged conservatively. Main forces independent playback. Presenter enables portrait cropping and motion. Screen preserves screen content. Voice allows a demonstration to replace the background. Support deliberately uses only the visual, aligned with the closest eligible primary clip. One support per primary shot group is supported. A positive offset delays its appearance and a negative value starts later in its source. Pick Main to preserve a clip's own audio. The support ends with the primary. Use a primary role to keep longer demos in full. Support speed changes are not applied.

**Review** — Open Brief and Analyze clips before rendering to see the planned narrative, word groups and frame mappings. The timeline displays the last analyzed or rendered state. Reanalyze after structural changes. Word corrections are on the assembled clock and should be saved after changing cuts, roles or timing. Save stores the draft in SQLite. Sequence → Load timeline restores the validated version 2 recipe with existing local IDs. It does not import arbitrary filters or unknown files. Reopen older exports via Queue. Original plays one input at a time. The proxy button applies to the project primary video.

**Personal style** — DNA controls layout, camera anchor, word treatment and typography scale. Apply quick feedback, inspect differences, undo, or explicitly save a named revision. Use History to compare revisions. Blend pacing transfers cadence settings into the current preset. Preset changes stay in the project unless explicitly saved. Assets has the local measured reference sheets and can analyze additional references. Use measured pacing and color, adjust the result and save a named preset. Fresh references derive measurable signals and use default layout choices. The three provided samples also received direct visual review. Set a brand and optional outro in Edit. Flagship Quality is the highest software encoding setting.

**Reference scans** — See [analysis](../reference_analysis/REFERENCE_ANALYSIS.md) and [profile data](../reference_analysis/style_profiles.json). To regenerate exactly these three source profiles, run measure.py, reference_details.py and motion_scan.py in that order with the OpenCV interpreter and then run dna.py with Python. Keep the three original filenames and use the UI for additional references. Run with the studio stopped. These scripts write analysis outputs only. Use the app for editing without rerunning the scans.

**Package** — Every new render includes final_video.mp4, thumbnail.jpg, captions.srt, captions.ass, timeline.json, brief.json, title.txt, description.txt, hashtags.txt and quality_report.json in the job directory. A ZIP is optional. No-face thumbnails use typography on a plain background. Other thumbnails use a rendered frame. Video and quality aliases preserve older downloads.

## Single-clip controls

1. Import a video or drag it onto the dashboard. Imports are copies. Limit 4 GiB and one hour per file. For incompatible browser codecs create a proxy under Projects.
2. Select a preset. Short and Reel produce 1080 × 1920, Preview gives 720 × 1280 and Landscape gives 1920 × 1080. Fit preserves screen content. Fill crops to the center. Auto uses stable face detection where supported and Fit otherwise.
3. Click Auto Edit or use Captions → Analyze before rendering to inspect source words. Click a timestamp to seek. Review amber words and names. Corrections apply to the next submission. Changing language resets pending corrections. Romanization and Devanagari conversion are approximate. Use original script for fidelity. Watch for recognition errors even on high-confidence words.
4. Assets accepts references, images, clips, music and effects. Provide license, source and specific keyword tags. Visual matching uses exact word tags. Select music and effects in Audio mix. Reference statistics report sampled luma and change counts. Adjust and save a named preset manually.
5. Compare Original and Edited and download the MP4, SRT, ASS, timeline or optional publishing ZIP. Review title, hashtags, captions, framing and all licensing credits before publishing. No automatic posting. Queue shows previous exports, errors and retry controls.

## Storage and operations

studio-data/studio.sqlite stores the queue, library and custom styles. Each media folder contains source and optional cache. Job UUID directories contain validated outputs. A .work directory is renamed on success. Shutdown requeues interrupted work. Back up the entire studio-data directory with the app stopped. History and input copies persist so monitor storage under System. There is no authentication. Keep the server on loopback, use trusted media and keep FFmpeg up to date. No telemetry is added by this application.

## Project layout and verification

- server.py handles FastAPI, SQLite, SSE and serial processing.
- analyze.py runs OpenCV, Faster Whisper CPU INT8 and Silero VAD in separate processes.
- timeline.py and intelligence.py handle styles, timing, vocabulary and optional local hook selection.
- captions.py and engine.py generate ASS/SRT, FFmpeg compositions, QA and ZIP files.
- main.tsx, components.tsx, studio.css and vite.config.mjs provide the React dashboard.
- sample.mp4 and sample.wav are synthetic English speech fixtures.

The new pipeline uses director.py for planning, composition.py for cached shot rendering, dna.py for presets, motion.py and capsules.py for animated vector graphics and text, preflight.py for raster limits and publishing.py for delivery. workspace.tsx implements the advanced panes. The app is still one service. Dependencies in requirements.txt pin direct packages. Transitive Python packages are resolved at setup. The npm graph uses package-lock.json.

Run `npm run build`, `npm test` and `python -m unittest -v test_studio test_sequence test_layouts test_profiles` in the configured environment. The integration suite requires a local model, FFmpeg and included fixtures. Run `python smoke.py` with the studio stopped to test launch and shutdown. Run python showcase.py after test_sequence to produce the three comparison variants under demo/multiclip. The Windows timing helper records child CPU and the maximum individual child working set. Test files remain isolated in demo/multiclip/test-store. The optional load_demo.py imports a synthetic example into the local studio while the server is stopped. See IMPLEMENTATION_STATUS.md for test scope and gaps.

## Licenses and distribution

The installed FFmpeg full build enables GPL and version 3 and uses libx264. FFmpeg runs as a separate executable. Review [FFmpeg licensing](https://ffmpeg.org/legal.html) before redistribution. Include applicable notices and corresponding source for distributed GPL binaries. Codec patent terms may vary. This project does not bundle an FFmpeg executable or redistribute Windows fonts.

[Faster Whisper](https://github.com/SYSTRAN/faster-whisper), [Silero VAD](https://github.com/snakers4/silero-vad), [small](https://huggingface.co/Systran/faster-whisper-small) and the tested [turbo model](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) use MIT licenses. Preserve copyright and license notices if redistributing. OpenCV 4.11 uses Apache 2.0. React, Tailwind, Vite, FastAPI and Pydantic use MIT. TypeScript uses Apache 2.0. Uvicorn uses BSD. Lucide uses ISC with additional MIT notices. Consult installed dependency LICENSE files for transitive components. The example uses synthetic FFmpeg gradients, grid, Windows-rendered type and Flite speech. User-imported media and any optional model remain subject to their own terms. Asset attribution fields do not establish usage rights.

The [OpenCV license](https://opencv.org/license/) for 4.5 and later is Apache 2.0. [Indic transliteration](https://pypi.org/project/indic-transliteration/2.3.75/) is MIT. The installed Pillow reports MIT-CMU. Pillow measures fonts for caption backgrounds. The actual FFmpeg binaries and local model are external dependencies. The original reference videos and their frame sheets are private and are not part of this repository. No music or other audio from the samples is reused. Credits in metadata supplement, and cannot replace, checking the rights for each upload.
