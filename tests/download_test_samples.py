"""Download three public evaluation clips, not training data."""

import json
import csv
import io
import tarfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
folder = ROOT / "test-results/audio/fleurs"
folder.mkdir(parents=True,exist_ok=True)
references = []
for language in ("en_us","fr_fr","ar_eg"):
    base=f"https://huggingface.co/datasets/google/fleurs/resolve/main/data/{language}"
    metadata=requests.get(base+"/test.tsv",timeout=60)
    metadata.raise_for_status()
    metadata.encoding="utf-8"
    rows=list(csv.reader(io.StringIO(metadata.text),delimiter="\t"))
    # Read only the first audio member, then close the response. No full corpus download.
    with requests.get(base+"/audio/test.tar.gz",stream=True,timeout=90) as response:
        response.raise_for_status()
        with tarfile.open(fileobj=response.raw,mode="r|gz") as archive:
            member=next(item for item in archive if item.isfile() and item.name.endswith(".wav"))
            content=archive.extractfile(member).read()
            filename=Path(member.name).name
    row=next(item for item in rows if item[1]==filename)
    path = folder / f"{language}.wav"
    path.write_bytes(content)
    text=row[3]
    references.append({"config":language,"file":str(path.relative_to(ROOT)),
                       "reference":text,"dataset":"google/fleurs","split":"test","filename":filename,
                       "license":"CC BY 4.0","source":"https://huggingface.co/datasets/google/fleurs"})
    print(f"Downloaded public {language} evaluation clip ({len(content)} bytes).",flush=True)
(folder/"references.json").write_text(json.dumps(references,ensure_ascii=False,indent=2),encoding="utf-8")
