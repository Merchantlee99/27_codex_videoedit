# Codex VideoEdit

내가 만든 것과 시행착오를 릴스로 풀기 위한 Codex 플러그인입니다.

처음에는 그냥 영상 편집 자동화처럼 생각할 수도 있습니다. 그런데 실제로 해보면 병목은 MP4를 자르는 명령어가 아닙니다. 어떤 문제를 먼저 보여줄지, 어떤 대사를 어떤 감정으로 읽을지, 어디서 화면 증거를 보여줄지, 어떤 레퍼런스는 가져오고 어떤 건 버릴지 정하는 게 더 어렵습니다.

그래서 이 레포는 완성형 영상 편집기가 아닙니다. Codex를 릴스 각본실, 레퍼런스 분석가, 보이스 디렉터, 편집감독처럼 쓰기 위한 구조입니다. 사용자가 `GO`라고 하기 전까지는 계속 기획만 하고, `GO` 이후에만 로컬에 있는 원본 MP4와 보이스 stem을 FFmpeg로 조립합니다.

공개 레포로 남기는 이유도 분명합니다. 개인 영상이나 목소리 파일을 올리려는 게 아니라, Codex plugin을 실제 창작/개발 워크플로우에 붙인 사례를 포트폴리오로 보여주기 위해서입니다. 실제 영상, 녹음 파일, 렌더 결과물은 git에 올리지 않습니다.

## 왜 만들었나

개발자나 빌더가 릴스를 만들 때 막히는 지점은 편집 툴 하나로 끝나지 않습니다.

| 문제 | 실제로 생기는 일 | 이 레포에서 잡는 방식 |
| --- | --- | --- |
| 메시지 | 내가 만든 것 설명이 길어짐 | 첫 2초에 보여줄 문제와 증거부터 정리 |
| 감정 | 모든 대사가 같은 톤으로 들림 | `voice_plan.csv`로 감정과 속도 분리 |
| 증거 | 말은 많은데 화면 proof가 약함 | UI, 로그, before/after, 결과 화면을 storyboard에 고정 |
| 레퍼런스 | 유행 포맷을 그대로 따라 하게 됨 | reference DNA로 구조만 가져오고 복사는 막음 |
| 도구 종속 | CapCut/Adam 같은 특정 보이스에 묶임 | 직접 녹음, TTS, 보이스 클론을 모두 stem으로 취급 |
| 공개 repo | 예시를 보여주려다 개인 파일이 섞임 | code/docs/schema/example만 공개하고 media는 제외 |

이 프로젝트의 목표는 간단합니다.

> Codex와 같이 릴스 시나리오, 대본, 목소리 감정, 컷 흐름을 설계하고, 승인된 뒤에만 로컬 렌더링으로 넘긴다.

```mermaid
flowchart TD
  A["내가 만든 것 / 막힌 지점 / 하고 싶은 말"] --> B["Codex VideoEdit"]
  B --> C["reference-dna/*.json"]
  B --> D["brief.md"]
  B --> E["script/draft.md"]
  B --> F["voice/voice_plan.csv"]
  B --> G["edit/storyboard.md"]
  G --> H["reviews/reel_review.json"]
  H --> I{"GO?"}
  I -->|"아직"| B
  I -->|"진행"| J["로컬 MP4 + voice stems"]
  J --> K["timeline.json + captions.ass"]
  K --> L["FFmpeg draft render"]
```

## 만든 것

`codex-videoedit`은 Codex plugin 형태로 만든 로컬 우선 릴스 제작 하네스입니다.

| 구성 | 위치 | 역할 |
| --- | --- | --- |
| Plugin manifest | `.codex-plugin/plugin.json` | Codex가 plugin으로 읽는 메타데이터 |
| Builder Reels Studio | `skills/builder-reels-studio/` | 전체 제작 흐름과 `GO` gate |
| Reference DNA | `skills/reference-dna/` | 레퍼런스를 훅, proof, 자막, 목소리, 컷 리듬으로 분해 |
| Reel Review | `skills/reel-review/` | 녹음/렌더 전에 기획 품질을 점검 |
| CLI | `reels_studio/` | 프로젝트 초기화, 레퍼런스 템플릿, 리뷰 리포트, STT 계약, 오디오/장면/성능/visual 분석, 컷 승인, timeline, caption, render command 생성 |
| Schemas | `schemas/` | voice plan, timeline, transcript, audio events, scene map, performance map, visual semantics, approved cuts, render review 구조 |
| Docs | `docs/` | 아키텍처, 작업 흐름, 자동 편집 확장 설계 |
| Examples | `examples/` | 공개 가능한 synthetic 예시. 실제 media 없음 |

