from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reels_studio.cli import (
    build_ffmpeg_command,
    build_scene_map,
    main,
    normalize_transcript,
    parse_scene_showinfo,
    parse_silencedetect,
)


ROOT = Path(__file__).resolve().parents[1]


class ReelsStudioTests(unittest.TestCase):
    def test_plugin_manifest_shape(self) -> None:
        manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "codex-videoedit")
        self.assertEqual(manifest["skills"], "./skills/")
        self.assertIn("Builder Reels Studio", manifest["interface"]["longDescription"])
        self.assertIn("reference DNA", manifest["interface"]["longDescription"])

    def test_reference_examples_are_structured_json(self) -> None:
        required = {
            "version",
            "id",
            "source",
            "archetype",
            "first_frame",
            "hook",
            "structure",
            "edit",
            "transferable_decisions",
            "do_not_copy",
            "adaptation_for_builder_channel",
        }
        for path in sorted((ROOT / "examples" / "reference_dna").glob("*.json")):
            body = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(required.issubset(body.keys()), path)
            self.assertNotIn("instagram.com/p/", json.dumps(body), path)

    def test_schema_files_are_valid_json(self) -> None:
        for path in sorted((ROOT / "schemas").glob("*.schema.json")):
            body = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(body["type"], "object", path)

    def test_init_project_creates_planning_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            exit_code = main(["init", str(project), "--title", "Demo Reel"])
            self.assertEqual(exit_code, 0)
            for relative in [
                "brief.md",
                "raw-lines.md",
                "references.md",
                "script/draft.md",
                "voice/voice_plan.csv",
                "edit/storyboard.md",
                "edit/thumbnail_plan.md",
                "analysis/.gitkeep",
                "reference-dna/.gitkeep",
                "reviews/.gitkeep",
            ]:
                self.assertTrue((project / relative).exists(), relative)

    def test_new_reference_creates_reference_dna_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            exit_code = main(
                [
                    "new-reference",
                    str(project),
                    "--name",
                    "Pain to proof",
                    "--archetype",
                    "pain-to-proof",
                    "--platform",
                    "instagram",
                ]
            )
            self.assertEqual(exit_code, 0)
            reference = json.loads((project / "reference-dna" / "pain-to-proof.json").read_text(encoding="utf-8"))
            self.assertEqual(reference["archetype"], "pain-to-proof")
            self.assertEqual(reference["source"]["platform"], "instagram")
            self.assertIn("do_not_copy", reference)

    def test_make_timeline_generates_json_and_ass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            self.assertEqual(main(["make-timeline", str(project)]), 0)

            timeline = json.loads((project / "edit" / "timeline.json").read_text(encoding="utf-8"))
            self.assertEqual(timeline["video"]["width"], 1080)
            self.assertEqual(timeline["video"]["height"], 1920)
            self.assertEqual(len(timeline["events"]), 3)
            self.assertEqual(timeline["events"][0]["id"], "001")
            self.assertEqual(timeline["events"][0]["start"], 0.2)
            self.assertTrue((project / "edit" / "captions.ass").exists())
            ass = (project / "edit" / "captions.ass").read_text(encoding="utf-8")
            self.assertIn("[Events]", ass)
            self.assertIn("여러분 저 됐어요", ass)

    def test_validate_warns_before_media_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            self.assertEqual(main(["validate", str(project)]), 0)

    def test_review_plan_writes_reel_review_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            self.assertEqual(
                main(
                    [
                        "new-reference",
                        str(project),
                        "--name",
                        "Pain to proof",
                        "--archetype",
                        "pain-to-proof",
                    ]
                ),
                0,
            )
            self.assertEqual(main(["make-timeline", str(project)]), 0)
            self.assertEqual(main(["review-plan", str(project)]), 0)

            report = json.loads((project / "reviews" / "reel_review.json").read_text(encoding="utf-8"))
            self.assertIn(report["status"], ["needs-revision", "ready-for-recording"])
            self.assertEqual(len(report["criteria"]), 9)
            self.assertEqual({item["name"] for item in report["criteria"]}, {
                "hook",
                "flow",
                "value",
                "trend",
                "proof",
                "originality",
                "voice_performance",
                "edit_feasibility",
                "builder_identity_fit",
            })

    def test_parse_silencedetect_output(self) -> None:
        stderr = """
        [silencedetect @ 0x1] silence_start: 1.25
        [silencedetect @ 0x1] silence_end: 1.82 | silence_duration: 0.57
        [silencedetect @ 0x1] silence_start: 4
        [silencedetect @ 0x1] silence_end: 4.45 | silence_duration: 0.45
        """
        silences = parse_silencedetect(stderr)
        self.assertEqual(silences, [
            {"start": 1.25, "end": 1.82, "duration": 0.57},
            {"start": 4.0, "end": 4.45, "duration": 0.45},
        ])

    def test_parse_scene_showinfo_and_build_map(self) -> None:
        stderr = """
        [Parsed_showinfo_1 @ 0x1] n:   0 pts: 15360 pts_time:0.5 pos: -1 fmt:yuv420p
        [Parsed_showinfo_1 @ 0x1] n:   1 pts: 92160 pts_time:3.0 pos: -1 fmt:yuv420p
        [Parsed_showinfo_1 @ 0x1] n:   2 pts: 92160 pts_time:3.0 pos: -1 fmt:yuv420p
        """
        cuts = parse_scene_showinfo(stderr)
        self.assertEqual(cuts, [0.5, 3.0])
        scene_map = build_scene_map(duration=5.0, cut_points=cuts)
        self.assertEqual(scene_map["cut_points"], [0.5, 3.0])
        self.assertEqual(scene_map["scenes"][0]["start"], 0.0)
        self.assertEqual(scene_map["scenes"][1]["start"], 0.5)
        self.assertEqual(scene_map["scenes"][-1]["end"], 5.0)

    def test_suggest_cuts_uses_transcript_audio_and_scene_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            analysis = project / "analysis"
            (analysis / "transcript.json").write_text(
                json.dumps(
                    {
                        "version": "0.1",
                        "segments": [
                            {"start": 0.0, "end": 1.4, "text": "훅입니다"},
                            {"start": 1.5, "end": 3.6, "text": "문제 설명입니다"},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (analysis / "audio_events.json").write_text(
                json.dumps(
                    {
                        "version": "0.1",
                        "silences": [{"start": 1.4, "end": 1.55, "duration": 0.15}],
                        "speech_segments": [],
                        "cut_candidates": [{"time": 1.55, "reason": "pause_after_speech"}],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (analysis / "scene_map.json").write_text(
                json.dumps(
                    {
                        "version": "0.1",
                        "duration": 4.0,
                        "scenes": [
                            {"index": 1, "start": 0.0, "end": 2.0, "duration": 2.0},
                            {"index": 2, "start": 2.0, "end": 4.0, "duration": 2.0},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            self.assertEqual(main(["suggest-cuts", str(project)]), 0)
            suggestions = json.loads((project / "edit" / "cut_suggestions.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(suggestions["candidates"]), 3)
            reasons = {item["reason"] for item in suggestions["candidates"]}
            self.assertIn("transcript_segment_start", reasons)
            self.assertIn("pause_after_speech", reasons)
            self.assertIn("scene_boundary", reasons)

    def test_normalize_transcript_preserves_word_timestamps(self) -> None:
        normalized = normalize_transcript(
            {
                "version": "0.2",
                "provider": "faster-whisper",
                "language": "ko",
                "segments": [
                    {
                        "start": 0,
                        "end": 1.2,
                        "text": "여러분 저 됐어요",
                        "words": [
                            {"start": 0.0, "end": 0.4, "word": "여러분"},
                            {"start": 0.42, "end": 0.6, "word": "저"},
                        ],
                    }
                ],
            }
        )
        self.assertEqual(normalized["version"], "0.2")
        self.assertEqual(normalized["segments"][0]["words"][0]["word"], "여러분")
        self.assertEqual(normalized["segments"][0]["words"][1]["end"], 0.6)

    def test_analyze_performance_creates_edit_tags_from_audio_and_transcript(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            analysis = project / "analysis"
            (analysis / "transcript.json").write_text(
                json.dumps(
                    {
                        "version": "0.2",
                        "segments": [
                            {"id": "s001", "start": 0.0, "end": 1.0, "text": "빠르게 말합니다"},
                            {"id": "s002", "start": 1.3, "end": 3.3, "text": "조금 천천히 말합니다"},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (analysis / "audio_events.json").write_text(
                json.dumps(
                    {
                        "version": "0.1",
                        "duration": 4.0,
                        "silences": [{"start": 1.0, "end": 1.3, "duration": 0.3}],
                        "speech_segments": [],
                        "cut_candidates": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            self.assertEqual(main(["analyze-performance", str(project), "--skip-rms"]), 0)
            performance = json.loads((analysis / "performance_map.json").read_text(encoding="utf-8"))
            self.assertEqual(len(performance["segments"]), 2)
            self.assertIn("pause_after", performance["segments"][0]["edit_tags"])
            self.assertIn(performance["segments"][0]["speech_rate"], ["medium", "fast"])

    def test_approve_and_apply_cuts_updates_timeline_with_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            self.assertEqual(main(["make-timeline", str(project)]), 0)
            (project / "edit" / "cut_suggestions.json").write_text(
                json.dumps(
                    {
                        "version": "0.1",
                        "status": "proposal",
                        "candidates": [
                            {
                                "time": 1.55,
                                "reason": "pause_after_speech",
                                "score": 0.72,
                                "evidence": "pause after hook",
                                "source": "audio",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            self.assertEqual(main(["approve-cuts", str(project), "--all"]), 0)
            self.assertEqual(main(["apply-cuts", str(project)]), 0)
            timeline = json.loads((project / "edit" / "timeline.json").read_text(encoding="utf-8"))
            self.assertEqual(timeline["edit_decisions"][0]["time"], 1.55)
            self.assertTrue((project / "edit" / "timeline.previous.json").exists())

    def test_sample_frames_and_manual_visual_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            (project / "analysis" / "scene_map.json").write_text(
                json.dumps(
                    {
                        "version": "0.1",
                        "duration": 4.0,
                        "scenes": [
                            {"index": 1, "start": 0.0, "end": 2.0, "duration": 2.0},
                            {"index": 2, "start": 2.0, "end": 4.0, "duration": 2.0},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            self.assertEqual(main(["sample-frames", str(project), "--dry-run"]), 0)
            frame_index = json.loads((project / "analysis" / "frame_index.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(frame_index["frames"]), 2)
            self.assertEqual(main(["analyze-visuals", str(project), "--provider", "manual"]), 0)
            visuals = json.loads((project / "analysis" / "visual_semantics.json").read_text(encoding="utf-8"))
            self.assertEqual(visuals["provider"], "manual-template")
            self.assertEqual(len(visuals["frames"]), len(frame_index["frames"]))

    def test_build_style_recipe_from_reference_dna(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            self.assertEqual(
                main(
                    [
                        "new-reference",
                        str(project),
                        "--name",
                        "Pain to proof",
                        "--archetype",
                        "pain-to-proof",
                    ]
                ),
                0,
            )
            reference_path = project / "reference-dna" / "pain-to-proof.json"
            reference = json.loads(reference_path.read_text(encoding="utf-8"))
            reference["edit"]["caption_density"] = "low"
            reference["edit"]["cut_density"] = "fast hook, slower proof"
            reference["transferable_decisions"] = ["show proof before explaining"]
            reference_path.write_text(json.dumps(reference, ensure_ascii=False), encoding="utf-8")

            self.assertEqual(main(["build-style-recipe", str(project)]), 0)
            recipe = json.loads((project / "edit" / "style_recipe.json").read_text(encoding="utf-8"))
            self.assertEqual(recipe["primary_archetype"], "pain-to-proof")
            self.assertIn("show proof before explaining", recipe["transferable_decisions"])

    def test_review_render_uses_timeline_and_render_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "demo"
            self.assertEqual(main(["init", str(project), "--title", "Demo Reel"]), 0)
            self.assertEqual(main(["make-timeline", str(project)]), 0)
            (project / "analysis" / "visual_semantics.json").write_text(
                json.dumps({"version": "0.1", "frames": [{"time": 0.2, "proof_tags": ["terminal"], "edit_value": 0.8}]}),
                encoding="utf-8",
            )

            self.assertEqual(main(["review-render", str(project), "--metadata-only"]), 0)
            review = json.loads((project / "reviews" / "render_review.json").read_text(encoding="utf-8"))
            self.assertIn(review["status"], ["ready-for-publish-check", "needs-revision"])
            self.assertIn("hook_delay", {item["name"] for item in review["criteria"]})

    def test_ffmpeg_command_uses_named_subtitle_filename(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo project"
            self.assertEqual(main(["init", str(root), "--title", "Demo Reel"]), 0)
            self.assertEqual(main(["make-timeline", str(root)]), 0)
            (root / "assets" / "source-video" / "source.mp4").write_bytes(b"placeholder")
            for filename in [
                "001_hook_panic.m4a",
                "002_setup_normal.m4a",
                "003_problem_whisper.m4a",
            ]:
                (root / "voice" / "stems" / filename).write_bytes(b"placeholder")

            timeline = json.loads((root / "edit" / "timeline.json").read_text(encoding="utf-8"))
            command = build_ffmpeg_command(root, timeline, "ffmpeg", None)
            filter_complex = command[command.index("-filter_complex") + 1]
            self.assertIn("subtitles=filename='", filter_complex)
            self.assertIn("demo project/edit/captions.ass", filter_complex)


if __name__ == "__main__":
    unittest.main()
