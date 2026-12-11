# Client demonstration

## Before the meeting

Start the app and check that all models are Ready in Settings. Close GPU-heavy games or other model apps. Plug in the laptop. Check disk space and have a separate backup recording.

Use a short microphone test. Put the laptop where both people sound clear. Listen to the test before beginning. A quiet room improves the input; changing settings cannot recover words the microphone did not capture.

## A natural demonstration

1. Explain the purpose and ask for agreement to record and analyze.
2. Record a one- to two-minute conversation. For example, discuss a sample invoice question without using real customer details. Include a brief natural pause.
3. Stop recording. Play a short part to check the audio.
4. Enter a title, confirm the date, choose two speakers, and start analysis.
5. Explain that the models run locally and the page remains usable while the worker runs.
6. Show the transcript, overall speech duration, and pause threshold.
7. Play a timeline point or transcript line to compare the result with the recording.
8. Open Review. Listen and assign Agent and Customer. Fix a word if needed and save.
9. Explain overlap: both speakers can talk during the same second, so their totals can exceed overall speech time.
10. Return to the daily journal, reopen the call, and download a printable report.

Do not claim the result is perfect. Show a mistake openly if one occurs. A review workflow is part of the product.

## Explain it in simple English

"This app uses three pretrained deep-learning components. One finds speech, one writes words, and one groups voice turns. My code connects them, calculates descriptive indicators, saves calls, and builds the review and reporting interface. The system does not judge employee performance."

## Questions a client may ask

**Did you train the models?** No. These are pretrained models. I built the integration, measurements, local journal, interface, evaluation, and reporting.

**Is the audio sent to an API?** The downloaded-model workflow runs locally. Downloads need internet during setup. We verify analysis with external network requests blocked.

**Does it know which person is the customer?** No. It groups voices. A reviewer assigns the roles.

**Can it handle an hour?** The long-file tests and their limits are stated in the validation report. Real long-call speech and diarization need their own benchmark before a capacity promise.

**Is it free to run?** There is no per-minute API fee. The client still provides the computer, electricity, storage, and support. Third-party license notices and access conditions still apply.

**Can it be used across a whole center?** This delivery is a single-computer pilot. A production agreement needs representative accuracy tests, access rules, retention rules, operational capacity, support, and a deployment design for the client's workflow.

## A reasonable pilot agreement

Agree on a sample set with the client: English/French calls, short/long calls, noisy examples, and overlaps. Manually check the references and document accuracy, memory, processing time, and failure handling. Decide on acceptable results together before selling an operational service.
