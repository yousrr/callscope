# Third-party components

This application integrates pretrained models and libraries. It does not claim their training or authorship. Keep their license notices when distributing a packaged version. Check the exact locked versions and model conditions for any commercial delivery.

| Component | Purpose | License / source |
| --- | --- | --- |
| OpenAI Whisper | Pretrained speech recognition | MIT; https://github.com/openai/whisper |
| faster-whisper | Efficient Whisper execution | MIT; https://github.com/SYSTRAN/faster-whisper |
| CTranslate2 | Model inference engine | MIT; https://github.com/OpenNMT/CTranslate2 |
| Silero VAD | Speech activity detection bundled through faster-whisper | MIT; https://github.com/snakers4/silero-vad |
| pyannote.audio | Speaker pipeline code | MIT; https://github.com/pyannote/pyannote-audio |
| pyannote Community-1 | Speaker model weights | CC BY 4.0 and model access conditions; https://huggingface.co/pyannote/speaker-diarization-community-1 |
| PyTorch / torchaudio | Neural model execution | BSD-style; https://github.com/pytorch/pytorch |
| Streamlit | Local interface | Apache 2.0; https://github.com/streamlit/streamlit |
| Plotly.py | Charts | MIT; https://github.com/plotly/plotly.py |
| PyAV / FFmpeg libraries | Audio decoding | PyAV BSD; FFmpeg build license applies; https://github.com/PyAV-Org/PyAV |
| SoundFile | WAV reading/writing | BSD-style; https://github.com/bastibe/python-soundfile |

Community-1 credit: pyannote team. Its model card cites the segmentation, speaker embedding, and clustering research. No model weights are modified by this project; only local download paths are configured. Preserve the model card and LICENSE files downloaded with the weights.

The full Python environment is recorded in `requirements-lock.txt`. Its transitive packages also carry their own licenses. This notice is an attribution index, not a substitute for those license texts. The test conversation uses Windows synthetic voices and is a software test fixture, not a real customer recording or a training dataset.

Public evaluation clips come from Google FLEURS (Conneau et al., 2022), under CC BY 4.0: https://huggingface.co/datasets/google/fleurs . Their language, source filename, split, and reference text are recorded in the local test-results/audio/fleurs/references.json file. Only three short clips were downloaded; the dataset is not used for training or fine-tuning.