v1에서 중요한 건 자동 편집 마법이 아닙니다. 레퍼런스를 분석하고, 대사를 잡고, 목소리 감정을 나누고, 컷 흐름을 검수한 뒤에 렌더링으로 넘기는 구조입니다.

## 제작 흐름

실제 작업은 이 순서로 갑니다.

```text
reference DNA
-> rough line
-> script
-> voice plan
-> storyboard
-> review
-> record stems
-> GO
-> render
```

각 단계는 파일로 남습니다.

| 파일 | 의미 |
| --- | --- |
| `brief.md` | 이 릴스에서 말하려는 핵심 |
| `raw-lines.md` | 아직 다듬지 않은 내 말 |
| `reference-dna/*.json` | 참고한 릴스에서 가져올 구조와 버릴 것 |
| `script/draft.md` | 실제 대본 흐름 |
| `voice/voice_plan.csv` | 대사별 목소리, 감정, 속도, stem 파일명 |
| `analysis/transcript.json` | STT 또는 수동 입력으로 만든 대사 구간 |
| `analysis/audio_events.json` | 무음, 말 빠르기, 오디오 기반 컷 후보 |
| `analysis/scene_map.json` | 원본 MP4의 장면 경계 |
| `analysis/performance_map.json` | RMS, 말 속도, pause, edit tag |
| `analysis/frame_index.json` | vision 분석용 대표 프레임 목록 |
| `analysis/visual_semantics.json` | proof, privacy risk, 화면 의미 분석 |
| `edit/cut_suggestions.json` | transcript/audio/scene을 합친 컷 후보 |
| `edit/style_recipe.json` | reference DNA에서 뽑은 편집 룰 |
| `edit/approved_cuts.json` | 사람이 승인한 컷 |
| `edit/storyboard.md` | 시간대별 화면, 자막, 목소리, 편집 의도 |
| `edit/timeline.json` | 렌더링에 쓰는 timeline |
| `edit/captions.ass` | 릴스용 burn-in 자막 |
| `reviews/reel_review.json` | 녹음/렌더 전 품질 점검 결과 |
| `reviews/render_review.json` | 렌더 이후 hook/proof/dead-air 점검 |

## 레퍼런스는 이렇게 쓴다

레퍼런스를 그대로 베끼면 금방 티가 납니다. 특히 개발자/빌더 채널은 더 그렇습니다. 화면 proof가 없거나 내 작업이 안 보이면 그냥 정보성 릴스처럼 보입니다.

그래서 이 플러그인은 레퍼런스를 이런 식으로 쪼갭니다.

| 항목 | 보는 것 |
| --- | --- |
| 첫 프레임 | 멈춰 볼 이유가 보이는가 |
| 훅 | 문제나 반전이 2초 안에 잡히는가 |
| proof | 실제 화면, 결과, 로그, before/after가 있는가 |
| 자막 | 대사를 받아쓰는지, 의미를 압축하는지 |
| 목소리 | 어디서 빨라지고, 어디서 낮아지고, 어디서 쉬는지 |
| 컷 리듬 | 빠르게 넘길 곳과 보여줄 곳이 구분되는지 |
| 가져올 것 | 내 채널에 맞게 변환 가능한 결정 |
| 버릴 것 | 원본 creator의 말투, 농담, 캐릭터, 오디오, 고유 템플릿 |

새 레퍼런스 템플릿은 이렇게 만듭니다.

```bash
python3 -m reels_studio new-reference work/my-first-reel \
  --name "pain to proof" \
  --archetype pain-to-proof \
  --platform instagram
```

공개 예시는 실제 저장 릴스나 캡션을 복사하지 않고, 구조만 보여주는 synthetic 데이터로 넣어두었습니다.

```text
examples/reference_dna/
```

## 보이스와 미디어 경계

보이스는 특정 툴에 고정하지 않았습니다.

