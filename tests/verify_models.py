"""Explicit integration checks. Run this manually; it uses the downloaded models."""

import json
import os
import re
import sys
import time
from pathlib import Path

os.environ["CALLSCOPE_DATA_FOLDER"] = "test-results/model-test-data"
os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from core import storage
from core.config import ROOT, SAMPLE_RATE, prepare_folders
from core.pipeline import run
from core.audio import prepare_audio, speech_intervals, waveform


def word_error_rate(reference,hypothesis):
    def words(text):
        return re.findall(r"[a-z]+",text.lower())
    a,b = words(reference),words(hypothesis)
    row = list(range(len(b)+1))
    for i,left in enumerate(a,1):
        following = [i]
        for j,right in enumerate(b,1):
            following.append(min(following[-1]+1,row[j]+1,row[j-1]+(left!=right)))
        row = following
    return row[-1]/max(1,len(a))


def main():
    import math
    prepare_folders()
    storage.initialize()
    output = ROOT / "test-results"
    folder = output / "audio"
    clips,reference_turns,cursor = [np.zeros(2*SAMPLE_RATE,dtype=np.float32)],[],2.0
    references = [
        "Hello. I am calling because my last invoice contains an extra charge. Could you please check my account?",
        "Of course. I can check the invoice. Please tell me the date of the charge and the amount.",
        "The charge was added on Monday. It is twenty five dollars. I did not order this service.",
        "Thank you. I found the duplicate charge. I will remove it and send you a corrected invoice today."]
    for i,gap in enumerate((1.5,2.2,.7,3.0)):
        values,rate = sf.read(folder / f"voice-{i}.wav",dtype="float32")
        divisor = math.gcd(rate,SAMPLE_RATE)
        values = resample_poly(values,SAMPLE_RATE//divisor,rate//divisor).astype(np.float32)
        clips.extend([values,np.zeros(int(gap*SAMPLE_RATE),dtype=np.float32)])
        reference_turns.append({"start":cursor,"end":cursor+len(values)/SAMPLE_RATE,"speaker":i%2})
        cursor += len(values)/SAMPLE_RATE+gap
    conversation = folder / "synthetic-conversation.wav"
    sf.write(conversation,np.concatenate(clips),SAMPLE_RATE)
    report = {"sample_type":"synthetic Windows speech; not a real client call",
              "reference_turns":reference_turns,"runs":[]}
    for model in ("turbo","large-v3"):
        options = {"model":model,"language":"auto","diarization":True,"speakers":2,
                   "pause_threshold":1.0,"device":"auto"}
        identifier = storage.add_call("Synthetic verification · "+model,conversation.name,options)
        destination = storage.call_folder(identifier)
        destination.mkdir()
        (destination/"source.wav").write_bytes(conversation.read_bytes())
        result = run(identifier)
        text = " ".join(segment["text"] for segment in result["segments"])
        wer = word_error_rate(" ".join(references),text)
        assert result["device"]=="cuda", "GPU was not used"
        assert wer < .35, f"Unexpected transcription error rate: {wer}"
        assert len(result["metrics"]["speaker_seconds"])==2, "Expected two voice groups"
        assert result["metrics"]["speech_seconds"]>15
        assert result["metrics"]["pause_count"]>=2
        from speaker_agreement import sampled_speaker_agreement
        agreement=sampled_speaker_agreement(result["speech"],result["turns"],reference_turns)
        assert agreement>.9,"Unexpected voice assignment errors"
        report["runs"].append({"model":model,"call_id":identifier,"wer":wer,
                               "sampled_speaker_agreement":agreement,
                               "processing_seconds":result["processing_seconds"],
                               "metrics":result["metrics"],"transcript":text,"turns":result["turns"]})
        print(f"{model}: GPU pipeline passed, WER={wer:.3f}, {result['processing_seconds']:.1f}s",flush=True)
    # Long file test is about decoding, speech detection, and memory, not ASR accuracy.
    long_file = folder / "65-minutes-silent.wav"
    with sf.SoundFile(long_file,"w",samplerate=SAMPLE_RATE,channels=1,subtype="PCM_16") as target:
        block = np.zeros(SAMPLE_RATE*60,dtype=np.float32)
        for _ in range(65):
            target.write(block)
    started = time.perf_counter()
    prepared = folder / "65-minutes-prepared.wav"
    quality = prepare_audio(long_file,prepared)
    assert quality["duration"]==3900
    assert speech_intervals(prepared)==[]
    assert len(waveform(prepared)["time"])<=1600
    report["long_silent_audio"]={"seconds":3900,"passed":True,"processing_seconds":time.perf_counter()-started}
    output.mkdir(exist_ok=True)
    (output/"model-verification.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print("65-minute silent decode/VAD test passed. Report saved in test-results/model-verification.json.",flush=True)


if __name__=="__main__":
    main()
