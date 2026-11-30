# Coherence Machine rehearsal · 2026-11-24

The revised cut played in Chrome at normal speed in **117.05 seconds**, from the first presented frame to the end event. The MP4 runs 117.02 seconds.

- [Rehearsed cut](coherence-machine-cut.mp4)
- Browser timing
- Uncoached viewer response

The live project’s `judge_replay.py` reproduced all 12 recorded model tool calls with fresh Relate and simulator operations. The browser captured the evidence through the project’s judge view. Each of the six shots carries its exact narration as a caption. The video uses a local synthetic voice. Chrome reported one dropped frame and observed all six shots.

| Shot | Playback elapsed time |
| --- | ---: |
| Maya and Ari’s open handoff | 0.00 s |
| Legal’s signed amendment and pulse | 15.90 s |
| Both Respond source records | 24.90 s |
| Operations approval and simulated receipt | 47.88 s |
| Product discovery | 69.88 s |
| Fresh Product readback | 95.88 s |
| End | 117.05 s |

## Viewer result

A fresh authenticated Codex CLI session ran GPT-6.2 Sol at `xhigh`. It received only the six captioned images in order and a neutral request to retell the demo and say what seemed unclear. It had no rubric, prior discussion, project context, or tool calls. The browser measured continuous playback. The model inspected the six shots together and could reread their captions.

| Recall target | First response |
| --- | --- |
| Maya’s fresh session and Ari’s open handoff | Recalled. |
| The note-to-component and rename-to-job links | Recalled both and named `notify-8`. Omitted the component name `north-critical`. |
| Separate Operations approval | Named Stan and distinguished Delivery’s proposal from his approval. |
| Independent simulated inbox receipt | Recalled a single notice at 24 simulated hours and a separate scheduler check. |
| Product discovery and authorized readback | Recalled two events, the duplicate, the pilot, pending review, and the connector check. Omitted the source teams and the verified handoff that the fresh session recovered alongside the proposal. |

The viewer asked about notices between the amendment’s effective day and its recorded day. It also asked whether fresh model calls would reach the same result. The cut shows neither an outcome for that interval nor a fresh model run.

## Execution evidence

- Viewer thread `01a21040-6b7f-7a93-9d1c-91ca6247ce41`. One completed turn, 27,417 input tokens and 636 output tokens including reasoning.
- Recorded walkthrough SHA-256 `59d881a49b6e1b521194ab6ac51a256c5fe7625ad45755991475940e5f02c1b0`.
- MP4 SHA-256 `9eb3b4e06232f7e2e9edc1c564b0d3e4a6d57bc3cc2e2cbbe042862d2b7a9604`.

The viewer prompt was:

> You are seeing this demo cut for the first time. The six attached images are its successive scenes in playback order, with the spoken narration captioned on screen. Use the images alone. Without looking up anything else, retell the demo in your own words as if telling a colleague what you just saw. Say what looked unclear or what you are uncertain about. Respond in at most 250 words.