| 방식 | 이 플러그인에서의 위치 |
| --- | --- |
| 직접 녹음 | 기본값. 가능하면 내 목소리가 메인 |
| 내 목소리 클론 | 반복 제작용. 권리와 동의가 있는 목소리만 사용 |
| ElevenLabs 같은 TTS | 빠른 프로토타입이나 보조 캐릭터 |
| 오픈소스 TTS/voice clone | 로컬 실험용. 라이선스 확인 필요 |
| CapCut Adam | 밈 성격의 보조 장치. 채널 정체성으로 고정하지 않음 |

중요한 건 결과적으로 모두 stem 파일로 들어온다는 점입니다. 어떤 툴로 만들었든 `voice_plan.csv`에 파일명, 감정, 속도, 길이를 적고, 실제 파일은 로컬 `voice/stems/`에 둡니다.

공개 repo에는 아래 파일을 넣지 않습니다.

```text
assets/source-video/*.mp4
voice/stems/*.m4a
voice/stems/*.wav
renders/*.mp4
*.env
```

## 렌더링 구조

v1 렌더링은 FFmpeg를 씁니다. 이유는 단순합니다. 로컬에서 돌아가고, 스크립트로 재현 가능하고, 9:16 크롭, 자막 burn-in, voice stem mix까지 처리할 수 있습니다.

macOS/Homebrew 기준으로는 `ffmpeg-full`을 권장합니다. 기본 `ffmpeg`에는 ASS 자막에 필요한 `subtitles` filter가 빠진 경우가 있습니다. CLI는 `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg`가 있으면 자동으로 우선 사용합니다.

| 작업 | 도구 |
| --- | --- |
| 원본 영상 확인 | `ffprobe` |
| 1080x1920 변환 | `ffmpeg` scale/crop |
| 보이스 stem 배치 | `adelay`, `amix` |
| 원본 소리 낮추기 | `volume` |
| 자막 입히기 | ASS subtitles |
| 최종 출력 | H.264/AAC MP4 |

Remotion이나 HyperFrames는 v2 후보입니다. 키네틱 자막이나 고급 모션그래픽이 필요해지면 붙이는 게 맞습니다. 지금 병목은 렌더 엔진보다 기획, 목소리, 증거 화면, 타이밍입니다.

완전체에 가까운 자동 편집 시스템으로 확장할 때의 구조적 트레이드오프와 연결점은 `docs/auto-edit-system-design.md`에 따로 정리했습니다.

## 자동 분석 레이어

v2에서는 원본 MP4와 음성 파일을 바로 완성본으로 바꾸지 않고, 먼저 분석 파일을 만듭니다.

```text
source.mp4
-> analysis/transcript.json
-> analysis/audio_events.json
-> analysis/scene_map.json
-> analysis/performance_map.json
-> analysis/frame_index.json
-> analysis/visual_semantics.json
-> edit/style_recipe.json
-> edit/cut_suggestions.json
-> edit/approved_cuts.json
-> timeline/render
```

지원하는 범위는 아래와 같습니다.

| 명령어 | 하는 일 | 현재 한계 |
| --- | --- | --- |
| `transcribe` | STT 결과를 `transcript.json`으로 만들거나 외부 STT 결과를 가져옴 | 기본값은 manual template. 실제 STT는 external command 연결 |
| `analyze-audio` | FFmpeg `silencedetect`로 무음/호흡 후보와 transcript 기반 말 빠르기 계산 | 감정을 확정하지 않고 컷 후보만 냄 |
| `analyze-scenes` | FFmpeg scene detection으로 원본 MP4 장면 경계 추출 | 장면 의미 이해는 아직 vision model 미연결 |
| `analyze-performance` | RMS, pause, speech rate를 edit tag로 변환 | 감정 classifier가 아니라 편집 신호 지도 |
| `sample-frames` | scene/interval 기준 대표 프레임 추출 또는 dry-run index 생성 | 전체 영상을 vision에 보내지 않음 |
| `analyze-visuals` | frame index를 visual semantics로 변환 | 기본값은 manual template. 외부 vision은 command 연결 |
| `build-style-recipe` | reference DNA를 이번 릴스 편집 룰로 변환 | 고정 템플릿이 아니라 rule recipe |
| `suggest-cuts` | transcript, audio events, scene map을 합쳐 컷 후보 생성 | 최종 편집점이 아니라 검토용 proposal |
| `approve-cuts` | 컷 후보 중 사용할 것만 승인 | 승인 파일 없이는 timeline에 반영하지 않음 |
| `apply-cuts` | 승인된 컷을 timeline metadata에 반영 | 반영 전 `timeline.previous.json` snapshot 생성 |
| `review-render` | 렌더 후 hook/proof/dead-air 점검 | `--metadata-only`로 MP4 없이도 1차 점검 가능 |

