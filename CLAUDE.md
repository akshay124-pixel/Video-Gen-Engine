# CLAUDE.md

Follow [AGENTS.md](AGENTS.md) — it holds the shared product goals, hard constraints, environment and
code map. Start every session by reading [HANDOVER.md](HANDOVER.md) and
[IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

Claude-specific notes:
- Use `.venv/Scripts/python.exe` (created by `setup.bat`) for the server, tests and analysis worker.
- In Git Bash, set `PYTHONIOENCODING=utf-8` when printing Hinglish/Devanagari from Python.
- Visual verification: render with `.venv/Scripts/python.exe realtest.py <Profile> <label>` and Read the generated
  `demo/realtest/<label>/sheet.jpg`; extract full-size frames with ffmpeg for detail checks.
- Set `STUDIO_KEEP_FAILED=1` to keep a failed job's work folder (`studio-data/<job>.failed`) for debugging.
- Keep HANDOVER.md current before context or usage limits are reached.
