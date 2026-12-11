"""Run a saved call in a background process so the page stays usable."""

import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from core.config import DATA, ROOT
from core import storage


@contextmanager
def analysis_lock():
    """Only one job may use the GPU at a time."""
    import msvcrt
    DATA.mkdir(exist_ok=True, parents=True)
    with (DATA / "analysis.lock").open("a+b") as handle:
        handle.seek(0)
        handle.write(b"0")
        handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("busy") from None
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def start_analysis(identifier):
    storage.set_state(identifier, "queued", 0, "queued")
    try:
        process = subprocess.Popen(
            [sys.executable, str(ROOT / "worker.py"), identifier], cwd=ROOT,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        # The worker owns all later state changes, so do not overwrite its progress.
        with storage.connect() as connection:
            connection.execute("UPDATE calls SET pid=? WHERE id=? AND status IN ('queued','processing')",
                               (process.pid, identifier))
        return process.pid
    except OSError:
        storage.set_state(identifier, "failed", 0, "failed", "worker_start")
        raise


def reconcile_jobs():
    """A closed or crashed worker should not leave an endless progress bar."""
    import psutil
    for call in storage.list_calls():
        if call["status"] in ("queued", "processing") and call["pid"]:
            try:
                process = psutil.Process(call["pid"])
                args = process.cmdline()
                alive = (process.is_running() and call["id"] in args
                         and any(Path(arg).name == "worker.py" for arg in args))
            except psutil.Error:
                alive = False
            if not alive:
                storage.set_state(call["id"], "failed", call["progress"], "failed", "interrupted")


def run(identifier):
    from core.audio import prepare_audio, speech_intervals, waveform
    from core.metrics import calculate_metrics, speaker_for_interval
    from core.models import transcribe, diarize
    import importlib.metadata

    started = time.perf_counter()
    call = storage.get_call(identifier)
    if not call:
        raise ValueError("missing_call")
    options = call["options"]
    folder = storage.call_folder(identifier)
    source = next(folder.glob("source.*"), None)
    if not source:
        raise ValueError("missing_audio")
    with analysis_lock():
        storage.set_state(identifier, "preparing", 0.03, pid=os.getpid())
        audio = folder / "analysis.wav"
        quality = prepare_audio(source, audio)
        storage.set_state(identifier, "speech", 0.09)
        speech = speech_intervals(audio, options.get("vad_threshold", 0.5))
        segments, languages, turns, exclusive, device = [], [], [], [], "cpu"
        storage.set_state(identifier, "transcription", 0.18)
        if speech:
            segments, languages, device = transcribe(
                audio, options, lambda p: storage.set_state(identifier, "transcription", p), speech)
        if options.get("diarization", True) and speech:
            storage.set_state(identifier, "speakers", 0.62)
            turns, exclusive = diarize(
                audio, options, lambda p: storage.set_state(identifier, "speakers", p))
        storage.set_state(identifier, "report", 0.92)
        aligned = []
        for segment in segments:
            words = segment["words"]
            if not words or not exclusive:
                segment["speaker"] = speaker_for_interval(segment["start"], segment["end"], exclusive)
                aligned.append(segment)
                continue
            # Break a transcript segment when the predicted speaker changes.
            groups = []
            for word in words:
                speaker = speaker_for_interval(word["start"], word["end"], exclusive)
                if not groups or groups[-1]["speaker"] != speaker:
                    groups.append({"speaker": speaker, "words": []})
                groups[-1]["words"].append(word)
            for group in groups:
                selected = group["words"]
                aligned.append({**segment, "start": selected[0]["start"],
                                "end": selected[-1]["end"],
                                "text": "".join(w["text"] for w in selected).strip(),
                                "words": selected, "speaker": group["speaker"]})
        metrics = calculate_metrics(quality["duration"], speech, turns,
                                    options.get("pause_threshold", 1.0))
        result = {
            "schema_version": 1, "quality": quality, "speech": speech,
            "turns": turns, "exclusive_turns": exclusive, "segments": aligned,
            "languages": languages, "metrics": metrics, "waveform": waveform(audio),
            "processing_seconds": time.perf_counter() - started, "device": device,
            "versions": {name: importlib.metadata.version(name) for name in
                         ("faster-whisper", "pyannote.audio", "torch", "streamlit")},
            "completed_at": storage.now(),
        }
        # The database transaction is the source of truth; exports are generated on demand.
        storage.finish_call(identifier, result)
    return result


def safe_run(identifier):
    """Store a useful error category without storing secrets or raw tracebacks."""
    try:
        return run(identifier)
    except Exception as error:
        message = str(error).lower()
        code = "analysis_failed"
        for text, category in (
            ("busy", "busy"), ("out of memory", "memory"),
            ("transcription_model_missing", "models"), ("speaker_model_missing", "models"),
            ("cuda", "gpu"), ("cudnn", "gpu"), ("cublas", "gpu"),
            ("no audio", "audio"), ("invalid data", "audio"),
            ("empty", "audio"), ("missing_audio", "audio"),
            ("offline", "models"), ("huggingface", "models"),
        ):
            if text in message:
                code = category
                break
        storage.set_state(identifier, "failed", 0, "failed", code)
        return None
