"""Keep paths and local settings in one place."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
# Keep downloads in this project and turn off optional usage reporting.
os.environ.setdefault("HF_HOME", str(ROOT / "models" / "huggingface"))
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["PYANNOTE_METRICS_ENABLED"] = "0"
os.environ["DO_NOT_TRACK"] = "1"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

DATA = (ROOT / os.environ.get("CALLSCOPE_DATA_FOLDER", "data")).resolve()
DATA.relative_to(ROOT)  # Keep configurable test data inside the project.
CALLS = DATA / "calls"
DB = DATA / "calls.sqlite3"
MODELS = ROOT / "models"
SAMPLE_RATE = 16000
SPEAKER_MODEL = "pyannote/speaker-diarization-community-1"


def prepare_folders():
    for folder in (CALLS, MODELS):
        folder.mkdir(parents=True, exist_ok=True)


def local_model(name):
    return MODELS / "whisper" / name
