from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shlex
import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


REQUIRED_PROJECT_FILES = [
    "brief.md",
    "raw-lines.md",
    "references.md",
    "script/draft.md",
    "voice/voice_plan.csv",
    "edit/storyboard.md",
]

VOICE_COLUMNS = [
    "id",
    "text",
    "speaker",
    "backend",
    "emotion",
    "delivery",
    "target_sec",
    "filename",
    "notes",
]

HOMEBREW_FFMPEG_FULL_BIN = Path("/opt/homebrew/opt/ffmpeg-full/bin")

REFERENCE_ARCHETYPES = [
    "pain-to-proof",
    "build-breakdown",
    "app-worldbuilding",
    "lead-magnet",
    "roadmap-save",
    "maker-process",
    "other",
]

REVIEW_CRITERIA = [
    "hook",
    "flow",
    "value",
    "trend",
    "proof",
    "originality",
    "voice_performance",
    "edit_feasibility",
    "builder_identity_fit",
]


@dataclass(frozen=True)
class VoiceLine:
    id: str
    text: str
    speaker: str
    backend: str
    emotion: str
    delivery: str
    target_sec: float
    filename: str
    notes: str


def project_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


def write_text_once(path: Path, body: str, force: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        return
    path.write_text(body, encoding="utf-8")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "reference"


def init_project(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    root.mkdir(parents=True, exist_ok=True)

    title = args.title or "Untitled builder reel"
    write_text_once(
        root / "brief.md",
        f"""# {title}

## Core Point

- What I made:
- What broke or felt inconvenient:
- Why a viewer should care in the first 2 seconds:
- Proof I can show on screen:
- Target length: 15-45 seconds

## Emotional Arc

- Opening feeling:
- Middle tension:
- Ending feeling:

## Privacy Boundary

- Keep real source videos, personal voice recordings, and renders out of git.
""",
        args.force,
    )
    write_text_once(
        root / "raw-lines.md",
        """# Raw Lines

Put rough, unpolished lines here. Do not over-smooth them before script review.

- 
""",
        args.force,
    )
    write_text_once(
        root / "references.md",
        """# References

Analyze references by decisions, not by copying.

| URL/File | Useful decision | What not to copy |
| --- | --- | --- |
|  |  |  |
""",
        args.force,
    )
    write_text_once(
        root / "script" / "draft.md",
        """# Draft Script

## Version A

| Beat | Line | Emotion | Visual proof |
| --- | --- | --- | --- |
| Hook |  |  |  |
| Setup |  |  |  |
| Problem |  |  |  |
| Fix |  |  |  |
| Result |  |  |  |
""",
        args.force,
    )
    write_text_once(
        root / "voice" / "voice_plan.csv",
        ",".join(VOICE_COLUMNS)
        + "\n"
        + '001,"여러분 저 됐어요",me,manual,panic,fast,1.4,001_hook_panic.m4a,"start with urgent energy"\n'
        + '002,"이거 그냥 자동화하면 될 줄 알았거든요",me,manual,normal,medium,2.2,002_setup_normal.m4a,"make it sound naive"\n'
        + '003,"근데 진짜 문제는 따로 있었습니다",me,manual,whisper,slow,2.4,003_problem_whisper.m4a,"lower voice for reveal"\n',
        args.force,
    )
    write_text_once(
        root / "edit" / "storyboard.md",
        """# Storyboard

| Time | Visual | Caption role | Voice | Edit note |
| --- | --- | --- | --- | --- |
| 0.0-1.5 |  | hook | 001 |  |
| 1.5-4.0 |  | setup | 002 |  |
| 4.0-7.0 |  | reveal | 003 |  |
""",
        args.force,
    )
    write_text_once(
        root / "edit" / "thumbnail_plan.md",
        """# Thumbnail Plan

## Promise

- First-frame text:
- Visual proof:
- Emotion:
- What should not be exaggerated:
""",
        args.force,
    )
    for folder in [
        "analysis",
        "analysis/frames",
        "assets/source-video",
        "assets/screenshots",
        "reference-dna",
        "reviews",
        "voice/stems",
        "renders",
    ]:
        (root / folder).mkdir(parents=True, exist_ok=True)
        write_text_once(root / folder / ".gitkeep", "", args.force)

    print(f"Initialized reel project at {root}")
    return 0


def read_voice_plan(path: Path) -> list[VoiceLine]:
    if not path.exists():
        raise FileNotFoundError(f"voice plan not found: {path}")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [col for col in VOICE_COLUMNS if col not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"voice plan missing columns: {', '.join(missing)}")
        rows: list[VoiceLine] = []
        for index, row in enumerate(reader, start=2):
            try:
                target_sec = float(row["target_sec"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid target_sec on CSV line {index}") from exc
            if target_sec <= 0:
                raise ValueError(f"target_sec must be positive on CSV line {index}")
            rows.append(
                VoiceLine(
                    id=row["id"].strip(),
                    text=row["text"].strip(),
                    speaker=row["speaker"].strip(),
                    backend=row["backend"].strip(),
                    emotion=row["emotion"].strip(),
                    delivery=row["delivery"].strip(),
                    target_sec=target_sec,
                    filename=row["filename"].strip(),
                    notes=row["notes"].strip(),
                )
            )
    if not rows:
        raise ValueError("voice plan has no rows")
    return rows


def validate_project(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    errors: list[str] = []
    warnings: list[str] = []

    for relative in REQUIRED_PROJECT_FILES:
        if not (root / relative).exists():
            errors.append(f"missing {relative}")

    voice_plan = root / "voice" / "voice_plan.csv"
    if voice_plan.exists():
        try:
            rows = read_voice_plan(voice_plan)
        except Exception as exc:  # noqa: BLE001 - CLI should print validation errors.
            errors.append(str(exc))
            rows = []
        for row in rows:
            stem = root / "voice" / "stems" / row.filename
            if not stem.exists():
                warnings.append(f"voice stem not present yet: voice/stems/{row.filename}")
    else:
        rows = []

    source_video = root / "assets" / "source-video" / "source.mp4"
    if not source_video.exists():
        warnings.append("source video not present yet: assets/source-video/source.mp4")

    if errors:
        print("INVALID")
        for item in errors:
            print(f"- ERROR: {item}")
        for item in warnings:
            print(f"- WARN: {item}")
        return 1

    print("VALID")
    print(f"- voice rows: {len(rows)}")
    for item in warnings:
        print(f"- WARN: {item}")
    return 0


def media_input_path(root: Path, value: str | None) -> Path:
    if value:
        return (root / value).resolve() if not Path(value).expanduser().is_absolute() else Path(value).expanduser().resolve()
    return root / "assets" / "source-video" / "source.mp4"


def relative_to_root(root: Path, path: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def probe_duration(ffprobe: str, source: Path) -> float:
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(source),
        ],
        check=False,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"ffprobe failed for {source}")
    try:
        return round(float(result.stdout.strip()), 3)
    except ValueError as exc:
        raise ValueError(f"could not read duration for {source}") from exc


def parse_silencedetect(stderr: str) -> list[dict]:
    starts: list[float] = []
    silences: list[dict] = []
    for line in stderr.splitlines():
        start = re.search(r"silence_start:\s*([0-9.]+)", line)
        if start:
            starts.append(float(start.group(1)))
            continue
        end = re.search(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", line)
        if end:
            start_value = starts.pop(0) if starts else max(0.0, float(end.group(1)) - float(end.group(2)))
            silences.append(
                {
                    "start": round(start_value, 3),
                    "end": round(float(end.group(1)), 3),
                    "duration": round(float(end.group(2)), 3),
                }
            )
    return silences


def parse_scene_showinfo(stderr: str) -> list[float]:
    cuts = []
    for match in re.finditer(r"pts_time:([0-9.]+)", stderr):
        value = round(float(match.group(1)), 3)
        if value > 0.05:
            cuts.append(value)
    return sorted(set(cuts))


def build_scene_map(duration: float, cut_points: list[float]) -> dict:
    points = [0.0]
    for point in sorted(set(cut_points)):
        if 0.05 < point < duration - 0.05:
            points.append(round(point, 3))
    points.append(round(duration, 3))

    scenes = []
    for index in range(len(points) - 1):
        start = points[index]
        end = points[index + 1]
        scenes.append(
            {
                "index": index + 1,
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(end - start, 3),
            }
        )
    return {
        "version": "0.1",
        "duration": round(duration, 3),
        "cut_points": points[1:-1],
        "scenes": scenes,
    }


def normalize_words(raw_words: list) -> list[dict]:
    words = []
    for item in raw_words or []:
        if not isinstance(item, dict):
            continue
        word = str(item.get("word", item.get("text", ""))).strip()
        if not word:
            continue
        start = float(item.get("start", 0))
        end = float(item.get("end", start))
        words.append(
            {
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(max(0.0, end - start), 3),
                "word": word,
            }
        )
    return words


def normalize_transcript(raw: dict) -> dict:
    segments = []
    for index, item in enumerate(raw.get("segments", []), start=1):
        start = float(item.get("start", 0))
        end = float(item.get("end", start))
        text = str(item.get("text", "")).strip()
        if end < start:
            raise ValueError(f"transcript segment {index} ends before it starts")
        segments.append(
            {
                "id": item.get("id", f"s{index:03d}"),
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(end - start, 3),
                "text": text,
                "words": normalize_words(item.get("words", [])),
            }
        )
    return {
        "version": raw.get("version", "0.2"),
        "language": raw.get("language", "unknown"),
        "provider": raw.get("provider", raw.get("model", "imported")),
        "segments": segments,
    }


def read_json_if_exists(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def transcribe_with_faster_whisper(source: Path, language: str, model_name: str, device: str, compute_type: str) -> dict:
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError as exc:
        raise RuntimeError("faster-whisper is not installed; install it or use --provider external") from exc

    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segments_iter, info = model.transcribe(
        str(source),
        language=language or None,
        vad_filter=True,
        word_timestamps=True,
    )
    segments = []
    for index, segment in enumerate(segments_iter, start=1):
        words = []
        for word in getattr(segment, "words", []) or []:
            words.append(
                {
                    "start": getattr(word, "start", 0),
                    "end": getattr(word, "end", 0),
                    "word": getattr(word, "word", ""),
                }
            )
        segments.append(
            {
                "id": f"s{index:03d}",
                "start": getattr(segment, "start", 0),
                "end": getattr(segment, "end", 0),
                "text": getattr(segment, "text", "").strip(),
                "words": words,
            }
        )
    detected_language = getattr(info, "language", language)
    return normalize_transcript(
        {
            "version": "0.2",
            "provider": "faster-whisper",
            "language": detected_language,
            "segments": segments,
        }
    )


def transcribe(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    source = media_input_path(root, args.input)
    if not source.exists():
        raise FileNotFoundError(f"transcription input not found: {source}")
    output = root / "analysis" / "transcript.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    if args.from_json:
        raw = json.loads(Path(args.from_json).expanduser().read_text(encoding="utf-8"))
        transcript = normalize_transcript(raw)
        transcript["source"] = relative_to_root(root, source)
        transcript["provider"] = raw.get("provider", "imported-json")
        output.write_text(json.dumps(transcript, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {output}")
        return 0

    if args.provider == "manual":
        transcript = {
            "version": "0.1",
            "source": relative_to_root(root, source),
            "provider": "manual-template",
            "language": args.language,
            "segments": [
                {
                    "id": "s001",
                    "start": 0.0,
                    "end": 1.5,
                    "duration": 1.5,
                    "text": "",
                    "words": [],
                }
            ],
        }
        output.write_text(json.dumps(transcript, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote manual transcript template at {output}")
        return 0

    if args.provider == "faster-whisper":
        transcript = transcribe_with_faster_whisper(
            source=source,
            language=args.language,
            model_name=args.model,
            device=args.device,
            compute_type=args.compute_type,
        )
        transcript["source"] = relative_to_root(root, source)
        output.write_text(json.dumps(transcript, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {output}")
        return 0

    if args.provider != "external":
        raise ValueError(f"unsupported transcription provider: {args.provider}")
    if not args.command:
        raise ValueError("--command is required for --provider external")

    command = args.command.format(input=str(source), output=str(output), language=args.language)
    result = subprocess.run(shlex.split(command), check=False, text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "external transcription command failed")
    if not output.exists():
        raise FileNotFoundError(f"external transcription did not write {output}")
    normalized = normalize_transcript(json.loads(output.read_text(encoding="utf-8")))
    normalized["source"] = relative_to_root(root, source)
    normalized["provider"] = "external"
    output.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}")
    return 0


def run_silencedetect(ffmpeg: str, source: Path, noise: str, duration: float) -> list[dict]:
    result = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(source),
            "-af",
            f"silencedetect=noise={noise}:d={duration}",
            "-f",
            "null",
            "-",
        ],
        check=False,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffmpeg silencedetect failed")
    return parse_silencedetect(result.stderr)


def analyze_audio(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    source = media_input_path(root, args.input)
    if not source.exists():
        raise FileNotFoundError(f"audio analysis input not found: {source}")
    ffmpeg = resolve_media_binary(args.ffmpeg, "ffmpeg")
    ffprobe = resolve_media_binary(args.ffprobe, "ffprobe")
    duration = probe_duration(ffprobe, source)
    silences = [] if args.no_silence else run_silencedetect(ffmpeg, source, args.noise, args.min_silence)

    transcript_path = Path(args.transcript).expanduser() if args.transcript else root / "analysis" / "transcript.json"
    transcript = normalize_transcript(read_json_if_exists(transcript_path)) if transcript_path.exists() else {
        "version": "0.1",
        "segments": [],
    }

    speech_segments = []
    for segment in transcript.get("segments", []):
        duration_value = max(0.001, float(segment.get("duration", 0) or (segment["end"] - segment["start"])))
        text = segment.get("text", "")
        speech_segments.append(
            {
                "id": segment.get("id", ""),
                "start": segment["start"],
                "end": segment["end"],
                "duration": round(duration_value, 3),
                "text": text,
                "chars_per_sec": round(len(text.replace(" ", "")) / duration_value, 2),
            }
        )

    candidates = []
    for silence in silences:
        candidates.append(
            {
                "time": silence["end"],
                "reason": "pause_after_speech",
                "score": 0.72,
                "evidence": f"silence {silence['duration']}s from {silence['start']} to {silence['end']}",
            }
        )
    for segment in speech_segments:
        if segment["start"] > 0.05:
            candidates.append(
                {
                    "time": segment["start"],
                    "reason": "transcript_segment_start",
                    "score": 0.58,
                    "evidence": segment["text"][:80],
                }
            )
        candidates.append(
            {
                "time": segment["end"],
                "reason": "transcript_segment_end",
                "score": 0.54,
                "evidence": segment["text"][:80],
            }
        )

    output = {
        "version": "0.1",
        "source": relative_to_root(root, source),
        "duration": duration,
        "generated_at": utc_now(),
        "silences": silences,
        "speech_segments": speech_segments,
        "cut_candidates": sorted(candidates, key=lambda item: item["time"]),
    }
    path = root / "analysis" / "audio_events.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def run_scene_detection(ffmpeg: str, source: Path, threshold: float) -> list[float]:
    result = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            str(source),
            "-vf",
            f"select=gt(scene\\,{threshold}),showinfo",
            "-an",
            "-f",
            "null",
            "-",
        ],
        check=False,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffmpeg scene analysis failed")
    return parse_scene_showinfo(result.stderr)


def analyze_scenes(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    source = media_input_path(root, args.input)
    if not source.exists():
        raise FileNotFoundError(f"scene analysis input not found: {source}")
    ffmpeg = resolve_media_binary(args.ffmpeg, "ffmpeg")
    ffprobe = resolve_media_binary(args.ffprobe, "ffprobe")
    duration = probe_duration(ffprobe, source)
    cut_points = run_scene_detection(ffmpeg, source, args.threshold)
    scene_map = build_scene_map(duration, cut_points)
    scene_map["source"] = relative_to_root(root, source)
    scene_map["generated_at"] = utc_now()
    scene_map["detector"] = {
        "type": "ffmpeg_scene",
        "threshold": args.threshold,
    }
    path = root / "analysis" / "scene_map.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(scene_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def add_candidate(candidates: list[dict], time: float, reason: str, score: float, evidence: str, source: str) -> None:
    if time < 0:
        return
    candidates.append(
        {
            "time": round(float(time), 3),
            "reason": reason,
            "score": round(float(score), 2),
            "evidence": evidence,
            "source": source,
        }
    )


def suggest_cuts(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    analysis = root / "analysis"
    transcript = read_json_if_exists(analysis / "transcript.json")
    audio = read_json_if_exists(analysis / "audio_events.json")
    scene_map = read_json_if_exists(analysis / "scene_map.json")
    if not transcript and not audio and not scene_map:
        raise FileNotFoundError("no analysis files found; run transcribe, analyze-audio, or analyze-scenes first")

    candidates: list[dict] = []
    for index, segment in enumerate(transcript.get("segments", [])):
        text = segment.get("text", "")
        add_candidate(candidates, segment.get("start", 0), "transcript_segment_start", 0.62 if index else 0.78, text[:80], "transcript")
        add_candidate(candidates, segment.get("end", 0), "transcript_segment_end", 0.56, text[:80], "transcript")

    for item in audio.get("cut_candidates", []):
        add_candidate(candidates, item.get("time", 0), item.get("reason", "audio_event"), item.get("score", 0.6), item.get("evidence", ""), "audio")

    for scene in scene_map.get("scenes", []):
        if scene.get("start", 0) > 0.05:
            add_candidate(candidates, scene["start"], "scene_boundary", 0.65, f"scene {scene.get('index')}", "scene")

    candidates = sorted(candidates, key=lambda item: (-item["score"], item["time"]))[: args.max_candidates]
    candidates = sorted(candidates, key=lambda item: item["time"])
    output = {
        "version": "0.1",
        "generated_at": utc_now(),
        "status": "proposal",
        "candidates": candidates,
        "notes": [
            "These are edit candidates, not final cuts.",
            "Review against the script and reference DNA before rendering.",
        ],
    }
    path = root / "edit" / "cut_suggestions.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    print(f"- candidates: {len(candidates)}")
    return 0


def classify_speech_rate(chars_per_sec: float) -> str:
    if chars_per_sec >= 6.0:
        return "fast"
    if chars_per_sec >= 3.0:
        return "medium"
    return "slow"


def classify_energy(rms_dbfs: float | None) -> str:
    if rms_dbfs is None:
        return "unknown"
    if rms_dbfs >= -18:
        return "high"
    if rms_dbfs >= -32:
        return "medium"
    return "low"


def extract_segment_rms_dbfs(ffmpeg: str, source: Path, segments: list[dict]) -> dict[str, float | None]:
    if not segments:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = Path(tmp) / "analysis.wav"
        result = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(source),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-sample_fmt",
                "s16",
                str(wav_path),
            ],
            check=False,
            text=True,
            capture_output=True,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "ffmpeg audio extraction failed")
        with wave.open(str(wav_path), "rb") as handle:
            rate = handle.getframerate()
            frame_count = handle.getnframes()
            raw = handle.readframes(frame_count)
    sample_count = len(raw) // 2
    if sample_count == 0:
        return {segment.get("id", ""): None for segment in segments}
    samples = list(int.from_bytes(raw[index : index + 2], byteorder="little", signed=True) for index in range(0, len(raw), 2))
    values: dict[str, float | None] = {}
    for index, segment in enumerate(segments, start=1):
        start = max(0, int(float(segment.get("start", 0)) * rate))
        end = min(sample_count, int(float(segment.get("end", segment.get("start", 0))) * rate))
        key = segment.get("id", f"s{index:03d}")
        if end <= start:
            values[key] = None
            continue
        window = samples[start:end]
        rms = math.sqrt(sum(sample * sample for sample in window) / len(window))
        values[key] = round(20 * math.log10(rms / 32768), 2) if rms > 0 else -96.0
    return values


def pause_after_segment(segment: dict, silences: list[dict], next_segment: dict | None) -> float:
    end = float(segment.get("end", 0))
    for silence in silences:
        if float(silence.get("start", 0)) >= end - 0.05:
            return round(float(silence.get("duration", 0)), 3)
    if next_segment:
        return round(max(0.0, float(next_segment.get("start", end)) - end), 3)
    return 0.0


def analyze_performance(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    transcript_path = Path(args.transcript).expanduser() if args.transcript else root / "analysis" / "transcript.json"
    if not transcript_path.exists():
        raise FileNotFoundError(f"transcript not found: {transcript_path}")
    transcript = normalize_transcript(json.loads(transcript_path.read_text(encoding="utf-8")))
    audio = read_json_if_exists(root / "analysis" / "audio_events.json")
    source = media_input_path(root, args.input)
    segments = transcript.get("segments", [])
    rms_values: dict[str, float | None] = {}
    if not args.skip_rms:
        if not source.exists():
            raise FileNotFoundError(f"performance audio input not found: {source}")
        ffmpeg = resolve_media_binary(args.ffmpeg, "ffmpeg")
        rms_values = extract_segment_rms_dbfs(ffmpeg, source, segments)

    output_segments = []
    silences = audio.get("silences", [])
    for index, segment in enumerate(segments):
        duration = max(0.001, float(segment.get("duration", 0) or (segment["end"] - segment["start"])))
        chars_per_sec = round(len(segment.get("text", "").replace(" ", "")) / duration, 2)
        segment_id = segment.get("id", f"s{index + 1:03d}")
        pause_after = pause_after_segment(segment, silences, segments[index + 1] if index + 1 < len(segments) else None)
        rms_dbfs = rms_values.get(segment_id)
        speech_rate = classify_speech_rate(chars_per_sec)
        energy = classify_energy(rms_dbfs)
        tags = []
        if index == 0 and speech_rate in {"medium", "fast"}:
            tags.append("hook_energy")
        if pause_after >= 0.18:
            tags.append("pause_after")
        if speech_rate == "fast":
            tags.append("fast_delivery")
        if speech_rate == "slow":
            tags.append("slow_reveal")
        if energy == "high":
            tags.append("high_energy")
        if energy == "low":
            tags.append("low_energy")
        if pause_after >= 0.25 or energy == "high":
            tags.append("possible_punchline")
        output_segments.append(
            {
                "id": segment_id,
                "start": segment["start"],
                "end": segment["end"],
                "duration": round(duration, 3),
                "text": segment.get("text", ""),
                "chars_per_sec": chars_per_sec,
                "speech_rate": speech_rate,
                "rms_dbfs": rms_dbfs,
                "energy": energy,
                "pause_after": pause_after,
                "edit_tags": sorted(set(tags)),
            }
        )

    output = {
        "version": "0.1",
        "source": relative_to_root(root, source) if source.exists() else "",
        "transcript": relative_to_root(root, transcript_path),
        "generated_at": utc_now(),
        "segments": output_segments,
        "notes": [
            "This is an edit signal map, not a reliable emotion classifier.",
            "Use tags as cut/caption hints and keep human approval before timeline changes.",
        ],
    }
    path = root / "analysis" / "performance_map.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def dedupe_times(times: list[tuple[float, str, int | None]], duration: float | None = None) -> list[tuple[float, str, int | None]]:
    seen: set[float] = set()
    output = []
    for time_value, reason, scene_index in sorted(times, key=lambda item: item[0]):
        if duration is not None and time_value >= max(0.0, duration - 0.05):
            continue
        rounded = round(max(0.0, time_value), 3)
        if rounded in seen:
            continue
        seen.add(rounded)
        output.append((rounded, reason, scene_index))
    return output


def sample_frames(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    source = media_input_path(root, args.input)
    scene_map = read_json_if_exists(root / "analysis" / "scene_map.json")
    duration = scene_map.get("duration")
    times: list[tuple[float, str, int | None]] = []
    for scene in scene_map.get("scenes", []):
        times.append((float(scene.get("start", 0)), "scene_start", scene.get("index")))
    if duration:
        cursor = 0.0
        while cursor < max(0.0, float(duration) - 0.05):
            times.append((cursor, "interval", None))
            cursor += float(args.interval)
    if not times:
        times.append((0.0, "fallback", None))
    frame_dir = root / "analysis" / "frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for index, (time_value, reason, scene_index) in enumerate(dedupe_times(times, duration), start=1):
        filename = f"frame_{int(time_value * 1000):06d}.jpg"
        path = frame_dir / filename
        frames.append(
            {
                "index": index,
                "time": time_value,
                "image": relative_to_root(root, path),
                "reason": reason,
                "scene_index": scene_index,
            }
        )
    if not args.dry_run:
        if not source.exists():
            raise FileNotFoundError(f"frame sampling input not found: {source}")
        ffmpeg = resolve_media_binary(args.ffmpeg, "ffmpeg")
        for frame in frames:
            result = subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-ss",
                    str(frame["time"]),
                    "-i",
                    str(source),
                    "-vf",
                    "scale=540:-1:flags=lanczos,format=yuvj420p",
                    "-frames:v",
                    "1",
                    "-q:v",
                    "3",
                    str(root / frame["image"]),
                ],
                check=False,
                text=True,
                capture_output=True,
            )
            if result.returncode != 0:
                raise RuntimeError(result.stderr.strip() or f"ffmpeg failed while sampling frame {frame['time']}")
    output = {
        "version": "0.1",
        "source": relative_to_root(root, source),
        "generated_at": utc_now(),
        "dry_run": bool(args.dry_run),
        "frames": frames,
    }
    path = root / "analysis" / "frame_index.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    print(f"- frames: {len(frames)}")
    return 0


def normalize_visual_semantics(raw: dict, root: Path) -> dict:
    frames = []
    for index, frame in enumerate(raw.get("frames", []), start=1):
        frames.append(
            {
                "index": frame.get("index", index),
                "time": round(float(frame.get("time", 0)), 3),
                "image": frame.get("image", ""),
                "summary": frame.get("summary", ""),
                "proof_tags": frame.get("proof_tags", []),
                "edit_value": round(float(frame.get("edit_value", 0)), 2),
                "privacy_risk": frame.get("privacy_risk", "unknown"),
            }
        )
    return {
        "version": raw.get("version", "0.1"),
        "provider": raw.get("provider", "manual-template"),
        "generated_at": raw.get("generated_at", utc_now()),
        "frames": frames,
        "notes": raw.get("notes", []),
    }


def analyze_visuals(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    frame_index_path = root / "analysis" / "frame_index.json"
    if not frame_index_path.exists():
        raise FileNotFoundError(f"frame index not found: {frame_index_path}")
    frame_index = json.loads(frame_index_path.read_text(encoding="utf-8"))
    output_path = root / "analysis" / "visual_semantics.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.provider == "manual":
        raw = {
            "version": "0.1",
            "provider": "manual-template",
            "generated_at": utc_now(),
            "frames": [
                {
                    "index": frame.get("index", index),
                    "time": frame.get("time", 0),
                    "image": frame.get("image", ""),
                    "summary": "",
                    "proof_tags": [],
                    "edit_value": 0,
                    "privacy_risk": "unknown",
                }
                for index, frame in enumerate(frame_index.get("frames", []), start=1)
            ],
            "notes": [
                "Fill summary, proof_tags, edit_value, and privacy_risk before using visual evidence for final cuts."
            ],
        }
        output_path.write_text(json.dumps(normalize_visual_semantics(raw, root), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {output_path}")
        return 0

    if args.provider != "external":
        raise ValueError(f"unsupported visual analysis provider: {args.provider}")
    if not args.command:
        raise ValueError("--command is required for --provider external")
    command = args.command.format(input=str(frame_index_path), output=str(output_path))
    result = subprocess.run(shlex.split(command), check=False, text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "external visual analysis command failed")
    if not output_path.exists():
        raise FileNotFoundError(f"external visual analysis did not write {output_path}")
    normalized = normalize_visual_semantics(json.loads(output_path.read_text(encoding="utf-8")), root)
    normalized["provider"] = "external"
    output_path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output_path}")
    return 0


def build_style_recipe(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    reference_dir = root / "reference-dna"
    references = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(reference_dir.glob("*.json"))]
    if not references:
        raise FileNotFoundError("no reference DNA files found")
    archetypes = [reference.get("archetype", "other") for reference in references]
    primary = max(set(archetypes), key=archetypes.count)
    transferable = []
    do_not_copy = []
    caption_density = []
    cut_density = []
    for reference in references:
        transferable.extend(reference.get("transferable_decisions", []))
        do_not_copy.extend(reference.get("do_not_copy", []))
        edit = reference.get("edit", {})
        if edit.get("caption_density"):
            caption_density.append(edit["caption_density"])
        if edit.get("cut_density"):
            cut_density.append(edit["cut_density"])
    recipe = {
        "version": "0.1",
        "generated_at": utc_now(),
        "references": [reference.get("id", "") for reference in references],
        "primary_archetype": primary,
        "rules": {
            "hook": {
                "max_seconds": 2.0,
                "requires_visual_proof": primary in {"pain-to-proof", "build-breakdown", "maker-process"},
                "caption_density": caption_density[0] if caption_density else "low",
            },
            "rhythm": {
                "first_cut_before": 1.5,
                "proof_hold_min": 1.2,
                "dead_air_max": 0.35,
                "cut_density": cut_density[0] if cut_density else "variable",
            },
            "voice": {
                "opening_energy": "urgent" if primary in {"pain-to-proof", "build-breakdown"} else "clear",
                "reveal_energy": "lower",
            },
        },
        "transferable_decisions": sorted(set(item for item in transferable if item)),
        "do_not_copy": sorted(set(item for item in do_not_copy if item)),
    }
    path = root / "edit" / "style_recipe.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def approve_cuts(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    suggestions_path = root / "edit" / "cut_suggestions.json"
    if not suggestions_path.exists():
        raise FileNotFoundError(f"cut suggestions not found: {suggestions_path}")
    suggestions = json.loads(suggestions_path.read_text(encoding="utf-8"))
    requested_times = {round(float(value), 3) for value in args.times} if args.times else set()
    approved = []
    rejected = []
    for item in suggestions.get("candidates", []):
        time_value = round(float(item.get("time", 0)), 3)
        selected = args.all or time_value in requested_times or float(item.get("score", 0)) >= args.min_score
        decision = {
            "time": time_value,
            "action": "cut",
            "timeline_effect": args.effect,
            "reason": item.get("reason", ""),
            "evidence": item.get("evidence", ""),
            "source": item.get("source", ""),
            "score": item.get("score", 0),
        }
        if selected:
            approved.append(decision)
        else:
            rejected.append({"time": time_value, "reason": "not selected", "source_reason": item.get("reason", "")})
    output = {
        "version": "0.1",
        "generated_at": utc_now(),
        "source": "edit/cut_suggestions.json",
        "approved": approved,
        "rejected": rejected,
    }
    path = root / "edit" / "approved_cuts.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    print(f"- approved: {len(approved)}")
    return 0


def apply_cuts(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    timeline_path = root / "edit" / "timeline.json"
    approved_path = root / "edit" / "approved_cuts.json"
    if not timeline_path.exists():
        raise FileNotFoundError(f"timeline not found: {timeline_path}")
    if not approved_path.exists():
        raise FileNotFoundError(f"approved cuts not found: {approved_path}")
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    approved = json.loads(approved_path.read_text(encoding="utf-8"))
    snapshot_path = root / "edit" / "timeline.previous.json"
    snapshot_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    decisions = sorted(approved.get("approved", []), key=lambda item: item.get("time", 0))
    timeline["edit_decisions"] = decisions
    timeline["visual_cuts"] = [
        {
            "time": item.get("time", 0),
            "effect": item.get("timeline_effect", "scene_change"),
            "reason": item.get("reason", ""),
            "source": item.get("source", ""),
        }
        for item in decisions
    ]
    timeline["updated_at"] = utc_now()
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {timeline_path}")
    print(f"Wrote {snapshot_path}")
    print(f"- applied cuts: {len(decisions)}")
    return 0


def review_render(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    timeline_path = root / "edit" / "timeline.json"
    if not timeline_path.exists():
        raise FileNotFoundError(f"timeline not found: {timeline_path}")
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    events = timeline.get("events", [])
    visual = read_json_if_exists(root / "analysis" / "visual_semantics.json")
    performance = read_json_if_exists(root / "analysis" / "performance_map.json")
    approved = read_json_if_exists(root / "edit" / "approved_cuts.json")
    render_path = media_input_path(root, args.input) if args.input else root / timeline.get("output", "renders/draft_reel.mp4")
    render_duration = None
    if not args.metadata_only:
        if not render_path.exists():
            raise FileNotFoundError(f"render not found: {render_path}")
        render_duration = probe_duration(resolve_media_binary(args.ffprobe, "ffprobe"), render_path)
    first_start = min([float(event.get("start", 0)) for event in events], default=0.0)
    total_duration = max([float(event.get("start", 0)) + float(event.get("duration", 0)) for event in events], default=0.0)
    proof_frames = [frame for frame in visual.get("frames", []) if frame.get("proof_tags") or frame.get("edit_value", 0) >= 0.6]
    dead_air_tags = [
        segment for segment in performance.get("segments", []) if float(segment.get("pause_after", 0)) > 0.45
    ]
    criteria = [
        score_item(
            "hook_delay",
            4 if first_start <= 0.35 else 2,
            f"first event starts at {round(first_start, 3)}s",
            "Move the first spoken beat closer to the first frame.",
        ),
        score_item(
            "duration",
            4 if 8 <= total_duration <= 60 else 3 if total_duration > 0 else 1,
            f"timeline duration is {round(total_duration, 3)}s",
            "Keep the draft in the short-form range unless this is a deliberate long reel.",
        ),
        score_item(
            "proof_visibility",
            4 if proof_frames else 2,
            f"{len(proof_frames)} proof-oriented frames detected",
            "Add or tag frames that show real UI, logs, before/after, or result proof.",
        ),
        score_item(
            "dead_air",
            4 if not dead_air_tags else 2,
            f"{len(dead_air_tags)} long pauses detected",
            "Cut or intentionally hold long pauses.",
        ),
        score_item(
            "approved_cuts",
            4 if approved.get("approved") else 2,
            f"{len(approved.get('approved', []))} approved cut decisions",
            "Approve useful cut suggestions before final render.",
        ),
    ]
    average = round(sum(item["score"] for item in criteria) / len(criteria), 2)
    status = "ready-for-publish-check" if average >= 3.5 else "needs-revision"
    output = {
        "version": "0.1",
        "generated_at": utc_now(),
        "status": status,
        "average_score": average,
        "render": relative_to_root(root, render_path),
        "render_duration": render_duration,
        "criteria": criteria,
        "next_actions": [item["action"] for item in criteria if item["score"] < 4],
    }
    path = root / "reviews" / "render_review.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    print(f"Status: {status} ({average}/5)")
    return 0


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def new_reference(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    slug = slugify(args.slug or args.name)
    path = root / "reference-dna" / f"{slug}.json"
    if path.exists() and not args.force:
        raise FileExistsError(f"reference already exists: {path}")

    body = {
        "version": "0.1",
        "id": slug,
        "source": {
            "title": args.name,
            "url": args.source or "",
            "platform": args.platform,
            "creator": "",
            "observed_date": args.observed_date or utc_now()[:10],
            "access": "public-or-user-provided",
        },
        "archetype": args.archetype,
        "fit_for_builder_channel": "unrated",
        "first_frame": {
            "visual_promise": "",
            "text_overlay": "",
            "proof_signal": "",
        },
        "hook": {
            "spoken_or_implied": "",
            "why_it_stops": "",
            "risk_if_copied": "",
        },
        "structure": [
            {
                "time_range": "0.0-2.0",
                "beat": "hook",
                "intent": "",
                "visual": "",
                "caption_role": "",
                "voice_energy": "",
            },
            {
                "time_range": "2.0-8.0",
                "beat": "tension",
                "intent": "",
                "visual": "",
                "caption_role": "",
                "voice_energy": "",
            },
            {
                "time_range": "8.0-end",
                "beat": "proof_or_turn",
                "intent": "",
                "visual": "",
                "caption_role": "",
                "voice_energy": "",
            },
        ],
        "edit": {
            "cut_density": "",
            "caption_density": "",
            "sound_design": "",
            "transitions": "",
            "thumbnail_logic": "",
        },
        "transferable_decisions": [],
        "do_not_copy": [],
        "adaptation_for_builder_channel": [],
        "notes": "",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def read_optional_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def nonempty_cell_rows(markdown_table: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in markdown_table.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or "---" in stripped:
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if cells:
            rows.append(cells)
    return rows


def filled_template_markers(text: str, labels: list[str]) -> int:
    count = 0
    for label in labels:
        match = re.search(rf"{re.escape(label)}\s*:\s*(.+)", text, flags=re.IGNORECASE)
        if match and match.group(1).strip():
            count += 1
    return count


def score_item(name: str, score: int, evidence: str, action: str) -> dict:
    return {
        "name": name,
        "score": max(0, min(5, score)),
        "evidence": evidence,
        "action": action,
    }


def review_plan(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    brief = read_optional_text(root / "brief.md")
    draft = read_optional_text(root / "script" / "draft.md")
    storyboard = read_optional_text(root / "edit" / "storyboard.md")
    thumbnail = read_optional_text(root / "edit" / "thumbnail_plan.md")
    reference_files = sorted((root / "reference-dna").glob("*.json")) if (root / "reference-dna").exists() else []

    voice_rows = read_voice_plan(root / "voice" / "voice_plan.csv") if (root / "voice" / "voice_plan.csv").exists() else []
    timeline_path = root / "edit" / "timeline.json"
    timeline = json.loads(timeline_path.read_text(encoding="utf-8")) if timeline_path.exists() else {}

    draft_rows = nonempty_cell_rows(draft)
    storyboard_rows = nonempty_cell_rows(storyboard)
    hook_rows = [row for row in draft_rows if row and row[0].lower() == "hook"]
    filled_script_rows = [row for row in draft_rows if len(row) >= 2 and row[0].lower() != "beat" and row[1]]
    proof_terms = ["proof", "result", "demo", "screen", "log", "before", "after", "ui", "화면", "로그", "결과", "데모"]
    builder_terms = ["build", "made", "code", "app", "system", "automation", "만들", "코드", "앱", "시스템", "자동화"]

    joined_plan = "\n".join([brief, draft, storyboard, thumbnail]).lower()
    unique_emotions = {row.emotion for row in voice_rows if row.emotion}

    scores = [
        score_item(
            "hook",
            4 if hook_rows and len(hook_rows[0]) >= 2 and hook_rows[0][1] else 1,
            "Hook row is filled" if hook_rows and len(hook_rows[0]) >= 2 and hook_rows[0][1] else "Hook row is empty or missing",
            "Write the first spoken line and first-frame promise before recording.",
        ),
        score_item(
            "flow",
            4 if len(filled_script_rows) >= 4 and len(storyboard_rows) >= 4 else 2,
            f"{len(filled_script_rows)} script rows and {len(storyboard_rows)} storyboard rows detected",
            "Keep only beats that move from tension to proof; remove explanatory filler.",
        ),
        score_item(
            "value",
            4 if filled_template_markers(brief, ["What I made", "Why a viewer should care in the first 2 seconds"]) >= 2 else 2,
            "Brief has core value fields filled" if filled_template_markers(brief, ["What I made", "Why a viewer should care in the first 2 seconds"]) >= 2 else "Brief value fields are still sparse",
            "State the concrete viewer payoff in one sentence.",
        ),
        score_item(
            "trend",
            4 if reference_files else 1,
            f"{len(reference_files)} reference DNA files found",
            "Analyze at least one reference by decisions, not by copying its full template.",
        ),
        score_item(
            "proof",
            4 if any(term in joined_plan for term in proof_terms) else 1,
            "Plan mentions proof-oriented visual material" if any(term in joined_plan for term in proof_terms) else "No proof-oriented visual language detected",
            "Add screen recording, terminal, UI, metric, or before/after evidence.",
        ),
        score_item(
            "originality",
            4 if reference_files and "what not to copy" in read_optional_text(root / "references.md").lower() else 2,
            "Reference boundary exists" if reference_files else "No structured reference boundary yet",
            "Write what to borrow and what not to copy for every reference.",
        ),
        score_item(
            "voice_performance",
            4 if len(unique_emotions) >= 2 and voice_rows else 2,
            f"{len(voice_rows)} voice rows and {len(unique_emotions)} emotion labels detected",
            "Use at least two intentional emotion states across the voice stems.",
        ),
        score_item(
            "edit_feasibility",
            4 if timeline and len(timeline.get("events", [])) == len(voice_rows) and voice_rows else 2,
            "Timeline events match voice rows" if timeline and len(timeline.get("events", [])) == len(voice_rows) and voice_rows else "Timeline is missing or not aligned with voice rows",
            "Run make-timeline after the voice plan is stable.",
        ),
        score_item(
            "builder_identity_fit",
            4 if any(term in joined_plan for term in builder_terms) else 2,
            "Plan contains builder/developer language" if any(term in joined_plan for term in builder_terms) else "Builder identity is not explicit yet",
            "Tie the reel to a thing you built, a tradeoff, or a working proof.",
        ),
    ]

    blockers = [item for item in scores if item["score"] <= 1]
    average = round(sum(item["score"] for item in scores) / len(scores), 2)
    status = "ready-for-recording" if not blockers and average >= 3.5 else "needs-revision"
    report = {
        "version": "0.1",
        "project": str(root),
        "generated_at": utc_now(),
        "status": status,
        "average_score": average,
        "criteria": scores,
        "blockers": [item["name"] for item in blockers],
        "next_actions": [item["action"] for item in scores if item["score"] < 4][:5],
    }
    output = root / "reviews" / "reel_review.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}")
    print(f"Status: {status} ({average}/5)")
    return 0


def seconds_to_ass_time(seconds: float) -> str:
    total_centis = round(seconds * 100)
    centis = total_centis % 100
    total_seconds = total_centis // 100
    secs = total_seconds % 60
    total_minutes = total_seconds // 60
    minutes = total_minutes % 60
    hours = total_minutes // 60
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def build_ass(rows: Iterable[dict], path: Path) -> None:
    body = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,78,&H00FFFFFF,&H000000FF,&H00111111,&H99000000,-1,0,0,0,100,100,0,0,1,5,2,2,72,72,220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for row in rows:
        lines.append(
            "Dialogue: 0,{start},{end},Default,,0,0,0,,{text}".format(
                start=seconds_to_ass_time(row["start"]),
                end=seconds_to_ass_time(row["start"] + row["duration"]),
                text=ass_escape(row["caption"]),
            )
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body + "\n".join(lines) + "\n", encoding="utf-8")


def make_timeline(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    voice_plan = root / "voice" / "voice_plan.csv"
    rows = read_voice_plan(voice_plan)
    cursor = float(args.start)
    events = []
    for line in rows:
        events.append(
            {
                "id": line.id,
                "start": round(cursor, 3),
                "duration": line.target_sec,
                "caption": line.text,
                "voice": f"voice/stems/{line.filename}",
                "speaker": line.speaker,
                "backend": line.backend,
                "emotion": line.emotion,
                "delivery": line.delivery,
                "notes": line.notes,
                "visual": "source-video",
            }
        )
        cursor += line.target_sec + float(args.gap)

    timeline = {
        "version": "0.1",
        "source_video": "assets/source-video/source.mp4",
        "captions": "edit/captions.ass",
        "output": "renders/draft_reel.mp4",
        "video": {
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "source_audio_volume": 0.18,
            "fit": "scale_crop_center",
        },
        "audio": {
            "voice_volume": 1.0,
            "limiter": True,
        },
        "events": events,
    }
    timeline_path = root / "edit" / "timeline.json"
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    build_ass(events, root / "edit" / "captions.ass")
    print(f"Wrote {timeline_path}")
    print(f"Wrote {root / 'edit' / 'captions.ass'}")
    return 0


def has_audio_stream(ffprobe: str, source: Path) -> bool:
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=index",
            "-of",
            "csv=p=0",
            str(source),
        ],
        check=False,
        text=True,
        capture_output=True,
    )
    return result.returncode == 0 and bool(result.stdout.strip())


def resolve_media_binary(requested: str, binary_name: str) -> str:
    if requested == binary_name:
        full_binary = HOMEBREW_FFMPEG_FULL_BIN / binary_name
        if full_binary.exists():
            return str(full_binary)
    return shutil.which(requested) or requested


def binary_version(binary: str) -> tuple[int, str, str]:
    result = subprocess.run([binary, "-version"], text=True, capture_output=True, check=False)
    first_line = result.stdout.splitlines()[0] if result.stdout else binary
    return result.returncode, first_line, result.stderr.strip()


def ffmpeg_has_filter(ffmpeg: str, filter_name: str) -> bool:
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-filters"],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return False
    needle = f" {filter_name} "
    return any(needle in line for line in result.stdout.splitlines())


def quote_args(args: list[str]) -> str:
    import shlex

    return " ".join(shlex.quote(arg) for arg in args)


def quote_filter_value(value: str) -> str:
    # FFmpeg filter option parsing is not shell parsing. Single-quote the path
    # inside the filtergraph so spaces in local project paths remain valid.
    escaped = value.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def build_ffmpeg_command(root: Path, timeline: dict, ffmpeg: str, ffprobe: str | None) -> list[str]:
    source = root / timeline["source_video"]
    captions = root / timeline["captions"]
    output = root / timeline["output"]
    events = timeline.get("events", [])
    audio_inputs = [root / event["voice"] for event in events]

    missing = [path for path in [source, captions, *audio_inputs] if not path.exists()]
    if missing:
        raise FileNotFoundError("missing render inputs: " + ", ".join(str(path) for path in missing))

    command = [ffmpeg, "-y", "-i", str(source)]
    for path in audio_inputs:
        command.extend(["-i", str(path)])

    video = timeline["video"]
    video_filter = (
        f"scale={video['width']}:{video['height']}:force_original_aspect_ratio=increase,"
        f"crop={video['width']}:{video['height']},setsar=1,"
        f"subtitles=filename={quote_filter_value(str(captions))}"
    )

    filter_parts = [f"[0:v]{video_filter}[vout]"]
    amix_labels = []
    source_audio_volume = float(video.get("source_audio_volume", 0.18))
    include_source_audio = ffprobe is None or has_audio_stream(ffprobe, source)
    if include_source_audio:
        filter_parts.append(f"[0:a]volume={source_audio_volume}[a0]")
        amix_labels.append("[a0]")

    for index, event in enumerate(events, start=1):
        delay_ms = max(0, round(float(event["start"]) * 1000))
        label = f"a{index}"
        filter_parts.append(f"[{index}:a]adelay={delay_ms}|{delay_ms},volume=1.0[{label}]")
        amix_labels.append(f"[{label}]")

    if not amix_labels:
        raise ValueError("timeline has no audio inputs")
    filter_parts.append(
        "".join(amix_labels)
        + f"amix=inputs={len(amix_labels)}:duration=longest:dropout_transition=0,alimiter=limit=0.95[aout]"
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    command.extend(
        [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-r",
            str(video.get("fps", 30)),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(output),
        ]
    )
    return command


def render(args: argparse.Namespace) -> int:
    root = project_path(args.project)
    timeline_path = root / "edit" / "timeline.json"
    if not timeline_path.exists():
        raise FileNotFoundError(f"timeline not found: {timeline_path}")
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))

    ffmpeg = resolve_media_binary(args.ffmpeg, "ffmpeg")
    ffprobe = resolve_media_binary(args.ffprobe, "ffprobe")
    command = build_ffmpeg_command(root, timeline, ffmpeg, ffprobe)
    command_path = root / "renders" / "ffmpeg_command.sh"
    command_path.parent.mkdir(parents=True, exist_ok=True)
    command_path.write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + quote_args(command) + "\n", encoding="utf-8")
    command_path.chmod(0o755)
    print(f"Wrote {command_path}")

    if args.dry_run:
        print(quote_args(command))
        return 0

    result = subprocess.run(command, check=False)
    return result.returncode


def ffmpeg_check(args: argparse.Namespace) -> int:
    errors = []
    resolved_ffmpeg = resolve_media_binary(args.ffmpeg, "ffmpeg")
    resolved_ffprobe = resolve_media_binary(args.ffprobe, "ffprobe")
    for label, binary in [("ffmpeg", resolved_ffmpeg), ("ffprobe", resolved_ffprobe)]:
        path = Path(binary)
        if not path.exists() and not shutil.which(binary):
            errors.append(f"{label} not found: {binary}")
            continue
        returncode, first_line, stderr = binary_version(binary)
        if returncode != 0:
            errors.append(f"{label} exists at {binary} but failed: {stderr}")
        else:
            print(f"OK: {binary} -> {first_line}")
    if not errors and not ffmpeg_has_filter(resolved_ffmpeg, "subtitles"):
        errors.append(
            f"{resolved_ffmpeg} runs but lacks the subtitles filter; install ffmpeg-full or pass --ffmpeg to a libass-enabled build"
        )
    if errors:
        print("FFMPEG_PREFLIGHT_FAILED")
        for error in errors:
            print(f"- {error}")
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="reels-studio")
    sub = parser.add_subparsers(required=True)

    init = sub.add_parser("init", help="create a local reel project workspace")
    init.add_argument("project")
    init.add_argument("--title")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=init_project)

    validate = sub.add_parser("validate", help="validate planning files and media readiness")
    validate.add_argument("project")
    validate.set_defaults(func=validate_project)

    reference = sub.add_parser("new-reference", help="create a reference DNA analysis template")
    reference.add_argument("project")
    reference.add_argument("--name", required=True)
    reference.add_argument("--source", default="")
    reference.add_argument("--platform", default="unknown")
    reference.add_argument("--archetype", default="other", choices=REFERENCE_ARCHETYPES)
    reference.add_argument("--observed-date")
    reference.add_argument("--slug")
    reference.add_argument("--force", action="store_true")
    reference.set_defaults(func=new_reference)

    review = sub.add_parser("review-plan", help="score a reel plan before recording or rendering")
    review.add_argument("project")
    review.set_defaults(func=review_plan)

    transcript = sub.add_parser("transcribe", help="create or import analysis/transcript.json")
    transcript.add_argument("project")
    transcript.add_argument("--input")
    transcript.add_argument("--provider", default="manual", choices=["manual", "external", "faster-whisper"])
    transcript.add_argument("--language", default="ko")
    transcript.add_argument("--from-json")
    transcript.add_argument("--model", default="small")
    transcript.add_argument("--device", default="auto")
    transcript.add_argument("--compute-type", default="default")
    transcript.add_argument(
        "--command",
        help="external command with {input}, {output}, and {language} placeholders; writes transcript JSON",
    )
    transcript.set_defaults(func=transcribe)

    audio = sub.add_parser("analyze-audio", help="detect pauses and audio edit candidates")
    audio.add_argument("project")
    audio.add_argument("--input")
    audio.add_argument("--transcript")
    audio.add_argument("--noise", default="-35dB")
    audio.add_argument("--min-silence", default=0.18, type=float)
    audio.add_argument("--no-silence", action="store_true")
    audio.add_argument("--ffmpeg", default="ffmpeg")
    audio.add_argument("--ffprobe", default="ffprobe")
    audio.set_defaults(func=analyze_audio)

    scenes = sub.add_parser("analyze-scenes", help="detect source video scene boundaries")
    scenes.add_argument("project")
    scenes.add_argument("--input")
    scenes.add_argument("--threshold", default=0.35, type=float)
    scenes.add_argument("--ffmpeg", default="ffmpeg")
    scenes.add_argument("--ffprobe", default="ffprobe")
    scenes.set_defaults(func=analyze_scenes)

    cuts = sub.add_parser("suggest-cuts", help="combine transcript, audio, and scene analysis into cut candidates")
    cuts.add_argument("project")
    cuts.add_argument("--max-candidates", default=24, type=int)
    cuts.set_defaults(func=suggest_cuts)

    performance = sub.add_parser("analyze-performance", help="map transcript/audio timing into edit performance signals")
    performance.add_argument("project")
    performance.add_argument("--input")
    performance.add_argument("--transcript")
    performance.add_argument("--skip-rms", action="store_true")
    performance.add_argument("--ffmpeg", default="ffmpeg")
    performance.set_defaults(func=analyze_performance)

    frames = sub.add_parser("sample-frames", help="sample representative frames for visual review")
    frames.add_argument("project")
    frames.add_argument("--input")
    frames.add_argument("--interval", default=1.0, type=float)
    frames.add_argument("--dry-run", action="store_true")
    frames.add_argument("--ffmpeg", default="ffmpeg")
    frames.set_defaults(func=sample_frames)

    visuals = sub.add_parser("analyze-visuals", help="create or import visual semantics for sampled frames")
    visuals.add_argument("project")
    visuals.add_argument("--provider", default="manual", choices=["manual", "external"])
    visuals.add_argument("--command", help="external command with {input} frame index and {output} visual JSON")
    visuals.set_defaults(func=analyze_visuals)

    recipe = sub.add_parser("build-style-recipe", help="turn reference DNA into edit rules for this reel")
    recipe.add_argument("project")
    recipe.set_defaults(func=build_style_recipe)

    approve = sub.add_parser("approve-cuts", help="approve selected cut suggestions before timeline changes")
    approve.add_argument("project")
    approve.add_argument("--all", action="store_true")
    approve.add_argument("--times", nargs="*", type=float)
    approve.add_argument("--min-score", default=1.01, type=float)
    approve.add_argument("--effect", default="scene_change")
    approve.set_defaults(func=approve_cuts)

    apply = sub.add_parser("apply-cuts", help="apply approved cut decisions to timeline metadata")
    apply.add_argument("project")
    apply.set_defaults(func=apply_cuts)

    timeline = sub.add_parser("make-timeline", help="create edit/timeline.json and edit/captions.ass")
    timeline.add_argument("project")
    timeline.add_argument("--start", default=0.2, type=float)
    timeline.add_argument("--gap", default=0.08, type=float)
    timeline.set_defaults(func=make_timeline)

    render_cmd = sub.add_parser("render", help="write or execute a local FFmpeg render command")
    render_cmd.add_argument("project")
    render_cmd.add_argument("--dry-run", action="store_true", default=False)
    render_cmd.add_argument("--ffmpeg", default="ffmpeg")
    render_cmd.add_argument("--ffprobe", default="ffprobe")
    render_cmd.set_defaults(func=render)

    render_review = sub.add_parser("review-render", help="review timeline/render metadata after a draft")
    render_review.add_argument("project")
    render_review.add_argument("--input")
    render_review.add_argument("--metadata-only", action="store_true")
    render_review.add_argument("--ffprobe", default="ffprobe")
    render_review.set_defaults(func=review_render)

    preflight = sub.add_parser("ffmpeg-check", help="check local ffmpeg and ffprobe")
    preflight.add_argument("--ffmpeg", default="ffmpeg")
    preflight.add_argument("--ffprobe", default="ffprobe")
    preflight.set_defaults(func=ffmpeg_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001 - CLI should report concise failures.
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
