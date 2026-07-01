# Auto Edit System Design

이 문서는 `codex-videoedit`을 단순한 렌더 스크립트가 아니라, 릴스 기획과 영상 편집을 같이 다루는 Codex 플러그인으로 키우기 위한 설계입니다.

핵심 판단은 하나입니다.

> 완성형으로 가려면 STT, 음성 분석, vision, 템플릿 룰을 한 번에 합치는 게 아니라, 각각을 교체 가능한 분석 provider로 두고 `analysis/*.json -> proposal -> approval -> timeline -> render` 흐름을 유지해야 한다.

## Product Position

이 플러그인이 CapCut을 그대로 대체하려고 하면 금방 약해집니다. CapCut은 손으로 만지는 편집 UI와 템플릿 소비에 강합니다. 이 플러그인이 강해질 수 있는 영역은 다릅니다.

| 방향 | 이 플러그인이 가져야 할 포지션 |
| --- | --- |
| 영상 편집기 | X. 모든 컷을 손으로 만지는 GUI를 만드는 쪽은 아님 |
| 자동 편집 AI | 일부만 맞음. 무조건 자동 완성은 품질이 흔들림 |
| 릴스 제작 운영체제 | O. 기획, 대본, 보이스, 분석, 컷 후보, 렌더를 한 흐름으로 묶음 |
| 포트폴리오 사례 | O. Codex plugin으로 실제 창작/개발 워크플로우를 만든 증거 |

좋은 구조는 사용자가 `GO` 하기 전까지는 계속 기획과 분석을 돕고, `GO` 이후에는 로컬 파일을 기반으로 재현 가능한 편집 산출물을 만드는 구조입니다.

## Target Architecture

```mermaid
flowchart TD
  A["rough notes / builder story"] --> B["brief.md / raw-lines.md"]
  R["reference-dna/*.json"] --> P["style_recipe.json"]
  B --> S["script/draft.md"]
  S --> V["voice/voice_plan.csv"]

  M["source.mp4 / voice stems"] --> T["analysis/transcript.json"]
  M --> AU["analysis/audio_events.json"]
  M --> SC["analysis/scene_map.json"]
  M --> FR["analysis/frame_index.json"]
  FR --> VI["analysis/visual_semantics.json"]
  T --> PM["analysis/performance_map.json"]
  AU --> PM

  P --> C["edit/cut_suggestions.json"]
  T --> C
  AU --> C
  SC --> C
  VI --> C
  PM --> C

  C --> G{"human approval"}
  G -->|"revise"| S
  G -->|"approve"| AC["edit/approved_cuts.json"]
  AC --> TL["edit/timeline.json"]
  V --> TL
  TL --> CAP["edit/captions.ass"]
  TL --> REN["renders/ffmpeg_command.sh"]
  REN --> OUT["local draft_reel.mp4"]
  OUT --> RV["reviews/render_review.json"]
```

중요한 건 모델이 바로 timeline을 덮어쓰지 않는다는 점입니다. 분석기는 후보를 만들고, 사람은 승인합니다. 승인된 뒤에만 timeline이 바뀝니다.

## Core Contract

현재 v1의 좋은 점은 파일 계약이 이미 있다는 겁니다.

```text
brief.md
raw-lines.md
reference-dna/*.json
script/draft.md
voice/voice_plan.csv
analysis/transcript.json
analysis/audio_events.json
analysis/scene_map.json
edit/cut_suggestions.json
edit/storyboard.md
edit/timeline.json
edit/captions.ass
reviews/reel_review.json
```

v2 이후에도 이 방향을 유지해야 합니다. 기능이 늘어날수록 CLI 하나가 모든 걸 숨기면 디버깅이 어려워집니다. 각 단계가 JSON/Markdown/CSV로 남아야 Codex가 읽고, 사람이 고치고, 테스트가 검증할 수 있습니다.

## Provider Strategy

플러그인 본체는 provider에 종속되면 안 됩니다. 본체는 계약을 관리하고, provider는 계약에 맞는 파일을 씁니다.

