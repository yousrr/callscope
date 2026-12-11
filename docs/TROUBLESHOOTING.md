# Troubleshooting

## The app does not start

Run `start.bat` from the project folder and read the terminal message. If the environment is missing, run `setup.ps1`. If port 8501 is occupied, close the earlier app or run with `--server.port 8502`.

Do not remove `.cache/python`: the isolated environment uses the Python runtime installed there. `.cache/uv` contains package downloads; it is separate from that runtime.

## The microphone does not work

Open the local URL in a normal browser and allow microphone access. Check the Windows input device and test playback. Browser recording has practical memory and device limits. For a long call, use a dedicated recorder and import the file. The app does not record system audio from a remote caller automatically.

## A model is missing

Run the appropriate `download_models.py` command from the project folder. Check free disk space. The speaker download requires a valid Read token in `.env` and accepted Community-1 conditions under the same Hugging Face account.

If you move this project, rerun the download command to refresh any local model paths. Do not paste tokens into bug reports, screenshots, or chat.

## GPU or memory error

Close other GPU-heavy apps. Try Turbo. Retry a failed call in CPU mode. The app releases models between stages, but long audio and clustering still require main RAM. Windows, the browser, and other apps also use memory.

The tested CUDA build is torch/torchaudio 2.9.1+cu128. A compatible driver and runtime are needed. Do not replace only one of the paired packages.

## TorchCodec warning

Some Windows installations cannot load TorchCodec's optional FFmpeg decoder. This pipeline decodes audio with PyAV, then passes a preloaded waveform to pyannote, which is the documented alternative. A warning about that unused decoder is not by itself a failed analysis. Actual pipeline failures appear as failed calls.

## Incorrect text, language, or speakers

Listen to the source. Try selecting the main language explicitly or compare the other model. Check whether both voices are audible. Names, numbers, Darija, language switches, noise, and overlaps can be difficult.

Changing roles renames a voice group; it does not fix an incorrect voice boundary. Text edits do not change measured times. Keep the original result for comparison.

## Analysis stops after the browser closes

The background process normally continues if only the browser tab closes. Suspending Windows, shutting down, or terminating Python can stop it. Reopen the journal and retry the saved recording. Never delete an active call's files manually.

## Backup and restore

Use Settings to download a consistent SQLite backup. Also copy `data/calls/` for audio. For the simplest full backup, wait for all jobs to finish, close the app, and copy the entire `data/` folder. Keep your token outside shared backups.

To restore, close the app, preserve the existing data folder, and replace it with the complete backed-up folder. Do not mix a database from one backup with unrelated call folders.
