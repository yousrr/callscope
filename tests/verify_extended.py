"""Offline tests on public language clips and a long synthetic speech file."""

import json
import os
import re
import socket
import sys
import threading
import time
from pathlib import Path

os.environ["CALLSCOPE_DATA_FOLDER"] = "test-results/extended-test-data"
os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import numpy as np
import psutil
import soundfile as sf

from core.config import ROOT, prepare_folders
from core import storage
from core.pipeline import run

network_attempts = []
def block_network(*args,**kwargs):
    network_attempts.append("An outgoing socket request was blocked")
    raise OSError("External network is disabled for this integration test")


def wer(reference,prediction):
    a,b = [re.findall(r"\w+",text.casefold()) for text in (reference,prediction)]
    previous = list(range(len(b)+1))
    for i,left in enumerate(a,1):
        current = [i]
        for j,right in enumerate(b,1):
            current.append(min(current[-1]+1,previous[j]+1,previous[j-1]+(left!=right)))
        previous=current
    return previous[-1]/max(1,len(a))


def analyze_file(path,title,model="turbo",speakers=1,language="auto"):
    options={"model":model,"language":language,"speakers":speakers,
             "diarization":True,"pause_threshold":1.0,"device":"auto"}
    identifier=storage.add_call(title,path.name,options)
    folder=storage.call_folder(identifier)
    folder.mkdir()
    import shutil
    shutil.copyfile(path,folder/("source"+path.suffix))
    result=run(identifier)
    return identifier,result


def main():
    prepare_folders()
    storage.initialize()
    output=ROOT/"test-results"
    references=json.loads((output/"audio/fleurs/references.json").read_text(encoding="utf-8"))
    # No model stage should open any outgoing socket after the one-time downloads.
    socket.socket.connect=block_network
    socket.socket.connect_ex=block_network
    socket.create_connection=block_network
    report={"public_clips":[],"network_attempts":network_attempts}
    mixed=[]
    for item in references:
        path=ROOT/item["file"]
        _,result=analyze_file(path,"Public language check · "+item["config"],language="auto")
        text=" ".join(s["text"] for s in result["segments"])
        score=wer(item["reference"],text)
        assert text.strip(),"A public language clip produced an empty transcript"
        report["public_clips"].append({**item,"transcript":text,"wer":score,
            "seconds":result["metrics"]["duration"],"processing_seconds":result["processing_seconds"]})
        print(f"Public {item['config']}: transcript produced, normalized WER={score:.3f}",flush=True)
        if item["config"] in ("en_us","fr_fr"):
            # Prepared files already have the model's required sample rate.
            from core.audio import prepare_audio
            prepared=path.with_name(path.stem+"-prepared.wav")
            prepare_audio(path,prepared)
            values,_=sf.read(prepared,dtype="float32")
            mixed.extend([values,np.zeros(16000,dtype=np.float32)])
    mixed_file=output/"audio/mixed-en-fr.wav"
    sf.write(mixed_file,np.concatenate(mixed),16000)
    _,mixed_result=analyze_file(mixed_file,"Mixed English and French test",speakers=2)
    mixed_text=" ".join(s["text"] for s in mixed_result["segments"])
    mixed_reference=" ".join(item["reference"] for item in references if item["config"] in ("en_us","fr_fr"))
    mixed_score=wer(mixed_reference,mixed_text)
    assert {item["language"] for item in mixed_result["languages"]}>={"en","fr"},"Both spoken languages must remain in the output"
    assert mixed_score<.35,"Mixed-language words were lost or translated"
    report["mixed_en_fr"]={"transcript":mixed_text,"processing_seconds":mixed_result["processing_seconds"],
                           "seconds":mixed_result["metrics"]["duration"],"wer":mixed_score,
                           "languages":mixed_result["languages"]}
    print("Mixed English/French clip completed offline.",flush=True)

    source,_=sf.read(output/"audio/synthetic-conversation.wav",dtype="float32")
    long_file=output/"audio/long-synthetic-speech.wav"
    repeats=int(np.ceil(65*60/(len(source)/16000)))
    with sf.SoundFile(long_file,"w",samplerate=16000,channels=1,subtype="PCM_16") as target:
        for _ in range(repeats):
            target.write(source)
    peak_rss=[0]
    gpu_used=[0]
    stop=threading.Event()
    process=psutil.Process()
    def monitor():
        import subprocess
        check=0
        while not stop.wait(.5):
            peak_rss[0]=max(peak_rss[0],process.memory_info().rss)
            check+=1
            if check%10==0:
                try:
                    output=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0,timeout=3)
                    gpu_used[0]=max(gpu_used[0],int(output.decode().strip().splitlines()[0]))
                except (OSError,ValueError,subprocess.SubprocessError):
                    pass
    thread=threading.Thread(target=monitor,daemon=True)
    thread.start()
    try:
        identifier,result=analyze_file(long_file,"65-minute repeated synthetic speech test",speakers=2,language="en")
    finally:
        stop.set()
        thread.join()
    assert result["metrics"]["duration"]>=3900
    assert result["device"]=="cuda"
    assert len(result["metrics"]["speaker_seconds"])==2
    assert len(result["segments"])>repeats*2
    report["long_speech"]={"call_id":identifier,"seconds":result["metrics"]["duration"],
        "processing_seconds":result["processing_seconds"],"peak_process_rss_mib":peak_rss[0]/1024**2,
        "peak_total_gpu_mib_sampled":gpu_used[0],
        "segments":len(result["segments"]),"metrics":result["metrics"],
        "sample_type":"Repeated synthetic two-voice English; a capacity check, not representative real call accuracy"}
    assert not network_attempts,"A component attempted an outgoing connection"
    (output/"extended-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Long speech test passed: {result['metrics']['duration']:.1f}s audio in {result['processing_seconds']:.1f}s; peak process RSS {peak_rss[0]/1024**2:.0f} MiB.",flush=True)
    print("No outgoing socket connections were attempted.",flush=True)


if __name__=="__main__":
    main()