| Layer | Local provider | Cloud provider | Output |
| --- | --- | --- | --- |
| STT | faster-whisper, WhisperX | OpenAI Speech to Text | `analysis/transcript.json` |
| Word timing | faster-whisper word timestamps, WhisperX alignment | provider response or post-alignment | `segments[].words` |
| Audio performance | FFmpeg, librosa, pyworld/praat 후보 | 보통 불필요 | `analysis/performance_map.json` |
| Scene boundary | FFmpeg scene detect, PySceneDetect 후보 | 보통 불필요 | `analysis/scene_map.json` |
| Visual semantics | local frame sampler | OpenAI vision or other vision model | `analysis/visual_semantics.json` |
| Edit decision | deterministic rules + Codex reasoning | model-assisted scoring | `edit/cut_suggestions.json` |
| Render | FFmpeg | cloud render는 보류 | `renders/*.mp4` |

기본값은 local-first입니다. 외부 API는 사용자가 명시적으로 선택했을 때만 씁니다.

## STT Design

### Recommendation

기본 구현 순서는 `external command -> faster-whisper wrapper -> WhisperX optional -> OpenAI optional`이 좋습니다.

| 선택지 | 장점 | 단점 | 이 플러그인에서의 위치 |
| --- | --- | --- | --- |
| external command | 지금 구조와 맞고 종속성이 적음 | 사용자가 명령을 준비해야 함 | 이미 있음. 계속 유지 |
| faster-whisper | 설치와 사용이 비교적 단순하고 word timestamp 가능 | diarization/정렬 정교함은 WhisperX보다 약할 수 있음 | 로컬 기본 provider 후보 |
| WhisperX | word-level timestamp, alignment, diarization에 강함 | 설치와 GPU/토큰/모델 의존성이 무거움 | 고급 provider |
| OpenAI STT | 품질과 운영 편의성이 좋음 | 파일 업로드, 비용, 크기 제한, privacy 판단 필요 | 명시 선택 provider |

Builder 릴스는 보통 한 명이 짧게 말합니다. 그래서 처음부터 WhisperX를 기본값으로 삼기보다 faster-whisper 계열로 word timestamp를 붙이고, 정렬 품질이 부족할 때 WhisperX를 선택하는 게 효율적입니다.

### Transcript Contract

`analysis/transcript.json`은 segment만 있으면 부족합니다. 완전체에 가까워지려면 단어 단위가 필요합니다.

```json
{
  "version": "0.2",
  "provider": "faster-whisper",
  "language": "ko",
  "segments": [
    {
      "id": "s001",
      "start": 0.0,
      "end": 1.42,
      "text": "여러분 저 됐어요",
      "words": [
        {"start": 0.0, "end": 0.32, "word": "여러분"},
        {"start": 0.33, "end": 0.55, "word": "저"},
        {"start": 0.56, "end": 1.1, "word": "됐어요"}
      ]
    }
  ]
}
```

단어 timestamp는 자막과 컷에 바로 연결됩니다.

- 강조 단어만 크게 보이게 만들기
- hook의 첫 단어가 늦게 나오면 앞부분 자르기
- 말 끝과 장면 전환을 맞추기
- 너무 긴 자막 줄을 자동으로 나누기
- 말 빠른 구간에서 컷 간격을 짧게 잡기

단, 모든 컷을 단어에 맞추면 영상이 정신없어집니다. word timestamp는 컷의 후보 근거이지, 최종 편집점 그 자체가 아닙니다.

## Audio Performance Design

처음부터 “감정 분류기”를 만들면 품질이 흔들립니다. 더 나은 방식은 감정을 직접 맞히려 하지 말고, 편집에 쓸 수 있는 신호를 뽑는 겁니다.

```text
RMS energy
pitch contour
pause length
speech rate
energy delta
silence before/after phrase
possible breath
possible emphasis
```

출력은 `analysis/performance_map.json`으로 둡니다.

```json
{
  "version": "0.1",
  "segments": [
    {
      "id": "s001",
      "start": 0.0,
      "end": 1.42,
      "energy": "high",
      "pitch_motion": "rising",
      "speech_rate": "fast",
      "pause_after": 0.24,
      "edit_tags": ["hook_energy", "possible_punchline"]
    }
  ]
}
```

이렇게 하면 Codex가 “화난 목소리”, “속삭이는 목소리”를 직접 판정하는 게 아니라, 실제 파형 근거를 보고 이런 판단을 합니다.