`faster-whisper`는 optional local provider로 붙였습니다. 설치되어 있으면 아래처럼 쓸 수 있습니다.

```bash
python3 -m reels_studio transcribe work/my-first-reel \
  --input assets/source-video/source.mp4 \
  --provider faster-whisper \
  --model small
```

WhisperX, OpenAI Speech-to-Text, 외부 vision 모델은 `--provider external --command ...` 방식으로 붙일 수 있게 열어두었습니다. 기본값으로 외부 API에 파일을 보내지는 않습니다.

## 사용 방법

테스트와 FFmpeg 상태를 먼저 확인합니다.

```bash
python3 -m unittest discover -s tests
python3 -m reels_studio ffmpeg-check
```

`subtitles` filter가 없다고 나오면 macOS에서는 아래처럼 설치합니다.

```bash
brew install ffmpeg-full
```

새 릴스 작업 폴더를 만듭니다.

```bash
python3 -m reels_studio init work/my-first-reel --title "My first builder reel"
```

레퍼런스를 만들고 리뷰합니다.

```bash
python3 -m reels_studio new-reference work/my-first-reel \
  --name "pain to proof" \
  --archetype pain-to-proof

python3 -m reels_studio review-plan work/my-first-reel
```

원본 영상이나 보이스 파일에서 분석 후보를 만들 때는 이렇게 갑니다.

```bash
python3 -m reels_studio transcribe work/my-first-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-audio work/my-first-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-scenes work/my-first-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-performance work/my-first-reel --input assets/source-video/source.mp4
python3 -m reels_studio sample-frames work/my-first-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-visuals work/my-first-reel --provider manual
python3 -m reels_studio build-style-recipe work/my-first-reel
python3 -m reels_studio suggest-cuts work/my-first-reel
python3 -m reels_studio approve-cuts work/my-first-reel --min-score 0.65
```

실제 STT 엔진을 붙일 때는 외부 명령이 `analysis/transcript.json`을 쓰게 연결합니다.

```bash
python3 -m reels_studio transcribe work/my-first-reel \
  --input assets/source-video/source.mp4 \
  --provider external \
  --command "your-transcriber --input {input} --output {output} --language {language}"
```

보이스 녹음 전에는 주로 이 파일들을 다룹니다.

```text
work/my-first-reel/brief.md
work/my-first-reel/raw-lines.md
work/my-first-reel/reference-dna/*.json
work/my-first-reel/script/draft.md
work/my-first-reel/voice/voice_plan.csv
work/my-first-reel/edit/storyboard.md
work/my-first-reel/edit/thumbnail_plan.md
```

보이스 stem을 `work/my-first-reel/voice/stems/`에 넣은 뒤 timeline과 자막을 만듭니다.

```bash
python3 -m reels_studio make-timeline work/my-first-reel
python3 -m reels_studio apply-cuts work/my-first-reel
python3 -m reels_studio validate work/my-first-reel
```

렌더 명령은 먼저 dry-run으로 만듭니다.

```bash
python3 -m reels_studio render work/my-first-reel --dry-run
```

실제 실행 파일은 여기에 생깁니다.

```bash
work/my-first-reel/renders/ffmpeg_command.sh
```

## CLI 명령어

| 명령어 | 역할 |
| --- | --- |
| `init` | 릴스 작업 폴더 생성 |
| `new-reference` | reference DNA 템플릿 생성 |
| `review-plan` | 녹음/렌더 전 기획 품질 점검 |
| `transcribe` | `analysis/transcript.json` 생성 또는 외부 STT 결과 import |
| `analyze-audio` | 무음/말 빠르기/오디오 기반 컷 후보 생성 |
| `analyze-scenes` | 원본 MP4 장면 경계 생성 |
| `analyze-performance` | RMS, pause, speech rate 기반 edit tag 생성 |
| `sample-frames` | 대표 프레임 추출 또는 frame index 생성 |
| `analyze-visuals` | 프레임별 proof/privacy/edit value 분석 |
| `build-style-recipe` | reference DNA를 편집 룰로 변환 |
| `suggest-cuts` | transcript/audio/scene 분석을 합쳐 컷 후보 생성 |
| `approve-cuts` | 컷 후보 중 사용할 컷 승인 |
| `apply-cuts` | 승인 컷을 timeline metadata에 반영 |
| `make-timeline` | `timeline.json`, `captions.ass` 생성 |
| `validate` | 기획 파일과 media 준비 상태 확인 |
| `render --dry-run` | FFmpeg 렌더 명령 생성 |
| `review-render` | 렌더 metadata 또는 MP4 점검 리포트 생성 |
| `ffmpeg-check` | 로컬 FFmpeg/ffprobe 상태 확인 |

