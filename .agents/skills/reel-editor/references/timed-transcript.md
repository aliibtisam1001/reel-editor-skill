# Editing with a supplied timed transcript

Use this when the agent cannot listen to the video. The user supplies the spoken
words with start and end times, and the agent uses them to time captions, zooms,
and graphics.

The transcript is input for the agent to read. Optional `plan init` and
`audit --transcript` commands also parse it for declarative plan seeding and
caption timing checks; nothing here transcribes audio automatically. For the
optional local transcription command, see [SKILL.md](../SKILL.md).

## Example transcript

This example is fictional. It describes an imaginary 12-second video; do not
reuse its words or times in a real edit.

```text
start - end   phrase
 0.4 -  2.1   Three tips for growing tomatoes
 2.6 -  4.3   First, find a sunny spot
 4.3 -  6.5   Second, water them every morning
 7.0 -  9.2   Third, pick them when they're red
 9.6 - 11.5   Follow for more garden tips
```

Times are seconds from the start of the video file given to `prep`, where `0.0`
is the first frame. By default `prep` does not trim the video, so the same times
apply to the prepared footage. With `prep --cuts`, first
[retime the transcript](silence-cuts.md#retime). If the transcript was made from a longer or differently
cut version, correct its times first.

A gap between phrase timestamps means no words are annotated in that interval;
it does not by itself prove silence. Phrase times show when a whole phrase is
spoken, not when each word is.

For word-level timing, supply JSON instead:

```json
{"version": 1, "words": [
  {"text": "Three", "start": 0.4, "end": 0.7},
  {"text": "tips", "start": 0.7, "end": 1.1}
]}
```

Phrase lines ignore blank lines, `#` comments, and an optional header line.

## Plain-text SRT

Both `plan init` and `audit` accept `--transcript captions.srt`. Save the file
as UTF-8 (with or without a BOM), using LF or CRLF. Number each cue, use a
comma before the milliseconds and leave a blank line between cues.

Here is a fictional example for a six-second clip.

```srt
1
00:00:00,125 --> 00:00:03,500
Check the dial,
then wait.

2
00:00:04,050 --> 00:00:05,900
Café ready!
```

Each cue becomes one phrase. Line breaks within it become spaces. The first
cue above produces two beats, `Check the dial,` and `then wait.`. The split
time is estimated. The cue boundaries and the gap before the second cue come
from the file. Omit `--compact` on `plan init` to see
`transcript.estimated_inner_timings`. Use plain text without styling.

## Example prompt

Replace the paths and paste in the real transcript:

```text
Read "<skill_dir>/SKILL.md" and follow its references to edit my video:
"<absolute-path-to-my-video.mov>"

You may not be able to hear the audio, so use this timed transcript. Times are
in seconds from the start of that video file:

<paste the timed transcript here>

Check the transcript against the prepared duration before editing. Write
accurate captions from it, and add zooms and animations timed to the phrases.

Keep the work in "<absolute-path-to-a-new-work-directory>" and save the final
MP4 to "<absolute-path-to-a-new-output.mp4>".
```

The agent still authors the captions, zooms, and graphics. The transcript
supplies only the words and their timing.

## Check the transcript before editing

Run `prep` first, then read `duration` from `<work_dir>/prep.json`.
`plan init --transcript` and `audit --transcript` perform these checks
programmatically; when authoring HTML without a plan, the agent makes them
itself:

1. **Finite, non-negative times.** Every start and end is a finite number, and
   every start is `0` or later.
2. **Each phrase ends after it starts.**
3. **Phrases are in order and do not overlap.** Each one starts when the previous
   one ends, or later.
4. **Everything fits in the video.** The last end is no later than `duration`.

For example, these lines fail when `duration` is `12.0`:

| Line | Problem |
| --- | --- |
| `-0.5 - 1.2` | Starts before the video does |
| `4.0 - 3.0` | Ends before it starts |
| `2.6 - 4.3`, then `4.0 - 6.5` | The second phrase starts before the first ends |
| `9.6 - 12.8` | Ends after the video does |

If a check fails, show the user the line and ask for a correction. Do not guess
new times. Two people talking at once can be a real overlap, so ask about that
too. Passing these checks does not prove that the words or times match the
speech.

## Optional plan seeding and audit

With the declarative workflow ([edit-plan guide](edit-plan.md)):

```text
python "<skill_dir>/scripts/reel.py" plan init "<work_dir>" --transcript "<transcript_file>" --compact
python "<skill_dir>/scripts/reel.py" compile "<work_dir>" --compact
python "<skill_dir>/scripts/reel.py" audit "<work_dir>" --transcript "<transcript_file>" --compact
```

`plan init` groups words into balanced 1-4 word caption beats without inventing
accents. Phrase transcripts get proportional estimated inner timings (recorded
in the response); word-level JSON uses exact word timings. `audit` compares
caption wording and timings back to the transcript and reports stable finding
codes such as `caption_timing_mismatch` and `caption_transcript_mismatch`.
Review findings and correct the transcript or plan; passing timing checks still
does not prove audio sync or vocal emphasis.

## Use the times in the edit

- Split long phrases into caption beats of 1-4 words, keeping the supplied
  wording. Beat times inside a phrase are estimates unless the transcript has
  word-level times.
- Use the transcript times directly in the main timeline. Inside a chapter,
  subtract the chapter's start time, as described in
  [composition patterns](hyperframes-patterns.md).
- Choose zooms and reveals from the meaning: list items, names, numbers, topic
  changes, and the closing message.

When using `--framing auto` or `faces.json`, also check geometry findings:
keep captions off the protected face box during their full visible interval and
keep zooms at or below `safe_zoom_max` when a face is close to the frame edge.
See the [face-framing guide](face-framing.md).

## What the transcript cannot tell you

Text and times do not show which words the speaker stressed, or their tone.
Do not claim to have heard emphasis.

A transcript also says nothing about the picture. Still inspect the frame grid,
run `verify`, and review the contact sheets for face overlap, readability, and
framing. Check that icons and cards do not cover the captions; `verify` can pass
even when they do. Still frames cannot confirm audio sync, so if the agent could
not listen to the result, say so and ask the user to play the final MP4.
