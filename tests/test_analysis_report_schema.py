import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


SCHEMA_PATH = Path("src/analyzer/schemas/analysis_report.v1.schema.json")
FIXTURE_PATH = Path("tests/fixtures/analysis_example.json")


class TestAnalysisReportSchema(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text())
        cls.fixture = json.loads(FIXTURE_PATH.read_text())

        cls.validator = Draft202012Validator(
            cls.schema,
            format_checker=FormatChecker(),
        )

    def setUp(self):
        self.report = copy.deepcopy(self.fixture)

    def assert_valid(self, report):
        errors = list(self.validator.iter_errors(report))
        self.assertEqual(
            errors,
            [],
            "Expected valid report, got: {}".format(
                [error.message for error in errors]
            ),
        )

    def assert_invalid(self, report):
        self.assertTrue(
            list(self.validator.iter_errors(report)),
            "Expected report to fail schema validation",
        )

    def test_schema_structure_is_valid(self):
        Draft202012Validator.check_schema(self.schema)

    def test_fixture_is_valid(self):
        self.assert_valid(self.report)

    def test_common_statuses_are_valid(self):
        for status in (
            "completed",
            "failed",
            "not_available",
            "not_executed",
        ):
            with self.subTest(status=status):
                self.report["analysis"]["metadata_scanning"] = status
                self.assert_valid(self.report)

    def test_obsolete_common_statuses_are_rejected(self):
        for status in ("not_processed", "in_progress"):
            with self.subTest(status=status):
                self.report["analysis"]["metadata_scanning"] = status
                self.assert_invalid(self.report)

    def test_no_speech_is_valid_for_transcription(self):
        self.report["analysis"]["transcription"]["status"] = "no_speech"
        self.assert_valid(self.report)

    def test_no_speech_is_rejected_for_other_stages(self):
        self.report["analysis"]["metadata_scanning"] = "no_speech"
        self.assert_invalid(self.report)

    def test_obsolete_transcription_statuses_are_rejected(self):
        for status in ("not_processed", "in_progress"):
            with self.subTest(status=status):
                self.report["analysis"]["transcription"]["status"] = status
                self.assert_invalid(self.report)

    def test_unknown_transcription_status_is_rejected(self):
        self.report["analysis"]["transcription"]["status"] = "unknown"
        self.assert_invalid(self.report)

    def test_analysis_timestamp_fields_are_required(self):
        for field in ("timestamp", "completed_at"):
            with self.subTest(field=field):
                report = copy.deepcopy(self.report)
                del report["analysis"][field]
                self.assert_invalid(report)

    def test_analysis_timestamp_fields_must_be_strings(self):
        for field in ("timestamp", "completed_at"):
            with self.subTest(field=field):
                report = copy.deepcopy(self.report)
                report["analysis"][field] = 123
                self.assert_invalid(report)

    def test_metadata_scanning_error_component_is_valid(self):
        self.report["errors"].append({
            "component": "metadata_scanning",
            "message": "Test error",
            "timestamp": "2026-11-21T15:32:10Z",
        })
        self.assert_valid(self.report)

    def test_legacy_media_scanning_error_component_is_rejected(self):
        self.report["errors"].append({
            "component": "media_scanning",
            "message": "Test error",
            "timestamp": "2026-11-21T15:32:10Z",
        })
        self.assert_invalid(self.report)

    def test_scene_brightness_accepts_number(self):
        self.report["scenes"][0]["avg_brightness"] = 0.75
        self.assert_valid(self.report)

    def test_scene_brightness_rejects_string(self):
        self.report["scenes"][0]["avg_brightness"] = "0.75"
        self.assert_invalid(self.report)

    def test_schema_version_accepts_semver(self):
        self.report["schema_version"] = "1.0.0"
        self.assert_valid(self.report)

    def test_schema_version_rejects_invalid_values(self):
        for version in ("1.0", "v1.0.0"):
            with self.subTest(version=version):
                self.report["schema_version"] = version
                self.assert_invalid(self.report)

    def test_legacy_timestamp_matches_completion_timestamp(self):
        self.assertEqual(
            self.report["analysis_timestamp"],
            self.report["analysis"]["completed_at"],
        )


if __name__ == "__main__":
    unittest.main()
