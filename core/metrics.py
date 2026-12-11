"""Time calculations. This file does not need an AI model."""

import math
from collections import defaultdict


def merge_intervals(intervals, duration):
    """Join overlaps so the same second is never counted twice."""
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("The recording duration must be greater than zero.")
    clean = []
    for item in intervals:
        start, end = float(item["start"]), float(item["end"])
        if not math.isfinite(start) or not math.isfinite(end):
            raise ValueError("Times must be finite numbers.")
        start, end = max(0.0, start), min(duration, end)
        if end > start:
            clean.append({"start": start, "end": end})
    merged = []
    for item in sorted(clean, key=lambda x: x["start"]):
        if merged and item["start"] <= merged[-1]["end"]:
            merged[-1]["end"] = max(merged[-1]["end"], item["end"])
        else:
            merged.append(item.copy())
    return merged


def interval_duration(intervals):
    return sum(item["end"] - item["start"] for item in intervals)


def transcription_blocks(speech, duration, max_seconds=20.0, max_gap=0.6):
    """Keep natural breaks so one language does not hide another in one window."""
    groups=[]
    for interval in merge_intervals(speech,duration):
        if (groups and interval["start"]-groups[-1]["end"]<=max_gap
                and interval["end"]-groups[-1]["start"]<=max_seconds):
            groups[-1]["end"]=interval["end"]
        else:
            groups.append(interval.copy())
    blocks=[]
    for group in groups:
        start=group["start"]
        while start<group["end"]:
            end=min(group["end"],start+max_seconds)
            blocks.append({"start":start,"end":end})
            start=end
    return blocks


def intersect_intervals(left, right):
    """Both inputs must already be sorted and merged."""
    result, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        start = max(left[i]["start"], right[j]["start"])
        end = min(left[i]["end"], right[j]["end"])
        if end > start:
            result.append({"start": start, "end": end})
        if left[i]["end"] <= right[j]["end"]:
            i += 1
        else:
            j += 1
    return result


def calculate_metrics(duration, speech, turns=(), pause_threshold=1.0):
    if not math.isfinite(pause_threshold) or pause_threshold <= 0:
        raise ValueError("The pause threshold must be greater than zero.")
    speech = merge_intervals(speech, duration)
    gaps, cursor = [], 0.0
    for item in speech:
        if item["start"] > cursor:
            gaps.append({"start": cursor, "end": item["start"],
                         "kind": "leading" if cursor == 0 else "internal"})
        cursor = item["end"]
    if cursor < duration:
        gaps.append({"start": cursor, "end": duration,
                     "kind": "trailing" if speech else "whole_recording"})
    for gap in gaps:
        gap["duration"] = gap["end"] - gap["start"]
    pauses = [g for g in gaps if g["kind"] == "internal"
              and g["duration"] + 1e-9 >= pause_threshold]
    speech_seconds = interval_duration(speech)
    by_speaker = defaultdict(list)
    for turn in turns:
        by_speaker[turn["speaker"]].append(turn)
    speaker_intervals = {}
    for speaker, intervals in by_speaker.items():
        # Speaker totals use the same speech mask as the overall speech total.
        speaker_intervals[speaker] = intersect_intervals(
            merge_intervals(intervals, duration), speech)
    events = []
    for intervals in speaker_intervals.values():
        for item in intervals:
            events.extend([(item["start"], 1), (item["end"], -1)])
    overlap, active, previous = 0.0, 0, 0.0
    for time, change in sorted(events):
        if active >= 2:
            overlap += time - previous
        active += change
        previous = time
    assigned = merge_intervals(
        [i for group in speaker_intervals.values() for i in group], duration)
    return {
        "duration": duration,
        "speech_seconds": speech_seconds,
        "non_speech_seconds": max(0.0, duration - speech_seconds),
        "speech_percent": 100 * speech_seconds / duration,
        "pause_threshold": pause_threshold,
        "pause_count": len(pauses),
        "pause_seconds": sum(g["duration"] for g in pauses),
        "average_pause": sum(g["duration"] for g in pauses) / len(pauses) if pauses else 0.0,
        "longest_pause": max((g["duration"] for g in pauses), default=0.0),
        "longest_non_speech": max((g["duration"] for g in gaps), default=0.0),
        "leading_seconds": gaps[0]["duration"] if gaps and gaps[0]["kind"] == "leading" else 0.0,
        "trailing_seconds": gaps[-1]["duration"] if gaps and gaps[-1]["kind"] == "trailing" else 0.0,
        "speaker_seconds": {s: interval_duration(v) for s, v in speaker_intervals.items()},
        "overlap_seconds": overlap,
        "unassigned_speech_seconds": max(0.0, speech_seconds - interval_duration(assigned)),
        "gaps": gaps,
        "pauses": pauses,
    }


def speaker_for_interval(start, end, turns):
    """Use time overlap, not the meaning of the text, to attach a speaker."""
    scores = defaultdict(float)
    for turn in turns:
        overlap = min(end, turn["end"]) - max(start, turn["start"])
        if overlap > 0:
            scores[turn["speaker"]] += overlap
    return max(scores, key=scores.get) if scores else "UNKNOWN"


def clock(seconds):
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"
