# Reference DNA and Review Loop

High-quality builder reels need a reference system, not a fixed template.

A fixed template makes production faster, but it can also flatten the user's actual work into generic creator language. This plugin uses references as structured evidence: what stopped attention, what proof appeared, what voice emotion changed, what caption did, and what should not be copied.

## Reference DNA

Store reference analysis under:

```text
reference-dna/*.json
```

Each file should capture:

- first-frame promise
- hook and why it stops a viewer
- beat structure
- caption and cut rhythm
- voice energy
- transferable decisions
- what not to copy
- adaptation for a builder/developer channel

Create a new template with:

```bash
python3 -m reels_studio new-reference work/my-reel \
  --name "pain to proof example" \
  --archetype pain-to-proof \
  --platform instagram
```

The public repo includes synthetic examples in:

```text
examples/reference_dna/
```

These examples demonstrate the structure without preserving private saved posts, real captions, screenshots, voice, or media.

## Review Loop

Run:

```bash
python3 -m reels_studio review-plan work/my-reel
```

This writes:

```text
reviews/reel_review.json
```

The review checks:

| Criterion | What it protects |
| --- | --- |
| `hook` | The first two seconds are concrete enough |
| `flow` | The reel moves through tension, turn, and proof |
| `value` | The viewer knows why to care |
| `trend` | References exist but do not dominate |
| `proof` | The build is visible, not only narrated |
| `originality` | The adaptation does not become a copy |
| `voice_performance` | Emotion changes are intentional |
| `edit_feasibility` | Voice rows, captions, and timeline can align |
| `builder_identity_fit` | The viewer sees a person who builds |

The score is a readiness check, not a virality guarantee. A plan can pass technically and still need human review for taste, specificity, and timing.

## Practical Production Shape

Use this loop before recording:

```text
reference DNA -> rough line -> script -> voice plan -> storyboard -> review -> record stems -> GO -> render
```

This keeps CapCut, ElevenLabs, local voice cloning, or manual recording replaceable. The durable asset is the user's own builder narrative and the decision record around the edit.
