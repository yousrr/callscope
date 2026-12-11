"""Check the real CPU fallback on one short French evaluation clip."""

import json
import os
import shutil
import sys
from pathlib import Path

os.environ["CALLSCOPE_DATA_FOLDER"]="test-results/cpu-data"
os.environ["HF_HUB_OFFLINE"]="1"
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core import storage
from core.config import prepare_folders
from core.pipeline import run

prepare_folders()
storage.initialize()
source=ROOT/"test-results/audio/fleurs/fr_fr.wav"
identifier=storage.add_call("CPU fallback test",source.name,{"model":"turbo","language":"fr",
    "diarization":True,"speakers":1,"device":"cpu","pause_threshold":1.0})
folder=storage.call_folder(identifier)
folder.mkdir()
shutil.copyfile(source,folder/"source.wav")
result=run(identifier)
assert result["device"]=="cpu"
assert result["segments"] and result["turns"]
report={"passed":True,"audio_seconds":result["metrics"]["duration"],
    "processing_seconds":result["processing_seconds"],"device":result["device"]}
(ROOT/"test-results/cpu-verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print(f"CPU fallback passed on {report['audio_seconds']:.1f}s French audio in {report['processing_seconds']:.1f}s.")
