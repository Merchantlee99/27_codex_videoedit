# Workflow

## 1. Planning Mode

Planning mode starts with rough notes. The user and Codex work on:

- `brief.md`
- `raw-lines.md`
- `references.md`
- `reference-dna/*.json`
- `script/draft.md`
- `voice/voice_plan.csv`
- `edit/storyboard.md`
- `edit/thumbnail_plan.md`
- `reviews/reel_review.json`

No render should happen in this state.

## 2. Reference DNA

Create one structured analysis per useful reference:

```bash
python3 -m reels_studio new-reference <project> \
  --name "reference name" \
  --archetype pain-to-proof
```

Fill the JSON by extracting decisions:

- first-frame promise
- hook and why it stops attention
- beat structure
- visual proof
- caption rhythm
- voice energy
- what not to copy
- how to adapt it to this builder channel

## 3. Review Before Recording

Run:

```bash
python3 -m reels_studio review-plan <project>
```

This writes:

```text
reviews/reel_review.json
```

Treat low scores as pre-recording fixes. A weak hook, missing proof, or flat voice plan should be corrected before generating or recording voice stems.

## 4. Source Analysis

When a real source MP4 or voice file exists locally, generate analysis artifacts before final timeline work:

```bash
python3 -m reels_studio transcribe <project> --input assets/source-video/source.mp4
python3 -m reels_studio analyze-audio <project> --input assets/source-video/source.mp4
python3 -m reels_studio analyze-scenes <project> --input assets/source-video/source.mp4
python3 -m reels_studio analyze-performance <project> --input assets/source-video/source.mp4
python3 -m reels_studio sample-frames <project> --input assets/source-video/source.mp4
python3 -m reels_studio analyze-visuals <project> --provider manual
python3 -m reels_studio build-style-recipe <project>
python3 -m reels_studio suggest-cuts <project>
python3 -m reels_studio approve-cuts <project> --min-score 0.65
```

This writes:

```text
analysis/transcript.json
analysis/audio_events.json
analysis/scene_map.json
analysis/performance_map.json
analysis/frame_index.json
analysis/visual_semantics.json
edit/style_recipe.json
edit/cut_suggestions.json
edit/approved_cuts.json
```

`transcribe` defaults to a manual local template. Use `--provider faster-whisper` only when faster-whisper is installed locally. Use `--provider external --command ...` only when the user intentionally connects WhisperX, OpenAI Speech-to-Text, or another STT tool. Do not send private media to a cloud transcription service by default.

Cut suggestions are proposals. Review them against the script, reference DNA, and actual proof before rendering. Only `approved_cuts.json` is allowed to update timeline metadata.

## 5. Voice Stem Creation

The voice backend is replaceable.

Recommended early path:

1. Record each line with iPhone Voice Memos or a local mic.
2. Export the files.
3. Rename them to match `voice/voice_plan.csv`.
4. Put them under `voice/stems/`.

Each line should be its own stem because timing and emotion are easier to adjust.

## 6. GO Gate

The user says `GO` only after:

- the script is approved
- the voice plan is approved
- the review report has no concept-level blockers
- cut suggestions have been reviewed when source analysis exists
- approved cuts have been applied when auto-edit suggestions are used
- source video exists locally
- voice stems exist locally

Then run:

```bash
python3 -m reels_studio make-timeline <project>
python3 -m reels_studio apply-cuts <project>
python3 -m reels_studio validate <project>
python3 -m reels_studio render <project> --dry-run
python3 -m reels_studio review-render <project> --metadata-only
```

## 7. Render

The dry-run render writes:

```text
renders/ffmpeg_command.sh
```

Review it before running. This keeps the boundary clear: Codex can prepare a command, and the user can decide when to execute final media rendering.

After rendering a real MP4, run:

```bash
python3 -m reels_studio review-render <project>
```

This writes:

```text
reviews/render_review.json
```

Use it as a sanity check for hook delay, proof visibility, long pauses, and approved cut usage. It is not a virality score.

## FFmpeg Requirement

Run:

```bash
python3 -m reels_studio ffmpeg-check
```

For subtitle burn-in, the selected FFmpeg build must include the `subtitles` filter. On macOS/Homebrew, install:

```bash
brew install ffmpeg-full
```
