# AI Edit Studio

A local AI video editor for YouTube Shorts and Reels. Drop in raw clips and get a finished vertical video with animated captions, layouts, motion graphics, sound effects, a thumbnail, a title and hashtags.

Everything runs on your own Windows PC. No account, subscription or paid API is needed.

## What it does

- **Multi-clip auto edit**: analyzes speech, faces and screen activity, then trims, pairs and assembles your clips.
- **Hinglish captions**: animated, word-by-word captions in Roman script. English and Hindi also work.
- **Editing styles**: Studio DNA, AgentsRoom, Mole and StartNowHQ presets, plus your own saved styles.
- **Motion graphics**: headlines, counters, terminals, workflows, before/after cards and call-to-action scenes.
- **Audio**: automatic sound effects and loudness mastering.
- **Ready to post**: MP4, thumbnail, SRT/ASS captions, title, description, hashtags and a quality report.
- **Optional AI planning**: connect Ollama, Claude, OpenAI or Gemini in the Director page. It works without them too.

## Requirements

Windows 10 or 11, 8 GB RAM and about 3 GB of free disk space. A GPU is optional.

Install these once from PowerShell, then **open a new terminal**:

```powershell
winget install Git.Git
winget install Python.Python.3.12
winget install OpenJS.NodeJS.LTS
winget install Gyan.FFmpeg
```

## Setup

```powershell
git clone <REPOSITORY-URL> ai-edit-studio
cd ai-edit-studio
.\setup.bat
.\start.bat
```

`setup.bat` creates a Python environment, builds the dashboard, downloads the speech and face models (about 480 MB) and checks that everything works. The first run needs internet. Running it again is safe, and you should do so after every `git pull`.

`start.bat` opens http://127.0.0.1:8765 in your browser. Keep its terminal open. To stop, press Ctrl+C or run `.\stop.bat` from another terminal.

## Make your first Short

1. Import one or more clips.
2. Pick a style in **Edit**.
3. Click **Auto Edit** and wait for the render.
4. Compare Original and Edited, fix any caption mistakes, then download the MP4 or `package.zip`.

The [user guide](docs/GUIDE.md) covers every control.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `FFmpeg`, `Node.js` or `Python` is missing | Install it with the command shown, open a **new** terminal and run `setup.bat` again |
| Something fails after setup | Run `.\doctor.bat` to see which part is broken |
| Speech or face model is missing | Run `.\download-model.bat` |
| The page does not open | Check that `start.bat` is still running and that port 8765 is free |
| Rendering is slow or RAM is low | Choose the Preview format and close other apps |
| Captions have wrong words | Correct them under **Captions**, then render again. Hinglish recognition is not perfect |

## Privacy

Your videos and projects stay in `studio-data/` on your PC, and the server only listens on your own machine. If you connect a cloud AI provider, the transcript and your instructions are sent to it. API keys are stored in Windows Credential Manager, not in the project folder.

## Development

Run these after setup:

```powershell
npm run build
npm test
.venv\Scripts\python.exe -m unittest discover -p "test_*.py"
```

The full Python suite renders real video and takes several minutes. `realtest.py` needs the original reference videos in `Samples/`, which are private and not included.

See [ARCHITECTURE.md](ARCHITECTURE.md) for how it works, [AGENTS.md](AGENTS.md) for the code map and [TEST_REPORT.md](TEST_REPORT.md) for test results.

## Third-party licenses

FFmpeg, the speech model and the face model are installed separately and keep their own licenses. Details are in the [guide](docs/GUIDE.md#licenses-and-distribution).
