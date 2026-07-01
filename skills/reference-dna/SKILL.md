---
name: reference-dna
description: Analyze short-form video, reel, TikTok, YouTube Shorts, or saved social references into reusable builder-channel decisions. Use when the user asks to study references, borrow a video format without copying it, compare creator/developer/marketer reel patterns, plan thumbnail or first-frame structure, or create/update reference-dna JSON files for Codex VideoEdit projects.
---

# Reference DNA

## Overview

Turn references into decisions, not templates. The output should help a builder/dev channel adapt hook, proof, voice, caption, thumbnail, and edit rhythm while keeping originality and public-repo boundaries clear.

## Workflow

1. Capture source context
   - Record title, URL or local note, platform, creator if known, and observed date.
   - If the source is private, saved, or login-gated, summarize only the user's observed pattern. Do not copy full captions, scripts, audio, or screenshots into the public repo.

2. Classify the archetype
   - `pain-to-proof`: small frustration, build, demo, result.
   - `build-breakdown`: "I rebuilt/made this" with steps and implementation proof.
   - `app-worldbuilding`: a product reframes daily behavior into a more emotional world.
   - `lead-magnet`: strong promise that routes to comment/DM/download.
   - `roadmap-save`: dense list or framework made for saves.
   - `maker-process`: visible making, tactile progress, satisfying transformation.
   - `other`: only when none of the above fits.

3. Extract the first-frame contract
   - What is visible before the viewer understands the context?
   - What text, object, UI state, or proof makes the video worth pausing?
   - What promise would be misleading if copied directly?

4. Break down beats
   - Hook: the first 0-2 seconds.
   - Tension: what problem, curiosity gap, or contradiction keeps watching.
   - Turn: what changes or gets revealed.
   - Proof: screen recording, UI, terminal, metric, before/after, or working result.
   - Exit: save/share/follow/next-step, if present.

5. Translate to builder-channel use
   - Borrow decisions such as "show proof before explanation" or "whisper the reveal."
   - Do not borrow full scripts, creator identity, private audio, exact jokes, branded framing, or a distinctive template wholesale.
   - Prefer references that make the user's actual build more legible.

## CLI

Create a structured reference note inside a project:

```bash
python3 -m reels_studio new-reference <project> \
  --name "small pain to working proof" \
  --source "https://example.com/reel" \
  --platform instagram \
  --archetype pain-to-proof
```

Then fill:

- `first_frame.visual_promise`
- `hook.why_it_stops`
- `structure[]`
- `edit.caption_density`
- `transferable_decisions`
- `do_not_copy`
- `adaptation_for_builder_channel`

## Output Standard

A useful reference analysis should answer:

- Why does this stop a viewer?
- What exact proof makes it credible?
- What voice/emotion move does it use?
- What edit pattern is reusable?
- What would make the adaptation feel fake or copied?
- How does it map to a developer/builder reel?
