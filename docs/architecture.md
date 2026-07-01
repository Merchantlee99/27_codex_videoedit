# Architecture

Codex VideoEdit uses Codex for planning and local deterministic scripts for media assembly.

```mermaid
flowchart TD
  A["Rough builder notes"] --> B["Codex skill"]
  B --> R["reference-dna/*.json"]
  B --> C["brief.md"]
  B --> D["script/draft.md"]
  B --> E["voice/voice_plan.csv"]
  B --> F["edit/storyboard.md"]
  R --> Q["reels_studio review-plan"]
  F --> Q
  Q --> S["reviews/reel_review.json"]
  M["source.mp4"] --> TR["analysis/transcript.json"]
  M --> AU["analysis/audio_events.json"]
  M --> SC["analysis/scene_map.json"]
  TR --> PM["analysis/performance_map.json"]
  AU --> PM
  SC --> X["analysis/frame_index.json"]
  X --> V["analysis/visual_semantics.json"]
  R --> Y["edit/style_recipe.json"]
  TR --> Z["edit/cut_suggestions.json"]
  AU --> Z
  SC --> Z
  PM --> Z
  V --> Z
  Y --> Z
  Z --> O["edit/approved_cuts.json"]
  E --> G["reels_studio make-timeline"]
  G --> H["edit/timeline.json"]
  O --> AP["reels_studio apply-cuts"]
  H --> AP
  AP --> H2["edit/timeline.json with edit_decisions"]
  G --> I["edit/captions.ass"]
  H2 --> J["reels_studio render --dry-run"]
  I --> J
  J --> K["renders/ffmpeg_command.sh"]
  K --> L["local draft_reel.mp4"]
  L --> W["reviews/render_review.json"]
```

## Why This Shape

The important product decision is not the render command. It is the creative contract between:

- what the user actually built
- what failed or felt inconvenient
- what proof appears on screen
- what line is spoken
- what emotional delivery is used
- what caption carries the punchline
- when the timeline moves
- what reference decision is being borrowed
- what review issue must be fixed before recording

Those decisions are captured as files before render.

## Reference and Review Layer

References are stored as analysis, not copied assets:

```text
reference-dna/*.json
```

Each file records first-frame promise, hook, beat structure, edit rhythm, transferable decisions, and what not to copy. The review layer then produces:

```text
reviews/reel_review.json
```

This report scores hook, flow, value, trend fit, proof, originality, voice performance, edit feasibility, and builder identity fit. It is a planning gate, not a virality prediction.

## Render Layer

The first render layer is FFmpeg because it is local, scriptable, reproducible, and enough for:

- 9:16 scale/crop
- subtitle burn-in
- voice stem delay/mix
- background audio lowering
- H.264/AAC MP4 output

On macOS/Homebrew, `ffmpeg-full` is preferred because the regular `ffmpeg` formula may not include the `subtitles` filter required for ASS caption burn-in. The CLI automatically prefers `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg` and `/opt/homebrew/opt/ffmpeg-full/bin/ffprobe` when present.

Remotion or HyperFrames can be added later for kinetic typography and motion graphics, but they are not required for v1.

## Auto Edit Layer

The auto-edit layer is deliberately staged:

```text
analysis/*.json
-> edit/cut_suggestions.json
-> edit/approved_cuts.json
-> edit/timeline.json
```

No provider writes final timeline cuts directly. STT, audio analysis, scene detection, visual semantics, and reference recipes only produce evidence. The user-approved file is the boundary before timeline metadata changes.

Current provider shape:

- `transcribe --provider manual|external|faster-whisper`
- `analyze-audio` uses FFmpeg `silencedetect`
- `analyze-performance` uses transcript timing, pauses, and optional local RMS extraction
- `sample-frames` extracts or indexes representative frames
- `analyze-visuals --provider manual|external` creates visual semantics
- `approve-cuts` and `apply-cuts` keep timeline changes explicit
