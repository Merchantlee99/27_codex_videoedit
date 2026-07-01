# Codex VideoEdit Agent Notes

This repository is a public Codex plugin portfolio artifact. Keep code, docs, schemas, and synthetic examples public-safe.

Do not commit:

- real source videos
- personal voice recordings
- cloned voice outputs
- final renders
- API keys, tokens, or paid TTS credentials

Default workflow:

1. Stay in planning mode until the user says `GO`.
2. Preserve the user's raw line before rewriting it.
3. Keep builder/developer framing: what was made, what failed, what changed, and what proof appears on screen.
4. Use `voice/voice_plan.csv` as the contract between script planning and recording.
5. Use `edit/timeline.json` and `edit/captions.ass` as the contract between planning and local rendering.
6. Generate a dry-run FFmpeg command before running a render.

Verification:

```bash
python3 -m unittest discover -s tests
python3 -m reels_studio init /tmp/reel-demo --title Demo --force
python3 -m reels_studio new-reference /tmp/reel-demo --name "Demo reference" --archetype pain-to-proof --force
python3 -m reels_studio make-timeline /tmp/reel-demo
python3 -m reels_studio review-plan /tmp/reel-demo
python3 -m reels_studio validate /tmp/reel-demo
```
