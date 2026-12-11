"""Read common audio formats and save a small analysis copy."""

import numpy as np
import soundfile as sf

from core.config import SAMPLE_RATE


def prepare_audio(source, destination):
    """Decode in small pieces. Keep the original file for playback."""
    import av
    samples, peak, count = 0, 0.0, 0
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    with av.open(str(source)) as container, sf.SoundFile(
            destination, "w", samplerate=SAMPLE_RATE, channels=1,
            format="WAV", subtype="PCM_16") as output:
        if not container.streams.audio:
            raise ValueError("No audio track found.")
        for frame in container.decode(audio=0):
            for converted in resampler.resample(frame):
                values = converted.to_ndarray().reshape(-1)
                output.write(values)
                samples += len(values)
                if len(values):
                    peak = max(peak, float(np.abs(values.astype(np.float32)).max()) / 32768)
                    count += int(np.count_nonzero(np.abs(values.astype(np.int32)) >= 32760))
        for converted in resampler.resample(None):
            values = converted.to_ndarray().reshape(-1)
            output.write(values)
            samples += len(values)
    if samples == 0:
        raise ValueError("The recording is empty.")
    return {"duration": samples / SAMPLE_RATE, "sample_rate": SAMPLE_RATE,
            "peak": peak, "clipped_fraction": count / samples}


def speech_intervals(path, threshold=0.5):
    """Run the bundled Silero model in 5-minute pieces on the CPU."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    from core.metrics import merge_intervals
    result, total = [], sf.info(path).duration
    # Overlap the pieces so speech on an artificial boundary is not cut off.
    block = 300 * SAMPLE_RATE
    overlap = SAMPLE_RATE
    with sf.SoundFile(path) as audio:
        start = 0
        while start < len(audio):
            audio.seek(start)
            values = audio.read(block, dtype="float32")
            timestamps = get_speech_timestamps(values, VadOptions(
                threshold=threshold, min_speech_duration_ms=150,
                min_silence_duration_ms=200, speech_pad_ms=30))
            result.extend({"start": (start + t["start"]) / SAMPLE_RATE,
                           "end": (start + t["end"]) / SAMPLE_RATE} for t in timestamps)
            if start + len(values) >= len(audio):
                break
            start += block - overlap
    return merge_intervals(result, total)


def waveform(path, points=1600):
    """Make a small peak envelope without keeping the full call in the UI."""
    with sf.SoundFile(path) as audio:
        step = max(1, int(np.ceil(len(audio) / points)))
        times, peaks = [], []
        for index in range(0, len(audio), step):
            values = audio.read(step, dtype="float32", always_2d=True)
            times.append(index / audio.samplerate)
            peaks.append(float(np.abs(values).max()) if len(values) else 0)
    return {"time": times, "peak": peaks}
