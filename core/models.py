"""Run free pretrained models locally. Downloading is a separate setup step."""

import gc
import os
from pathlib import Path

from core.config import MODELS, SPEAKER_MODEL, local_model


def release_gpu():
    gc.collect()
    import torch
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def transcribe(path, options, progress, speech):
    from faster_whisper import WhisperModel
    import soundfile as sf
    from core.metrics import transcription_blocks
    model_path = local_model(options["model"])
    if not (model_path / "model.bin").exists():
        raise FileNotFoundError("transcription_model_missing")
    import torch
    gpu = options.get("device", "auto") != "cpu" and torch.cuda.is_available()
    model = WhisperModel(str(model_path), device="cuda" if gpu else "cpu",
                         compute_type="int8_float16" if gpu else "int8",
                         cpu_threads=4, num_workers=1, local_files_only=True)
    segments, languages = [], {}
    with sf.SoundFile(path) as audio:
        duration=audio.frames/audio.samplerate
        blocks=transcription_blocks(speech,duration)
        for index,block in enumerate(blocks):
            # Add context at both edges. Keep words by their center to avoid duplicates.
            first=max(0,int((block["start"]-.2)*audio.samplerate))
            last=min(audio.frames,int((block["end"]+.2)*audio.samplerate))
            audio.seek(first)
            values=audio.read(last-first,dtype="float32")
            offset=first/audio.samplerate
            lower=(blocks[index-1]["end"]+block["start"])/2 if index else 0.0
            upper=(block["end"]+blocks[index+1]["start"])/2 if index+1<len(blocks) else duration
            iterator,info=model.transcribe(values,
                language=None if options["language"]=="auto" else options["language"],
                task="transcribe",beam_size=5,word_timestamps=True,vad_filter=False,
                condition_on_previous_text=False,multilingual=options["language"]=="auto")
            language=languages.setdefault(info.language,{"language":info.language,"seconds":0.0,
                                                         "probability_sum":0.0})
            length=block["end"]-block["start"]
            language["seconds"]+=length
            language["probability_sum"]+=info.language_probability*length
            for item in iterator:
                words=[{"start":max(0.0,w.start+offset),"end":min(duration,w.end+offset),
                        "text":w.word,"probability":w.probability}
                       for w in (item.words or [])
                       if lower<=offset+(w.start+w.end)/2<upper]
                if not words:
                    continue
                segments.append({"start":words[0]["start"],"end":words[-1]["end"],
                                 "text":"".join(w["text"] for w in words).strip(),"words":words,
                                 "speaker":"UNKNOWN","avg_logprob":item.avg_logprob,
                                 "no_speech_prob":item.no_speech_prob})
            progress(min(.58,.18+.40*block["end"]/duration))
    language_summary=[{"language":item["language"],"seconds":item["seconds"],
                       "probability":item["probability_sum"]/item["seconds"]}
                      for item in languages.values()]
    del model
    release_gpu()
    return segments, language_summary, "cuda" if gpu else "cpu"


def diarize(path, options, progress):
    import soundfile as sf
    import torch
    from pyannote.audio import Pipeline
    model_path = MODELS / "speakers"
    if not (model_path / "config.yaml").exists():
        raise FileNotFoundError("speaker_model_missing")
    # The downloaded config contains only local model paths.
    pipeline = Pipeline.from_pretrained(str(model_path / "config.yaml"))
    gpu = options.get("device", "auto") != "cpu" and torch.cuda.is_available()
    if gpu:
        pipeline.to(torch.device("cuda"))
    values, sample_rate = sf.read(path, dtype="float32")
    audio = {"waveform": torch.from_numpy(values).unsqueeze(0), "sample_rate": sample_rate}
    count = options.get("speakers", 2)

    highest = [0.62]
    def hook(step_name, artifact, file=None, total=None, completed=None):
        if total and completed is not None:
            base,span = (0.74,0.14) if step_name == "embeddings" else (0.62,0.12)
            highest[0] = max(highest[0],base+span*min(1,completed/total))
            progress(highest[0])

    kwargs = {"num_speakers": int(count)} if count else {"min_speakers": 1, "max_speakers": 6}
    with torch.inference_mode():
        result = pipeline(audio, hook=hook, **kwargs)
    turns = [{"start": float(turn.start), "end": float(turn.end), "speaker": speaker}
             for turn, speaker in result.speaker_diarization]
    exclusive = [{"start": float(turn.start), "end": float(turn.end), "speaker": speaker}
                 for turn, speaker in result.exclusive_speaker_diarization]
    del result, pipeline, audio, values
    release_gpu()
    return turns, exclusive


def readiness():
    return {
        "large-v3": (local_model("large-v3") / "model.bin").exists(),
        "turbo": (local_model("turbo") / "model.bin").exists(),
        "speakers": (MODELS / "speakers" / "config.yaml").exists(),
        "token": bool(os.environ.get("HF_TOKEN")),
    }
