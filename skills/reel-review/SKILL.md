---
name: reel-review
description: Review builder/dev reel plans before recording, voice generation, or rendering. Use when the user asks whether a reel script, reference adaptation, voice plan, storyboard, thumbnail, or timeline is strong enough, or when Codex VideoEdit should score hook, flow, value, trend fit, proof, originality, voice performance, edit feasibility, and builder identity fit.
---

# Reel Review

## Overview

Use this as the quality gate before the user records voice stems or says `GO`. The goal is not to predict virality; it is to catch weak hook, missing proof, flat voice direction, copied reference structure, and render-plan gaps early.

## Review Loop

1. Read the plan
   - `brief.md`
   - `raw-lines.md`
   - `script/draft.md`
   - `voice/voice_plan.csv`
   - `edit/storyboard.md`
   - `edit/thumbnail_plan.md`
   - `reference-dna/*.json`
   - `edit/timeline.json`, if already generated

2. Score the plan
   - `hook`: first two seconds and first-frame promise.
   - `flow`: beat order and whether every beat changes the viewer's understanding.
   - `value`: concrete payoff for the viewer.
   - `trend`: reference awareness without lazy copying.
   - `proof`: actual build evidence, UI, terminal, metric, before/after, or demo.
   - `originality`: enough distance from the reference.
   - `voice_performance`: intentional emotion and delivery changes.
   - `edit_feasibility`: source video, voice rows, timeline, and captions can align.
   - `builder_identity_fit`: the reel makes the user look like someone who builds.

3. Decide the next move
   - If hook/proof/builder fit is weak, revise concept before editing.
   - If voice performance is weak, revise `voice_plan.csv` before recording.
   - If edit feasibility is weak, fix timeline and asset readiness before render.
   - If only polish gaps remain, proceed to recording or dry-run render.

## CLI

Generate a deterministic readiness report:

```bash
python3 -m reels_studio review-plan <project>
```

The report is written to:

```text
reviews/reel_review.json
```

Treat the CLI score as a first pass. For real creative review, Codex should still inspect the actual text, reference DNA, and intended source footage.

## Human Review Standard

Before calling a plan ready, answer:

- Can the first frame be understood without explanation?
- Does the viewer see proof before the creator over-explains?
- Does every voice emotion have a reason?
- Are captions doing compression and emphasis, not just transcription?
- Would this still feel like the user's work if the trend disappears?
- Is there a clear boundary between reference-inspired and copied?
- Are private media and voice assets still local?

Do not approve rendering just because the timeline is technically valid. A technically valid reel can still be strategically weak.
