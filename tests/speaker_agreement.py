"""Compare saved synthetic speaker turns against known clip voice identities."""

import itertools


def sampled_speaker_agreement(speech,turns,reference,step=.02):
    speakers=sorted({turn["speaker"] for turn in turns})
    identities=sorted({turn["speaker"] for turn in reference})
    if len(speakers)!=len(identities):
        return 0.0
    samples=[]
    for interval in speech:
        time=interval["start"]+step/2
        while time<interval["end"]:
            expected=next((t["speaker"] for t in reference if t["start"]<=time<t["end"]),None)
            predicted=next((t["speaker"] for t in turns if t["start"]<=time<t["end"]),None)
            if expected is not None:
                samples.append((expected,predicted))
            time+=step
    scores=[]
    for permutation in itertools.permutations(identities):
        mapping=dict(zip(speakers,permutation))
        scores.append(sum(mapping.get(predicted)==expected for expected,predicted in samples)/max(1,len(samples)))
    return max(scores,default=0)
