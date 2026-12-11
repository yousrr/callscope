import json
import os
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from core import storage
from core.audio import prepare_audio, speech_intervals, waveform


def test_silent_stereo_audio_is_resampled_without_inventing_speech(tmp_path):
    source=tmp_path/"stereo.wav"
    target=tmp_path/"prepared.wav"
    sf.write(source,np.zeros((44100*2,2),dtype=np.float32),44100)
    quality=prepare_audio(source,target)
    assert quality["duration"]==2
    assert sf.info(target).samplerate==16000
    assert sf.info(target).channels==1
    assert speech_intervals(target)==[]
    assert len(waveform(target)["time"])<=1600


def test_invalid_audio_is_rejected(tmp_path):
    source=tmp_path/"not-audio.wav"
    source.write_bytes(b"not an audio file")
    with pytest.raises(Exception):
        prepare_audio(source,tmp_path/"target.wav")


@pytest.mark.parametrize("extension,codec,container",[
    (".flac","flac","flac"),(".mp3","libmp3lame","mp3"),(".m4a","aac","ipod")])
def test_common_compressed_audio_formats(tmp_path,extension,codec,container):
    import av
    from fractions import Fraction
    source=tmp_path/("sample"+extension)
    values=(np.sin(np.arange(32000)*2*np.pi*220/16000)*12000).astype(np.int16)
    with av.open(str(source),"w",format=container) as output:
        stream=output.add_stream(codec,rate=16000)
        stream.layout="mono"
        frame=av.AudioFrame.from_ndarray(values.reshape(1,-1),format="s16",layout="mono")
        frame.sample_rate=16000
        frame.pts=0
        frame.time_base=Fraction(1,16000)
        for packet in stream.encode(frame):
            output.mux(packet)
        for packet in stream.encode(None):
            output.mux(packet)
    quality=prepare_audio(source,tmp_path/"decoded.wav")
    assert 1.9<=quality["duration"]<=2.2
    assert quality["peak"]>.2


def test_deleting_a_saved_call_removes_only_its_own_files(tmp_path,monkeypatch):
    db=tmp_path/"calls.sqlite3"
    calls=tmp_path/"calls"
    calls.mkdir()
    monkeypatch.setattr(storage,"CALLS",calls)
    storage.initialize(db)
    identifier=storage.add_call("Delete test","source.wav",{},db=db)
    folder=storage.call_folder(identifier)
    folder.mkdir()
    (folder/"source.wav").write_bytes(b"test")
    other=calls/"keep.txt"
    other.write_text("keep")
    storage.delete_call(identifier,db=db)
    assert not folder.exists()
    assert storage.get_call(identifier,db=db) is None
    assert other.read_text()=="keep"


def test_active_call_cannot_be_deleted(tmp_path):
    db=tmp_path/"calls.sqlite3"
    storage.initialize(db)
    identifier=storage.add_call("Active test","source.wav",{},db=db)
    storage.set_state(identifier,"speech",.1,db=db)
    with pytest.raises(ValueError):
        storage.delete_call(identifier,db=db)


def test_finished_worker_is_marked_interrupted(monkeypatch):
    from core import pipeline
    calls=[{"id":"a"*32,"status":"processing","pid":999999999,"progress":.4}]
    events=[]
    monkeypatch.setattr(storage,"list_calls",lambda:calls)
    monkeypatch.setattr(storage,"set_state",lambda *args:events.append(args))
    pipeline.reconcile_jobs()
    assert events[0][-1]=="interrupted"
