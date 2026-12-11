# Callscope

A local call-analysis app for one Windows computer. Record or import a call, stop recording, and analyze it. The interface switches between English and French. The transcript keeps the spoken language.

This is a pilot application. Use the measured checks in `docs/VALIDATION.md` to understand what has been tested. Evaluate representative real calls before commercial use.

## Start on this computer

Double-click **start.bat**, or run:

```powershell
.\start.ps1
```

Open **http://127.0.0.1:8501** in your browser. Keep the terminal open while using the app. The server listens only on this computer.

## First use

1. Open **Analyze a call**.
2. Record a short microphone test, stop, and listen. Both people should sound clear.
3. Record the conversation, or import an existing file. Long calls are best recorded with a dedicated recorder and then imported.
4. Enter a title and the call date/time. Confirm participant agreement.
5. Choose Turbo for speed or Large V3 to compare accuracy. Automatic language mode is intended for mixed audio; it still needs review.
6. Start analysis. You may browse the journal while the background job runs.
7. Listen, assign Agent/Customer roles, review the text, and save changes.
8. Export a transcript, CSV, full JSON, or printable HTML report. Open the HTML in a browser and print to PDF if needed.

The app stores calls in a daily journal using Africa/Casablanca dates. The journal searches titles and both original/reviewed transcripts. One analysis runs at a time.

## Install on a fresh computer

The tested setup uses Python 3.11, an NVIDIA RTX 4060 Laptop GPU with 8 GB VRAM, and about 16 GB main RAM. A recent NVIDIA driver is required. CPU mode is available but slower.

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Create a free Hugging Face account, accept [Community-1 access conditions](https://huggingface.co/pyannote/speaker-diarization-community-1), and create a Read token.
3. Copy `.env.example` to `.env` and set `HF_TOKEN` locally. Keep that file private.
4. Run the following commands from the project folder:

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe download_models.py --whisper turbo
.\.venv\Scripts\python.exe download_models.py --whisper large-v3
.\start.ps1
```

Model downloads require internet. Analysis uses local model paths and Hugging Face offline mode. There are no paid API calls. The optional Groq key is not used.

`requirements-lock.txt` records all tested versions. The two CUDA PyTorch packages are installed from the official PyTorch index before the other packages. The setup script preserves that GPU build.

## What is included

- Microphone recording after permission in the browser; file import up to 1 GB.
- Local Whisper transcription with word timestamps.
- Silero speech detection and overall speech percentage.
- pyannote speaker turns, individual times, overlap, and unassigned speech.
- Internal pauses with a chosen minimum length; separate leading/trailing gaps.
- Waveform and speaker timeline, transcript playback controls, search.
- SQLite daily journal, saved reviews, exports, database backup, call deletion.
- A separate learning notebook and presentation guide.

## Simple file map

| File | Job |
| --- | --- |
| `app.py` | Streamlit interface |
| `worker.py` | Background entry point |
| `core/audio.py` | Decode audio, detect speech, make a small waveform |
| `core/models.py` | Run the local transcription and speaker models |
| `core/metrics.py` | Calculate times and pauses |
| `core/pipeline.py` | Run the stages and save progress |
| `core/storage.py` | SQLite calls, reviews, backup, deletion |
| `core/reports.py` | TXT, CSV, JSON, printable HTML |
| `core/i18n.py` | English and French labels |
| `core/config.py` | Local paths and privacy settings |
| `learning/` | Independent educational notebook |
| `docs/` | Technical explanation, demo, validation, troubleshooting |
| `tests/` | Automated checks and explicit model/browser checks |

Downloaded weights are in `models/`. User recordings and the database are in `data/`. Generated verification samples are in `test-results/`. These folders, `.env`, and `.venv` are excluded from Git.

## Learning notebook

Open `learning/understand_callscope.ipynb` in VS Code and choose a Python kernel. The main lesson uses invented data and has no dependency on app code, tokens, or the database. Its optional real-model example is off by default.

Jupyter packages are not required to launch the app. See `learning/requirements.txt` for an independent learning environment.

Read `docs/HOW_IT_WORKS.md` for the pipeline, `docs/MODEL_GUIDE.md` for the AI concepts, and `docs/PRESENTATION.md` to prepare your client demonstration.

## Tests

```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Model and browser verification are explicit scripts because they need local weights, a GPU, and a browser. See `docs/VALIDATION.md`.

## Data and limits

- The SQLite database is not encrypted. This version is for one trusted local user.
- Calls remain until deleted. Deleting a call removes its audio and saved analysis.
- Database backups contain results and reviews. Copy `data/calls/` too for audio backups. Make a full folder backup only after jobs finish and the app closes.
- Do not expose the Streamlit server to the internet. Multi-user hosting and call-center telephone integration are outside this local pilot.
- A file-size limit is not a guarantee that every file below it will fit in memory. Long calls need enough RAM, disk space, and processing time.
- Models make errors. Mixed languages, distant voices, noise, and overlap require human review. Descriptive indicators are not employee quality scores.

See `THIRD_PARTY_NOTICES.md` for component credits and license links.
