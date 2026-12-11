"""Write a readable report from the measured integration-test results."""

import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
basic=json.loads((ROOT/"test-results/model-verification.json").read_text(encoding="utf-8"))
extended=json.loads((ROOT/"test-results/extended-verification.json").read_text(encoding="utf-8"))
long=extended["long_speech"]
cpu=json.loads((ROOT/"test-results/cpu-verification.json").read_text(encoding="utf-8"))
model_rows="\n".join(f"| {item['model']} | {item['wer']*100:.1f}% | {item['processing_seconds']:.1f} s | {item['sampled_speaker_agreement']*100:.1f}% |" for item in basic["runs"])
language_rows="\n".join(f"| {item['config']} | {item['seconds']:.2f} s | {item['wer']*100:.1f}% | {item['processing_seconds']:.1f} s |" for item in extended["public_clips"])
report=f"""# Validation on this laptop

Checked on 3 November 2026. These are observed results on named fixtures, not general accuracy or speed guarantees.

## Hardware and runtime

- NVIDIA RTX 4060 Laptop GPU, 8,188 MiB dedicated GPU memory.
- About 15.7 GiB main RAM, Windows, reported Intel i7 12th generation.
- Python 3.11.17; torch/torchaudio 2.9.1+cu128.
- faster-whisper 1.2.1; pyannote.audio 4.0.7; Streamlit 1.66.1.
- Local models: Whisper Turbo, Whisper Large V3, pyannote Community-1.
- Whisper GPU setting: int8_float16. One analysis at a time.

## Automated checks

32 pytest checks passed. They cover interval unions, overlap with multiple voices, speech masking, leading/trailing gaps, no-speech audio, invalid times and files, stereo resampling, WAV/FLAC/MP3/M4A decoding, SQL parameters, Unicode search, original/review separation, backups, deletion boundaries, worker interruption, both interface languages, and the four empty screens.

The independent learning notebook was validated and its main cells executed. Its optional real-model example stays off by default.

Browser checks used a separate test database. They exercised file upload, a real background GPU job, results, journal search, English/French switching, report download, role assignment, saved text correction, transcript playback seeking, and a mobile viewport. Browser recording was checked using a fake microphone. The physical laptop microphone and room acoustics still need a real user trial.

The local token was found only in the user's .env settings, with no copies in project source, requirements, documentation, or notebook files.

The complete CPU fallback also passed on a {cpu['audio_seconds']:.1f}-second French clip in {cpu['processing_seconds']:.1f} seconds, including transcription and speaker turns.

## Synthetic two-voice English conversation

The audio is about 39.2 seconds, generated with Windows David and Zira voices. We know the text and voice identity of each source clip. It contains several pauses and alternating speakers. It is not a real customer call.

| Model | Word error rate | Whole pipeline time | Sampled speaker agreement |
| --- | --- | --- | --- |
{model_rows}

The English WER normalization lowercases text and compares alphabetic word tokens. Numbers written as digits versus words can count as errors. Speaker agreement samples every 20 ms within detected speech and known clip spans, after matching arbitrary speaker labels. It is not a complete diarization error rate or an evaluation of overlap accuracy on real speech.

## Public multilingual samples

One public FLEURS test clip per language was used. Each source filename and reference is in test-results/audio/fleurs/references.json. No training or fine-tuning was done.

| Language config | Audio duration | Word error rate | Whole pipeline time |
| --- | --- | --- | --- |
{language_rows}

These tiny checks cannot establish a language's typical accuracy. The public-clip comparison lowercases Unicode word tokens and retains digits and accents. Arabic spelling and tokenization can affect the score. Darija has not been evaluated.

The concatenated English/French test retained both spoken languages. Its normalized WER was {extended['mixed_en_fr']['wer']*100:.1f}%. This checks switching across a natural break. Rapid switching within the same speech block remains a limitation.

## Long-file checks

- A 65-minute silent file passed decoding, speech detection, and waveform generation. This check does not evaluate long speech recognition.
- A repeated synthetic two-voice speech file of **{long['seconds']/60:.2f} minutes** passed the whole GPU pipeline.
- Processing time: **{long['processing_seconds']/60:.2f} minutes** ({long['processing_seconds']:.1f} seconds).
- Peak measured process RSS: **{long['peak_process_rss_mib']:.0f} MiB**, about {long['peak_process_rss_mib']/1024:.2f} GiB. This excludes the browser and other programs.
- Saved transcript groups: {long['segments']}. Two voice groups were returned.

The long sample repeats clean English material. It tests duration, memory, persistence, and execution. It does not establish accuracy, speaker stability, or performance for every real hour-long call. Laptop power mode, other apps, model choice, and audio content change processing time.

## Offline check

The public-language, mixed-language, and long-speech integration run enabled Hugging Face offline mode and replaced outgoing Python socket connection functions with blockers. The models completed with **{len(extended['network_attempts'])} attempted outgoing socket connections**. This is an application-level test, not a packet-capture or operating-system firewall audit.

## Known limits before commercial operation

- A representative call-center dataset with manually checked references is still needed for acceptance testing.
- No real noisy call-center, Darija, telephone-channel, or long multi-person field evaluation has been completed.
- The built-in recorder depends on the browser and microphone. Long recordings should use a dedicated recorder and file import.
- Speaker role names and transcript text can be reviewed. Voice boundaries cannot be manually edited in this version.
- This is a single-user local app. It has no shared-center access management, encryption at rest, CRM integration, or automated retention policy.
- User recordings remain until deleted. Backups of the database and audio need to be kept together.
- Optional TorchCodec file decoding is unavailable on this Windows environment. The app successfully uses PyAV and the documented preloaded-waveform input path for pyannote.

## Repeat the checks

```powershell
.\\.venv\\Scripts\\python.exe -m pytest -q
.\\tests\\make_test_audio.ps1
.\\.venv\\Scripts\\python.exe tests\\download_test_samples.py
.\\.venv\\Scripts\\python.exe tests\\verify_models.py
.\\.venv\\Scripts\\python.exe tests\\verify_extended.py
```

Run model tests one at a time. To repeat browser checks, start a separate server with `$env:CALLSCOPE_DATA_FOLDER='test-results/browser-data'` and `python -m streamlit run app.py`, then run browser_check.py, check_saved_call.py, and check_recording.py from tests/. Install the Playwright browser first if it is missing. Stop that server afterwards so normal startup uses the real data/ folder.

The generated JSON reports and screenshots remain in test-results/. The production journal contains no seeded synthetic calls.
"""
(ROOT/"docs/VALIDATION.md").write_text(report,encoding="utf-8")
print("Validation report written from measured results.")
