import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
import uuid

from jsonschema import Draft202012Validator

from src.analyzer.consistency_validator import validate_report_consistency
from src.analyzer.unified_report_builder import UnifiedReportBuilder


class TestUnifiedReportBuilder(unittest.TestCase):
    def setUp(self):
        self.builder = UnifiedReportBuilder()
        self.source_media = {
            "filename": "sample.mp4",
            "duration": 10.0,
            "file_size": 1024,
            "sha256": "a" * 64,
        }
        self.statuses = {
            "metadata_scanning": "completed",
            "scene_detection": "completed",
        }
        self.started = datetime(
            2026, 11, 27, 10, 0, 0, 123456, tzinfo=timezone.utc
        )
        self.completed = datetime(
            2026, 11, 27, 10, 0, 5, 654321, tzinfo=timezone.utc
        )

    def build(self, **overrides):
        args = {
            "source_media": self.source_media,
            "scenes": [],
            "keyframes": [],
            "statuses": self.statuses,
            "errors": [],
            "analysis_started_at": self.started,
            "analysis_completed_at": self.completed,
        }
        args.update(overrides)
        return self.builder.build(**args)

    def test_builds_minimal_valid_report(self):
        report = self.build(analysis_id=str(uuid.uuid4()))

        self.assertEqual(report["schema_version"], "1.0.0")
        self.assertEqual(report["source_media"], self.source_media)
        self.assertEqual(report["scenes"], [])
        self.assertEqual(report["analysis"]["metadata_scanning"], "completed")
        self.assertEqual(report["analysis"]["scene_detection"], "completed")

    def test_generated_analysis_id_is_lowercase_uuid(self):
        report = self.build()
        self.assertEqual(str(uuid.UUID(report["analysis_id"])), report["analysis_id"])

    def test_explicit_analysis_id_is_reproducible(self):
        analysis_id = "12345678-1234-5678-1234-567812345678"
        first = self.build(analysis_id=analysis_id)
        second = self.build(analysis_id=analysis_id)
        self.assertEqual(first["analysis_id"], second["analysis_id"])

    def test_rejects_noncanonical_analysis_id(self):
        with self.assertRaises(ValueError):
            self.build(analysis_id="12345678123456781234567812345678")

        with self.assertRaises(ValueError):
            self.build(analysis_id="12345678-1234-5678-1234-56781234567A")

    def test_rejects_non_string_analysis_id(self):
        with self.assertRaises(TypeError):
            self.build(analysis_id=123)

    def test_explicit_timestamps_are_reproducible(self):
        first = self.build()
        second = self.build()
        self.assertEqual(first["analysis"]["timestamp"], second["analysis"]["timestamp"])
        self.assertEqual(first["analysis"]["completed_at"], second["analysis"]["completed_at"])

    def test_timestamps_are_formatted_in_utc_with_microseconds(self):
        local_started = datetime(
            2026, 11, 27, 12, 0, 0, 123456,
            tzinfo=timezone(timedelta(hours=2)),
        )
        local_completed = local_started + timedelta(seconds=5)

        report = self.build(
            analysis_started_at=local_started,
            analysis_completed_at=local_completed,
        )

        self.assertEqual(
            report["analysis"]["timestamp"],
            "2026-11-27T10:00:00.123456Z",
        )
        self.assertEqual(
            report["analysis"]["completed_at"],
            "2026-11-27T10:00:05.123456Z",
        )

    def test_rejects_naive_start_datetime(self):
        with self.assertRaises(ValueError):
            self.build(analysis_started_at=datetime(2026, 11, 27, 10, 0, 0))

    def test_rejects_naive_completion_datetime(self):
        with self.assertRaises(ValueError):
            self.build(analysis_completed_at=datetime(2026, 11, 27, 10, 0, 5))

    def test_rejects_start_after_completion(self):
        with self.assertRaises(ValueError):
            self.build(
                analysis_started_at=self.completed,
                analysis_completed_at=self.started,
            )

    def test_rejects_invalid_sha256(self):
        for value in ("abc", "g" * 64, None, 123):
            with self.subTest(value=value):
                source = dict(self.source_media, sha256=value)
                with self.assertRaises(ValueError):
                    self.build(source_media=source)

    def test_allows_source_media_without_sha256(self):
        source = dict(self.source_media)
        del source["sha256"]
        report = self.build(source_media=source)
        self.assertNotIn("sha256", report["source_media"])

    def test_empty_scenes_do_not_change_explicit_statuses(self):
        statuses = {
            "metadata_scanning": "completed",
            "scene_detection": "completed",
        }
        report = self.build(scenes=[], statuses=statuses)
        self.assertEqual(report["analysis"]["scene_detection"], "completed")

    def test_empty_keyframes_are_omitted(self):
        report = self.build(keyframes=[])
        self.assertNotIn("keyframes", report)

    def test_nonempty_keyframes_are_copied(self):
        keyframes = [{
            "id": "kf-1",
            "scene_id": "scene-1",
            "timestamp": 1.0,
            "frame_number": 30,
            "filepath": "frames/frame-1.jpg",
        }]
        report = self.build(keyframes=keyframes)
        self.assertEqual(report["keyframes"], keyframes)

    def test_keyframe_extraction_status_is_omitted(self):
        statuses = dict(self.statuses)
        statuses["keyframe_extraction"] = "completed"
        report = self.build(statuses=statuses)
        self.assertNotIn("keyframe_extraction", report["analysis"])

    def test_analysis_timestamp_alias_is_omitted(self):
        report = self.build()
        self.assertNotIn("analysis_timestamp", report)

    def test_empty_errors_are_omitted(self):
        report = self.build(errors=[])
        self.assertNotIn("errors", report)

    def test_nonempty_errors_are_copied(self):
        errors = [{
            "component": "metadata_scanning",
            "message": "Example failure",
            "timestamp": "2026-11-27T10:00:01.000000Z",
            "severity": "error",
        }]
        report = self.build(errors=errors)
        self.assertEqual(report["errors"], errors)

    def test_failed_status_with_matching_error_passes_consistency(self):
        statuses = dict(self.statuses)
        statuses["metadata_scanning"] = "failed"
        errors = [{
            "component": "metadata_scanning",
            "message": "Scanner failed",
            "timestamp": "2026-11-27T10:00:01.000000Z",
            "severity": "error",
        }]
        report = self.build(statuses=statuses, errors=errors)
        self.assertEqual(validate_report_consistency(report), [])

    def test_not_available_does_not_require_not_executed_entry(self):
        statuses = dict(self.statuses)
        statuses["transcription"] = {"status": "not_available"}
        report = self.build(statuses=statuses)
        self.assertEqual(validate_report_consistency(report), [])

    def test_not_executed_requires_matching_parameter_entry(self):
        statuses = dict(self.statuses)
        statuses["transcription"] = {"status": "not_executed"}
        parameters = {"not_executed": ["whisper_transcription"]}
        report = self.build(statuses=statuses, parameters=parameters)
        self.assertEqual(validate_report_consistency(report), [])

    def test_builder_does_not_mutate_input_data(self):
        statuses = dict(self.statuses)
        parameters = {"not_executed": ["silence_detection"]}
        source = dict(self.source_media)
        report = self.build(
            source_media=source,
            statuses=statuses,
            parameters=parameters,
        )

        report["source_media"]["filename"] = "changed.mp4"
        report["analysis"]["parameters"]["not_executed"].append("whisper_transcription")

        self.assertEqual(source["filename"], "sample.mp4")
        self.assertEqual(parameters["not_executed"], ["silence_detection"])

    def test_requires_mandatory_statuses(self):
        with self.assertRaises(ValueError):
            self.build(statuses={"metadata_scanning": "completed"})

        with self.assertRaises(ValueError):
            self.build(statuses={"scene_detection": "completed"})

    def test_rejects_invalid_container_types(self):
        with self.assertRaises(TypeError):
            self.build(source_media=[])

        with self.assertRaises(TypeError):
            self.build(scenes=[None])

        with self.assertRaises(TypeError):
            self.build(keyframes="not a list")

        with self.assertRaises(TypeError):
            self.build(errors=[None])

        with self.assertRaises(TypeError):
            self.build(parameters=[])

    def test_report_passes_json_schema_without_format_checker(self):
        report = self.build(analysis_id="12345678-1234-5678-1234-567812345678")
        schema_path = (
            Path(__file__).parent.parent
            / "src"
            / "analyzer"
            / "schemas"
            / "analysis_report.v1.schema.json"
        )
        with schema_path.open("r", encoding="utf-8") as schema_file:
            schema = json.load(schema_file)

        Draft202012Validator(schema).validate(report)

    def test_report_passes_consistency_validator(self):
        report = self.build(
            analysis_id="12345678-1234-5678-1234-567812345678"
        )
        self.assertEqual(validate_report_consistency(report), [])


if __name__ == "__main__":
    unittest.main()