## 검증

소스 영상 없이 확인하는 기본 검증은 아래입니다.

```bash
python3 -m unittest discover -s tests
python3 -m reels_studio init /tmp/reel-demo --title "Demo"
python3 -m reels_studio new-reference /tmp/reel-demo --name "Demo reference" --archetype pain-to-proof
python3 -m reels_studio make-timeline /tmp/reel-demo
python3 -m reels_studio review-plan /tmp/reel-demo
python3 -m reels_studio validate /tmp/reel-demo
```

실제 `assets/source-video/source.mp4`가 있는 프로젝트에서는 분석 레이어까지 확인합니다.

```bash
python3 -m reels_studio transcribe work/my-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-audio work/my-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-scenes work/my-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-performance work/my-reel --input assets/source-video/source.mp4
python3 -m reels_studio sample-frames work/my-reel --input assets/source-video/source.mp4
python3 -m reels_studio analyze-visuals work/my-reel --provider manual
python3 -m reels_studio build-style-recipe work/my-reel
python3 -m reels_studio suggest-cuts work/my-reel
python3 -m reels_studio approve-cuts work/my-reel --min-score 0.65
python3 -m reels_studio make-timeline work/my-reel
python3 -m reels_studio apply-cuts work/my-reel
python3 -m reels_studio render work/my-reel --dry-run
python3 -m reels_studio review-render work/my-reel --metadata-only
```

정확히 말하면, 이 프로젝트가 증명하는 건 “AI가 바이럴 릴스를 자동으로 만든다”가 아닙니다.

증명하려는 건 이쪽입니다.

> Codex를 내가 만든 것과 시행착오를 짧은 영상으로 설명하는 제작 워크플로우에 붙였고, 개인 media를 노출하지 않으면서도 각본, 보이스 연출, 레퍼런스 분석, 리뷰, timeline, render path를 재현 가능한 플러그인으로 만들었다.

## 포트폴리오로 보여주는 것

| 역할 요구 | 이 레포에서 보여주는 것 |
| --- | --- |
| AI workflow design | Codex를 기획, 보이스, 편집 판단 루프에 붙임 |
| Builder identity | 실제 만든 것과 시행착오를 영상 proof로 바꾸는 구조 |
| Local-first tooling | 개인 영상과 목소리 파일은 로컬에만 둠 |
| Structured planning | brief, script, voice plan, storyboard, reference DNA, review report |
| Deterministic harness | 같은 voice plan에서 같은 timeline/caption/render command 생성 |
| Trust boundary | LLM은 판단과 기획, 로컬 CLI는 파일 생성과 렌더 명령 |
| Public repo packaging | private media 없이도 plugin 활용 사례를 보여줌 |

나에게 중요한 포인트는 릴스 편집 자동화 자체가 아닙니다. 내가 만든 것, 막힌 것, 고친 것, 배운 것을 짧은 영상으로 계속 남길 수 있는 제작 시스템을 만든 겁니다.

## 폴더 구조

```text
.codex-plugin/
  plugin.json
skills/
  builder-reels-studio/SKILL.md
  reference-dna/SKILL.md
  reel-review/SKILL.md
reels_studio/
  cli.py
  __main__.py
schemas/
  voice_plan.schema.json
  timeline.schema.json
  reference_analysis.schema.json
  reel_review.schema.json
docs/
  architecture.md
  workflow.md
  reference-dna.md
examples/
  demo_project/
  reference_dna/
tests/
  test_reels_studio.py
README.md
AGENTS.md
```

## 공개 repo 경계

이 레포는 플러그인과 워크플로우 구현을 보여주는 곳입니다. 원본 영상이나 목소리 파일을 저장하는 곳이 아닙니다.

기본적으로 아래는 git에서 제외합니다.

```text
work/
assets/source-video/*
voice/stems/*
renders/*
*.mp4
*.mov
*.m4a
*.wav
*.mp3
```
