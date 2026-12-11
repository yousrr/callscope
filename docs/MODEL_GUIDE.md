# A simple guide to the AI models

## Training and inference

A neural network contains learned numbers called weights. During training, the original model builders show it many examples, calculate an error, and update the weights to reduce that error. Training can require a lot of data and compute.

Our app downloads already learned weights. During inference, it uses them to predict an answer for a new recording. We do not update those weights, and we do not send client recordings back as training data.

The project is useful even without new model training: audio handling, model integration, correct measurement definitions, evaluation, persistence, review, and a reliable user interface are separate engineering tasks.

## Whisper, step by step

1. **Samples:** the recording becomes a sequence of audio values.
2. **Features:** short overlapping pieces are converted to energy across frequency bands. The model uses a log-Mel spectrogram rather than a plain waveform chart.
3. **Encoder:** a neural network transforms those features into representations of the recording.
4. **Decoder:** another part predicts text tokens while using the encoder output and earlier tokens.
5. **Output:** the runtime converts tokens to text and estimates times for segments and words.

Attention helps a model relate parts of the input to each other. Encoder attention relates audio features. Decoder attention relates text tokens and lets the decoder use the encoded audio. You do not need to claim that the model understands a customer's intentions.

The model predicts tokens, which can be pieces of words, whole words, or special markers. Language and task markers help specify what output is wanted. We request transcription, so the goal is to keep the spoken language.

**Beam size 5** means the decoder considers several candidate text paths. More candidates can cost more time; they do not guarantee correct words. **Temperature**, language choices, context, and decoding implementation can also change a result.

Word timestamps are estimates. Our speaker alignment attaches a word to a predicted voice turn by time overlap. If either timestamp is wrong, the attached speaker can be wrong.

## Why faster-whisper?

Whisper describes the model family. faster-whisper is an implementation that runs the model with CTranslate2. CTranslate2 and PyTorch are different execution tools; they do not imply different speech tasks.

Our Whisper GPU setting is `int8_float16`. Reduced-precision storage and computation can reduce memory needs. They can also change outputs, so the chosen runtime and settings are recorded with every call.

Large V3 and Turbo are both multilingual. Turbo has fewer decoder layers and is designed for faster transcription. The best choice for a particular center must be decided by testing its recordings, rather than by the word "large" in a name.

## Why separate speech detection?

A transcript answers what words the model predicts. A transcript sentence may include a pause. Adding sentence durations would therefore not be a sound definition of speaking time.

Silero predicts speech activity. We convert those predictions into intervals and define the indicator from their union. Detection thresholds, minimum durations, and padding affect the result. This is why we record the settings and show the actual intervals.

The VAD model's score is not a percentage of overall call quality. The transcription model's log probability is not a calibrated percentage of correct words.

## Why speaker diarization is a separate task

Two people can say the same words. The model needs voice evidence, not just text, to group their turns.

pyannote uses neural models for segmentation and embeddings. An embedding is a compact numerical description of a voice segment. Statistical clustering groups similar embeddings into speaker labels. Community-1 also uses PLDA/VBx components to support this grouping.

Those labels are arbitrary within a call. Speaker 1 in one call does not automatically mean the same human as Speaker 1 in another call. The app does not build a voice-identity database or claim biometric identification.

Known speaker count helps constrain grouping. If you force two speakers when only one person speaks, that constraint can produce misleading groups. Use the expected count carefully and check playback.

## Language changes and microphone input

Automatic language detection is a prediction too. If a long decoding window includes multiple languages, the output can favor one language or omit another. Our app splits speech into short blocks around natural breaks and detects language for each block. This passed the included English/French switch example. Fast switching inside a single block and Darija remain unvalidated.

One shared microphone records a mixture of both voices and the room. The farther voice can be quiet; echo can blur sound boundaries; overlapping voices can hide words. Settings cannot fully recover information that the microphone failed to capture.

## RAM versus GPU memory

Main RAM holds Python objects, decoded waveforms, the browser, and temporary data. GPU memory holds model weights and computation buffers on the NVIDIA card. Having 16 GB main RAM does not mean the GPU has 16 GB VRAM.

This laptop has about 16 GB main RAM and 8 GB GPU memory. The app processes calls one at a time and releases model objects between stages. See VALIDATION.md for measured memory and processing time.

## What we can claim

We can describe the models, their configuration, the software tests, and measured results on named samples. We cannot turn one clean recording into a general accuracy guarantee. WER needs a reference transcript. Diarization evaluation needs voice-turn annotations and a stated overlap policy.

The synthetic speaker agreement reported in the validation file checks known voice identities within detected speech. It is a limited test, not a complete real-call diarization error rate.

Sources: [Whisper](https://github.com/openai/whisper), [Turbo model card](https://huggingface.co/openai/whisper-large-v3-turbo), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Silero](https://github.com/snakers4/silero-vad), [pyannote Community-1](https://huggingface.co/pyannote/speaker-diarization-community-1).