> 여기서는 에너지가 높고 말 속도가 빠르니 hook 자막을 짧게 쪼갠다.  
> 여기서는 말 끝 뒤에 pause가 있으니 장면 전환 후보로 둔다.  
> 여기서는 에너지가 낮고 길게 쉬니 reveal 구간으로 쓸 수 있다.

### Tradeoff

| 방식 | 장점 | 단점 |
| --- | --- | --- |
| FFmpeg-only | 의존성 적고 빠름 | pitch/정교한 음성 feature는 약함 |
| librosa 추가 | RMS, tempo, spectral feature 다루기 쉬움 | Python dependency 증가 |
| pyworld/praat 계열 | pitch/formant 분석에 강함 | 설치와 해석 비용 증가 |
| ML emotion classifier | 그럴듯한 label을 줄 수 있음 | 한국어/개인 목소리에서 신뢰 어려움 |

추천은 `FFmpeg + 간단 feature`로 시작하고, 실제 릴스 5-10개를 만든 뒤 부족한 feature만 추가하는 겁니다.

## Visual Semantics Design

현재 `analyze-scenes`는 장면 경계만 봅니다. 완전체에 가까워지려면 “화면에 뭐가 있는지”를 알아야 합니다.

다만 원본 MP4 전체를 모델에 보내는 구조는 피해야 합니다. 대신 프레임 샘플러가 저해상도 이미지만 뽑고, 그 프레임 묶음을 vision provider에 보냅니다.

```text
source.mp4
-> analysis/frame_index.json
-> analysis/frames/*.jpg
-> analysis/visual_semantics.json
```

샘플링 기준은 이 정도가 적당합니다.

- scene boundary 직후 프레임
- 1초 간격 대표 프레임
- 화면 변화가 큰 구간
- storyboard에서 proof가 필요하다고 표시된 구간

`visual_semantics.json`은 이런 식이면 됩니다.

```json
{
  "version": "0.1",
  "frames": [
    {
      "time": 2.0,
      "image": "analysis/frames/frame_002000.jpg",
      "summary": "terminal output and failing command visible",
      "proof_tags": ["terminal", "error", "before"],
      "edit_value": 0.82,
      "privacy_risk": "low"
    }
  ]
}
```

Vision의 역할은 “멋진 영상인지 평가”가 아닙니다. 빌더 릴스에서는 아래 질문에 답해야 합니다.

- viewer가 실제 proof를 볼 수 있는가
- 화면이 너무 작거나 흐린가
- 코드/로그/UI가 대사와 맞는가
- before/after가 구분되는가
- 민감한 정보가 보이는가

## Reference Rule Engine

레퍼런스 템플릿을 고정하면 영상이 어설퍼집니다. 대신 reference DNA에서 “룰”만 뽑아야 합니다.

예시는 이렇습니다.

```json
{
  "version": "0.1",
  "archetype": "pain-to-proof",
  "hook": {
    "max_seconds": 2.0,
    "requires_visual_proof": true,
    "caption_density": "low"
  },
  "rhythm": {
    "first_cut_before": 1.5,
    "proof_hold_min": 1.2,
    "dead_air_max": 0.35
  },
  "voice": {
    "opening_energy": "urgent",
    "reveal_energy": "lower"
  },
  "do_not_copy": [
    "creator-specific joke",
    "original voice asset",
    "exact caption wording"
  ]
}
```

이 파일은 `reference-dna/*.json`에서 파생된 `edit/style_recipe.json`으로 두면 좋습니다.

중요한 건 “템플릿”이 아니라 “편집 의사결정”입니다.

- 첫 2초 안에 문제/반전이 있는가
- proof 화면이 실제로 보이는가
- 훅 자막이 설명문처럼 길지 않은가
- 쉬는 구간을 컷으로 살릴지, 여운으로 둘지
- 레퍼런스의 리듬만 가져오고 캐릭터는 복사하지 않았는가

## Cut Approval Design

자동 컷 후보가 바로 timeline이 되면 안 됩니다.

필요한 단계는 하나 더 있습니다.

```text
edit/cut_suggestions.json
-> edit/approved_cuts.json
-> edit/timeline.json
```

`cut_suggestions.json`은 후보입니다.

