---
name: builder-reels-studio
description: Use when planning, scripting, voice-directing, storyboarding, or assembling short-form reels from existing builder/dev work, screen recordings, MP4s, and voice stems. The workflow keeps private media local, plans until the user says GO, and only then prepares timeline/caption/render artifacts.
---

# Builder Reels Studio

This skill turns Codex into a preproduction room and local render coordinator for builder/dev reels.

Use it for:

- turning rough builder notes into a reel brief, script, voice plan, storyboard, and timeline
- analyzing reference videos by hook, emotional arc, cut density, caption rhythm, thumbnail intent, and what not to copy
- directing voice stems from the user's real voice, a consented voice clone, commercial TTS, open-source TTS, or CapCut Adam-style meme voice
- analyzing local source MP4/audio into transcript, audio events, scene maps, performance maps, visual semantics, style recipes, and approved cut decisions
- assembling local MP4 drafts only after the user explicitly says GO and provides local assets

Do not use it for:

- uploading private MP4s, voice recordings, or renders to a public repo
- copying a creator's full video, audio, character, or branded template
- claiming platform/legal safety without checking the source terms for the specific voice or asset
- sending private media to cloud STT or vision tools unless the user explicitly chooses that provider
- rendering before the user has approved the plan

## Core Operating Rule

Until the user says `GO`, stay in planning mode.

Planning mode may create or update:

- `brief.md`
- `raw-lines.md`
- `references.md`
- `reference-dna/*.json`
- `script/draft.md`
- `voice/voice_plan.csv`
- `edit/storyboard.md`
- `analysis/transcript.json`
- `analysis/audio_events.json`
- `analysis/scene_map.json`
- `analysis/performance_map.json`
- `analysis/frame_index.json`
- `analysis/visual_semantics.json`
- `edit/style_recipe.json`
- `edit/cut_suggestions.json`
- `edit/approved_cuts.json`
- `edit/timeline.json`
- `edit/captions.ass`
- `edit/thumbnail_plan.md`
- `reviews/reel_review.json`

After `GO`, require:

- source video path
- voice stem files
- approved voice plan
- approved timeline

Only then prepare or run local rendering.

## Public Repo Boundary

This plugin is meant to be a public portfolio artifact, not a media warehouse.

Never commit:

- real source MP4s
- personal voice recordings
- generated voice clone files
- final renders
- platform tokens, API keys, or paid TTS credentials

The public repo should include schemas, scripts, examples, docs, and tests. Real media should live in ignored local project folders.

## Workflow

1. Intake
   - Capture what the user made, what failed, what changed, and what proof can be shown.
   - Keep builder/developer framing: problem, system, evidence, and tradeoff.

2. Reference DNA
   - Use the `reference-dna` skill when the task is reference analysis.
   - Break references into reusable decisions instead of copying the whole template.
   - Extract hook, first frame, emotional pivot, visual proof, caption rhythm, voice performance, cut density, thumbnail promise, and risks.

3. Script Room
   - Preserve the user's rough line as source material.
   - Offer alternate takes with emotional intent, not generic polished marketing copy.
   - Keep the reel focused on a real build, failure, fix, or proof point.

4. Voice Director
   - Produce `voice/voice_plan.csv`.
   - Each row should include `id`, `text`, `speaker`, `backend`, `emotion`, `delivery`, `target_sec`, `filename`, and `notes`.
   - Prefer the user's own voice for the main channel identity when available.

5. Edit Director
   - Produce a storyboard and timeline.
   - Show the result early, then explain the problem.
   - Use source video, terminal, UI, logs, screenshots, or before/after evidence as visual proof.

6. Source Analysis
   - Use `transcribe` to create or import `analysis/transcript.json`.
   - Use `transcribe --provider faster-whisper` only when the local dependency is installed.
   - Use `analyze-audio` to detect pauses and speech-rate hints.
   - Use `analyze-scenes` to detect source MP4 scene boundaries.
   - Use `analyze-performance` to convert speech rate, pauses, and optional RMS into edit tags.
   - Use `sample-frames` and `analyze-visuals` to create proof/privacy visual semantics.
   - Use `build-style-recipe` to turn reference DNA into edit rules for this reel.
   - Use `suggest-cuts` to create `edit/cut_suggestions.json`.
   - Use `approve-cuts` and `apply-cuts` only after the user approves the story and proof.
   - Treat all cut suggestions as proposals until they appear in `edit/approved_cuts.json`.

7. GO Gate
   - Do not render until the user says `GO`.
   - Use the `reel-review` skill before recording or rendering when the plan is still uncertain.
   - If auto-edit suggestions are used, ensure `edit/approved_cuts.json` exists before timeline metadata changes.
   - Validate that required media files exist locally.
   - Generate `edit/captions.ass` and `edit/timeline.json` before rendering.

8. Assembly
   - Use local FFmpeg for v1 rendering.
   - Generate a dry-run FFmpeg command first.
   - Run rendering only when the user asks for execution.
   - Run `review-render` after a draft render or with `--metadata-only` for a pre-render sanity check.

## Preferred Toolchain

- Voice capture: iPhone Voice Memos, local mic recording, ElevenLabs, OpenAI TTS, open-source voice clone, or CapCut TTS
- Timeline/captions: plugin scripts in this repo
- Rendering: FFmpeg and ffprobe
- Advanced future layer: Remotion or HyperFrames for kinetic captions and motion graphics

## Review Criteria

Before calling a plan ready, check:

- Is the first two seconds specific enough to stop a viewer?
- Does the video show actual work or proof, not only narration?
- Does the voice emotion change for a reason?
- Are captions carrying punchlines and clarity, not just transcripts?
- Is the user's builder identity clearer after watching?
- Are private media and voice assets kept local?
