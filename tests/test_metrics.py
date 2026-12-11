import math
import random

import pytest

from core.metrics import calculate_metrics, merge_intervals, speaker_for_interval, transcription_blocks


def test_speech_is_a_union_and_boundary_gaps_are_not_internal_pauses():
    result = calculate_metrics(20,[{"start":2,"end":5},{"start":4,"end":8},
                                   {"start":10,"end":15}],pause_threshold=1)
    assert result["speech_seconds"] == 11
    assert result["non_speech_seconds"] == 9
    assert result["pause_count"] == 1
    assert result["pause_seconds"] == 2
    assert result["leading_seconds"] == 2
    assert result["trailing_seconds"] == 5


def test_overlap_counts_a_second_once_even_with_three_speakers():
    speech = [{"start":0,"end":10}]
    turns = [{"start":0,"end":6,"speaker":"A"},
             {"start":4,"end":8,"speaker":"B"},
             {"start":5,"end":7,"speaker":"C"}]
    result = calculate_metrics(10,speech,turns)
    assert result["overlap_seconds"] == 3
    assert result["unassigned_speech_seconds"] == 2
    assert result["speaker_seconds"] == {"A":6,"B":4,"C":2}


def test_speaker_durations_use_the_same_speech_mask():
    result = calculate_metrics(10,[{"start":2,"end":4},{"start":6,"end":8}],
                               [{"start":0,"end":10,"speaker":"A"}])
    assert result["speaker_seconds"]["A"] == 4


def test_no_speech_has_no_conversational_pauses():
    result = calculate_metrics(15,[])
    assert result["speech_seconds"] == 0
    assert result["pause_count"] == 0
    assert result["gaps"] == [{"start":0,"end":15,"duration":15,"kind":"whole_recording"}]


def test_clamps_intervals_and_merges_touching_intervals():
    assert merge_intervals([{"start":-5,"end":2},{"start":2,"end":20},
                            {"start":12,"end":13}],10) == [{"start":0,"end":10}]


@pytest.mark.parametrize("duration",[0,-1,math.inf,math.nan])
def test_bad_duration_is_rejected(duration):
    with pytest.raises(ValueError):
        calculate_metrics(duration,[])


def test_non_finite_times_are_rejected():
    with pytest.raises(ValueError):
        calculate_metrics(10,[{"start":math.nan,"end":3}])


def test_speaker_assignment_uses_audio_overlap():
    turns = [{"start":0,"end":2,"speaker":"A"},{"start":2,"end":7,"speaker":"B"}]
    assert speaker_for_interval(1,5,turns) == "B"
    assert speaker_for_interval(8,9,turns) == "UNKNOWN"


def test_random_intervals_preserve_time_conservation():
    rng = random.Random(42)
    for _ in range(100):
        speech = [{"start":rng.uniform(-1,9),"end":rng.uniform(0,12)} for _ in range(20)]
        result = calculate_metrics(10,speech)
        assert 0 <= result["speech_seconds"] <= 10
        assert result["speech_seconds"] + result["non_speech_seconds"] == pytest.approx(10)
        assert sum(g["duration"] for g in result["gaps"]) == pytest.approx(result["non_speech_seconds"])


def test_transcription_keeps_natural_breaks_and_limits_window_length():
    speech=[{"start":0,"end":4},{"start":4.2,"end":8},
            {"start":9,"end":14},{"start":15,"end":58}]
    blocks=transcription_blocks(speech,60)
    assert blocks[:2]==[{"start":0,"end":8},{"start":9,"end":14}]
    assert all(item["end"]-item["start"]<=20 for item in blocks)
    assert sum(item["end"]-item["start"] for item in blocks)==56