```json
{
  "time": 1.55,
  "reason": "pause_after_speech",
  "score": 0.72,
  "evidence": "silence 0.45s from 1.2 to 1.65",
  "source": "audio"
}
```

`approved_cuts.json`은 결정입니다.

```json
{
  "version": "0.1",
  "approved": [
    {
      "time": 1.55,
      "action": "cut",
      "timeline_effect": "scene_change",
      "note": "hook ends here"
    }
  ],
  "rejected": [
    {
      "time": 2.0,
      "reason": "proof screen needs more hold time"
    }
  ]
}
```

그 다음 `apply-cuts`가 timeline을 만듭니다. 이때 기존 timeline을 덮어쓰기 전에 snapshot을 남겨야 합니다.

```text
edit/timeline.previous.json
edit/timeline.json
```

## Render Engine Tradeoff

FFmpeg는 계속 core로 두는 게 맞습니다. 이유는 재현성과 로컬 실행입니다.

다만 고급 자막과 모션이 중요해지면 Remotion/HyperFrames 계층을 추가할 수 있습니다.

| 엔진 | 좋은 점 | 약한 점 | 권장 위치 |
| --- | --- | --- | --- |
| FFmpeg | 빠르고 로컬, 재현 가능, 테스트 쉬움 | 키네틱 타이포/복잡한 모션 약함 | 기본 렌더 |
| Remotion | React 기반 모션/자막에 강함 | Node/렌더 환경 추가 | v2 모션 렌더 |
| HyperFrames | AI video composition 흐름과 잘 맞음 | 플러그인 구조와 별도 학습 필요 | 실험/고급 템플릿 |
| CapCut | 수동 편집과 템플릿 강함 | 자동화/재현성/로컬 계약 약함 | 최종 수동 보정 후보 |

즉, 플러그인의 훌륭함은 “CapCut보다 많은 효과”가 아닙니다. 같은 기획과 같은 stem에서 같은 timeline과 같은 render command가 나오는 게 핵심입니다.

## Codex Plugin Shape

좋은 Codex 플러그인은 모델에게 모든 걸 맡기지 않습니다. Codex가 잘하는 일과 로컬 스크립트가 잘하는 일을 나눠야 합니다.

| 역할 | Codex가 해야 할 일 | CLI가 해야 할 일 |
| --- | --- | --- |
| 기획 | 훅, 대본, 흐름, 감정 설계 | 파일 생성 |
| 레퍼런스 | 구조 분석, 가져올 것/버릴 것 판단 | 템플릿 JSON 생성 |
| STT | transcript 해석, 자막 전략 | provider 실행, JSON normalize |
| 음성 분석 | 에너지/호흡을 편집 판단으로 변환 | RMS/pitch/pause 계산 |
| vision | proof/민감정보/장면 의미 판단 | 프레임 추출 |
| 컷 | 후보 비교, 승인 전 설명 | cut candidates 계산 |
| 렌더 | 결과 리뷰, 수정 방향 제안 | FFmpeg/Remotion 실행 |

새 스킬은 이렇게 나누는 게 좋습니다.

```text
skills/
  builder-reels-studio/    # 전체 지휘, GO gate
  reference-dna/           # 레퍼런스 분석
  reel-review/             # 기획/렌더 리뷰
  media-analysis/          # STT/audio/scene/vision 산출물 해석
  edit-director/           # cut suggestions -> approved edit plan
```

CLI는 이렇게 늘리는 게 자연스럽습니다.

```text
transcribe
analyze-audio
analyze-scenes
sample-frames
analyze-visuals
build-style-recipe
suggest-cuts
approve-cuts
apply-cuts
review-render
render
```

MCP 서버는 당장 필요하지 않습니다. 지금은 CLI와 파일 계약이 더 단순하고 강합니다. MCP가 필요한 시점은 아래 중 하나가 생길 때입니다.

- 장기 실행 작업 큐가 필요할 때
- 여러 프로젝트의 media index를 계속 관리해야 할 때
- Codex가 thread 밖에서도 같은 영상 분석 상태를 조회해야 할 때
- 로컬 UI나 브라우저 기반 리뷰 화면을 붙일 때

## Structural Tradeoffs

