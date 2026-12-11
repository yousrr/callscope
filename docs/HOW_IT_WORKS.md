# How the project works

## One fixed pipeline

```mermaid
flowchart LR
    A[Record or import] --> B[Save original audio]
    B --> C[Prepare mono 16 kHz WAV]
    C --> D[Silero speech intervals]
    D --> E[Whisper words and times]
    E --> F[Release transcription model]
    F --> G[pyannote speaker turns]
    G --> H[Calculate indicators]
    H --> I[Save original result in SQLite]
    I --> J[Review and export]
```

The app does not choose tasks autonomously. Each step has a known input and output. No agentic AI or text-generation API is used.

## Audio preparation

PyAV decodes the first audio track in small pieces. It resamples to 16,000 samples per second and averages into one channel. SoundFile writes a PCM16 WAV analysis copy. The original uploaded/recorded file is retained.

The current pipeline treats the file as a shared recording. It does not assume that two channels equal two people. Channel-based call-center imports can be added when actual sample files show how channels are stored.

The peak and fraction of samples near the recording limit are simple checks for very quiet or clipped audio. They are not complete audio-quality scores.

## Speech detection

Silero VAD runs on the CPU through faster-whisper's bundled ONNX implementation. We use 5-minute pieces with 1 second of overlap to reduce artificial boundary cuts, then merge the intervals.

Settings: probability threshold 0.5, minimum speech 150 ms, minimum non-speech 200 ms, edge padding 30 ms. These choices smooth the prediction. They must be evaluated on real call recordings.

Speech seconds = duration of the union of speech intervals.

No-speech seconds = recording duration minus speech seconds.

Speech percentage = 100 times speech seconds divided by recording duration.

The detector is an estimate. Music, breathing, distant speech, and noise can affect it. No speech detected does not mean zero sound energy.

## Transcription

faster-whisper executes Whisper Large V3 or Turbo using CTranslate2. The NVIDIA path uses `int8_float16`; CPU uses `int8`. We do not fine-tune or train a model.

Whisper is a Transformer encoder-decoder model. Audio features enter the encoder; the decoder predicts text tokens. The runtime returns segment and word times. We retain average log probability and no-speech probability in the original result, but do not turn these into a claimed percentage of transcript correctness.

We transcribe in the spoken language rather than request translation. In automatic mode, multilingual decoding is enabled. English, French, and Arabic can be selected explicitly. Darija and code switching still need evaluation.

Transcription groups nearby speech intervals into blocks of at most 20 seconds, preserving natural breaks. It reads a small amount of context at each edge. In automatic mode, language is detected for each block. This reduces the risk that one language hides another in a shared decoding window. Word centers and the midpoint between blocks decide which block owns edge words, reducing duplicates. Very rapid language switching inside a block remains difficult.

Duration indicators always use the Silero measurement mask; they do not use sentence lengths from the transcript.

No detected speech means no transcription attempt, reducing silence hallucinations. Previous-text conditioning is disabled to reduce repeated-text loops on long recordings. Neither setting eliminates all errors.

## Speaker turns and word matching

pyannote Community-1 uses neural segmentation, speaker embeddings, and clustering to estimate voice turns. A known speaker count can be provided; automatic mode allows one to six voices. This version does not identify enrolled people.

The full call is passed to one diarization pipeline, preserving a common set of speaker labels across it. We do not independently rename people in 5-minute pieces. The model sees an in-memory waveform, so it does not need TorchCodec's optional file decoder.

Regular turns can overlap. Exclusive turns provide one speaker at a time for word alignment. Each word is assigned to the exclusive turn with the largest time overlap; unmatched words get UNKNOWN. Adjacent words with the same predicted speaker are grouped for the transcript.

For each speaker, we merge its intervals and intersect them with the measured Silero speech intervals. Speaker time therefore uses the same speech definition as the global indicator. Remaining speech is reported as unassigned. Overlap is the time when at least two speaker intervals are active, counted once even if more than two voices overlap.

Role names are assigned by the reviewer. A model label does not reveal whether a voice is the agent or customer. Boundary correction is outside this version; users can correct text, role names, and notes.

## Pauses

An internal pause is a no-speech interval between two speech regions whose duration is at least the selected pause threshold. The default is 1 second.

Leading and trailing gaps are separate. With no speech, the whole file is a no-speech interval and there are no internal conversational pauses. Average and longest pause are zero when no internal pause qualifies.

## Background processing and persistence

The interface saves a call and starts `worker.py` without opening a terminal window. The worker takes an exclusive local file lock before using models. SQLite stores stage, progress, and process ID. The interface polls progress without blocking navigation and detects a worker that has stopped.

The final machine result is saved in one database transaction. Human review is stored separately. Export files are generated from the saved result and review. A changed transcript cannot silently recalculate duration.

The current simple schema stores the detailed result as JSON in a calls table. This keeps the local architecture understandable. Heavy organization-wide analytics would need a different storage and job design.

## Offline behavior and memory

Downloads are a separate setup command. Analysis uses local paths and Hugging Face offline flags. Optional Hugging Face, pyannote, and Streamlit usage reporting is disabled. See the validation report for the explicit external-network-blocked test.

GPU stages are sequential. Transcription reads short blocks, and model objects are released between steps. The speaker pipeline still loads the mono waveform into main memory. Pyannote clustering also scales with call length. We report tested file lengths and do not claim unlimited capacity.

English/French interface translation changes labels and human-readable reports. It does not translate the transcript. Some browser/Streamlit built-in widget messages may follow the library or browser language.
