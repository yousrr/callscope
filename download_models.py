"""Download free models once. Audio files are never uploaded by this script."""

import argparse
import os
from pathlib import Path

from core.config import MODELS, SPEAKER_MODEL, local_model, prepare_folders


def download(whisper="turbo"):
    from faster_whisper.utils import download_model
    from huggingface_hub import snapshot_download
    import yaml

    prepare_folders()
    print(f"Downloading Whisper {whisper}. This may take several minutes.", flush=True)
    download_model(whisper, output_dir=str(local_model(whisper)))
    print("Downloading the speaker model.", flush=True)
    folder = MODELS / "speakers"
    token = os.environ.get("HF_TOKEN")
    if not token:
        raise RuntimeError("Add HF_TOKEN to the local .env file first.")
    snapshot_download(SPEAKER_MODEL, local_dir=folder, token=token)
    config_file = folder / "config.yaml"
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))

    def localize(value):
        if isinstance(value, dict):
            return {key: localize(item) for key, item in value.items()}
        if isinstance(value, list):
            return [localize(item) for item in value]
        if isinstance(value, str) and value.startswith("pyannote/"):
            if value == SPEAKER_MODEL:
                return str(folder.resolve())
            target = MODELS / "components" / value.replace("/", "--")
            snapshot_download(value, local_dir=target, token=token)
            return str(target.resolve())
        return value

    # A local config removes the need to contact Hugging Face during analysis.
    local = localize(config)
    config_file.write_text(yaml.safe_dump(local, sort_keys=False), encoding="utf-8")
    print("Models downloaded. Call analysis can now run offline.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--whisper", choices=["large-v3", "turbo"], default="turbo")
    args = parser.parse_args()
    try:
        download(args.whisper)
    except Exception as error:
        # Hugging Face errors can contain request details; do not print them.
        print(f"Download did not finish ({type(error).__name__}). Check internet, free disk space, "
              "HF_TOKEN, and access to the Community-1 model.", flush=True)
        raise SystemExit(1)