| 결정 | A | B | 추천 |
| --- | --- | --- | --- |
| STT | local-first | cloud-first | local-first, cloud optional |
| provider 연결 | SDK 내장 | external command | external 먼저, 자주 쓰는 provider만 wrapper |
| 컷 편집 | 완전 자동 | 승인 기반 | 승인 기반 |
| 분석 흐름 | 한 방 명령 | 단계별 artifact | 단계별 artifact |
| 감정 분석 | label classifier | signal map | signal map |
| vision | 전체 영상 업로드 | frame sampling | frame sampling |
| 템플릿 | 고정 포맷 | recipe/archetype | recipe/archetype |
| 렌더 | FFmpeg only | multi-engine | FFmpeg core, motion renderer optional |
| 공개 repo | 예시 media 포함 | 구조와 synthetic만 포함 | 구조와 synthetic만 포함 |

## Roadmap

Current implementation status:

| Phase | Status |
| --- | --- |
| STT provider contract | Implemented. `manual`, `external`, optional `faster-whisper` |
| Word timestamp normalization | Implemented in `transcript.json` v0.2 shape |
| Performance map | Implemented as `analyze-performance` |
| Cut approval | Implemented as `approve-cuts` and `apply-cuts` |
| Visual semantics | Implemented as `sample-frames` and manual/external `analyze-visuals` |
| Reference recipe | Implemented as `build-style-recipe` |
| Render review loop | Implemented as `review-render` |

### Phase 1: STT Provider

- `transcribe --provider faster-whisper`
- `transcribe --provider openai`
- `segments[].words` 정규화
- transcript schema v0.2
- tests: sample transcript normalize, word timestamp preservation

### Phase 2: Performance Map

- `analyze-performance`
- RMS, pause, speech rate, energy delta
- whisper/fast/urgent/reveal 같은 직접 감정 label 대신 edit tags 생성
- tests: synthetic audio에서 silence, high energy, low energy 구간 감지

### Phase 3: Cut Approval

- `approve-cuts`
- `apply-cuts`
- timeline snapshot
- cut reason이 timeline event에 남게 함
- tests: approved cuts만 timeline에 반영되는지 검증

### Phase 4: Visual Semantics

- `sample-frames`
- `analyze-visuals --provider openai|external|manual`
- privacy review tags
- proof visibility score
- tests: frame index 생성, external/manual visual semantics import

### Phase 5: Reference Recipe

- `build-style-recipe`
- reference DNA 여러 개를 합쳐 이번 릴스의 edit recipe 생성
- fixed template이 아니라 hook/proof/rhythm/caption/voice rule로 저장

### Phase 6: Render Review Loop

- `review-render`
- 렌더된 MP4에서 frame/audio/caption sanity check
- hook delay, dead air, caption density, proof visibility, loudness/clipping 점검
- 다음 iteration action list 생성

## What Good Looks Like

훌륭한 버전은 버튼 하나로 영상을 만드는 게 아닙니다. 그건 결과가 운에 많이 기대게 됩니다.

훌륭한 버전은 이런 상태입니다.

- 내가 rough line을 던지면 Codex가 릴스 구조를 잡는다.
- 레퍼런스를 주면 복사가 아니라 편집 의사결정으로 분해한다.
- 내 목소리나 TTS stem을 넣으면 말 빠름, 쉼, 강조를 분석한다.
- 원본 화면을 넣으면 proof가 보이는 구간을 찾는다.
- 컷 후보마다 왜 그 지점인지 근거가 남는다.
- 내가 승인한 컷만 timeline에 반영된다.
- 렌더는 로컬에서 재현 가능하다.
- 공개 repo에는 개인 media가 남지 않는다.

이 방향이면 `codex-videoedit`은 단순 영상 편집 자동화가 아니라, 개발자/빌더가 자기 작업을 짧은 영상으로 계속 배출하기 위한 제작 시스템이 됩니다.

## Current References Checked

- OpenAI Speech to Text: https://developers.openai.com/api/docs/guides/speech-to-text
- OpenAI Images and Vision: https://developers.openai.com/api/docs/guides/images-vision
- WhisperX: https://github.com/m-bain/whisperx
- faster-whisper: https://github.com/SYSTRAN/faster-whisper
