
import copy
import json
import unittest

from src.analyzer.consistency_validator import validate_report_consistency


class TestReportConsistencyValidator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open("tests/fixtures/analysis_example.json") as f:
            cls.fixture = json.load(f)

    def setUp(self):
        self.report = copy.deepcopy(self.fixture)

    def assert_has_error(self, report, expected_text):
        errors = validate_report_consistency(report)
        self.assertTrue(
            any(expected_text in error for error in errors),
            "Expected error containing {!r}, got: {}".format(
                expected_text, errors
            )
        )

    def test_valid_fixture(self):
        self.assertEqual(validate_report_consistency(self.report), [])

    def test_negative_duration(self):
        self.report["source_media"]["duration"] = -1
        self.assert_has_error(self.report, "cannot be negative")

    def test_invalid_duration_type(self):
        self.report["source_media"]["duration"] = "29.1"
        self.assert_has_error(self.report, "must be a number")

    def test_scene_end_before_start(self):
        scene = self.report["scenes"][0]
        scene["end_time"] = scene["start_time"] - 1
        self.assert_has_error(self.report, "earlier than start_time")

    def test_scene_duration_mismatch(self):
        self.report["scenes"][0]["duration"] += 1
        self.assert_has_error(self.report, "does not match")

    def test_scene_outside_media_bounds(self):
        self.report["scenes"][0]["end_time"] = 100
        self.assert_has_error(self.report, "outside source media duration")

    def test_duplicate_scene_id(self):
        self.report["scenes"][1]["id"] = self.report["scenes"][0]["id"]
        self.assert_has_error(self.report, "Duplicate scene ID")

    def test_invalid_scene_frame_interval(self):
        scene = self.report["scenes"][0]
        scene["end_frame"] = scene["frame_number"]
        self.assert_has_error(self.report, "end_frame must be greater")

    def test_keyframe_frame_number_within_referenced_scene(self):
        keyframe = self.report["keyframes"][0]
        scene = next(
            scene for scene in self.report["scenes"]
            if scene["id"] == keyframe["scene_id"]
        )

        keyframe["frame_number"] = scene["frame_number"]

        self.assertEqual(validate_report_consistency(self.report), [])

    def test_keyframe_frame_number_before_scene_start(self):
        keyframe = self.report["keyframes"][0]
        scene = next(
            scene for scene in self.report["scenes"]
            if scene["id"] == keyframe["scene_id"]
        )

        keyframe["frame_number"] = scene["frame_number"] - 1

        self.assert_has_error(
            self.report,
            "outside referenced scene frame interval"
        )

    def test_keyframe_frame_number_at_exclusive_scene_end(self):
        keyframe = self.report["keyframes"][0]
        scene = next(
            scene for scene in self.report["scenes"]
            if scene["id"] == keyframe["scene_id"]
        )

        keyframe["frame_number"] = scene["end_frame"]

        self.assert_has_error(
            self.report,
            "outside referenced scene frame interval"
        )

    def test_keyframe_frame_number_after_scene_end(self):
        keyframe = self.report["keyframes"][0]
        scene = next(
            scene for scene in self.report["scenes"]
            if scene["id"] == keyframe["scene_id"]
        )

        keyframe["frame_number"] = scene["end_frame"] + 1

        self.assert_has_error(
            self.report,
            "outside referenced scene frame interval"
        )

    def test_duplicate_keyframe_id(self):
        self.report["keyframes"][1]["id"] = self.report["keyframes"][0]["id"]
        self.assert_has_error(self.report, "Duplicate keyframe ID")

    def test_keyframe_unknown_scene(self):
        self.report["keyframes"][0]["scene_id"] = "unknown_scene"

        errors = validate_report_consistency(self.report)

        self.assertEqual(len(errors), 1, errors)
        self.assertIn("unknown scene ID", errors[0])

    def test_keyframe_outside_media_bounds(self):
        self.report["keyframes"][0]["timestamp"] = 100
        self.assert_has_error(self.report, "outside source media duration")

    def test_duplicate_segment_id(self):
        segments = self.report["transcription"]["segments"]
        segments[1]["id"] = segments[0]["id"]
        self.assert_has_error(self.report, "Duplicate segment ID")

    def test_segment_outside_media_bounds(self):
        self.report["transcription"]["segments"][0]["end_time"] = 100
        self.assert_has_error(self.report, "outside source media duration")

    def test_word_unknown_segment(self):
        self.report["transcription"]["words"][0]["segment_id"] = "unknown_segment"
        self.assert_has_error(self.report, "unknown segment ID")

    def test_word_outside_segment(self):
        word = self.report["transcription"]["words"][0]
        word["start_time"] = 10
        word["end_time"] = 10.2
        self.assert_has_error(self.report, "falls outside its referenced segment")

    def test_word_outside_media_bounds(self):
        word = self.report["transcription"]["words"][0]
        word["start_time"] = 100
        word["end_time"] = 101
        self.assert_has_error(self.report, "outside source media duration")

    def test_word_end_before_start(self):
        word = self.report["transcription"]["words"][0]
        word["end_time"] = word["start_time"] - 1
        self.assert_has_error(self.report, "earlier than start_time")

    def test_silence_region_outside_media_bounds(self):
        self.report["silence_regions"][0]["end_time"] = 100
        self.assert_has_error(self.report, "outside source media duration")

    def test_silence_region_end_before_start(self):
        region = self.report["silence_regions"][0]
        region["end_time"] = region["start_time"] - 1
        self.assert_has_error(self.report, "earlier than start_time")


    def test_invalid_analysis_timestamp_format(self):
        self.report["analysis"]["timestamp"] = "not-a-date"
        self.assert_has_error(self.report, "analysis.timestamp")

    def test_analysis_timestamp_rejects_space_separator(self):
        self.report["analysis"]["timestamp"] = "2026-11-21 15:32:07+00:00"
        self.assert_has_error(self.report, "analysis.timestamp")

    def test_analysis_timestamp_rejects_comma_fraction(self):
        self.report["analysis"]["timestamp"] = "2026-11-21T15:32:07,123+00:00"
        self.assert_has_error(self.report, "analysis.timestamp")

    def test_analysis_timestamp_requires_timezone(self):
        self.report["analysis"]["timestamp"] = "2026-11-21T15:32:07"
        self.assert_has_error(self.report, "analysis.timestamp")

    def test_analysis_timestamp_requires_utc(self):
        self.report["analysis"]["timestamp"] = "2026-11-21T16:32:07+01:00"
        self.assert_has_error(self.report, "analysis.timestamp")

    def test_analysis_start_must_not_follow_completion(self):
        self.report["analysis"]["timestamp"] = "2026-11-21T15:32:11Z"
        self.assert_has_error(self.report, "must not be later")

    def test_equivalent_utc_timestamp_representations_match(self):
        self.report["analysis"]["completed_at"] = (
            "2026-11-21T15:32:10.354891+00:00"
        )
        self.assertEqual(validate_report_consistency(self.report), [])

    def test_legacy_timestamp_must_match_completed_at(self):
        self.report["analysis_timestamp"] = "2026-11-21T15:32:09Z"
        self.assert_has_error(self.report, "analysis_timestamp")


    # Block B2: status and error consistency

    def add_component_error(self, component, severity=None):
        error = {
            "component": component,
            "message": "Test component error",
            "timestamp": "2026-11-21T15:32:10Z",
        }
        if severity is not None:
            error["severity"] = severity
        self.report["errors"].append(error)

    def set_component_status(self, component, status):
        if component == "transcription":
            self.report["analysis"]["transcription"] = {"status": status}
        else:
            self.report["analysis"][component] = status

    def test_completed_allows_info_warning_and_missing_severity(self):
        for severity in ("info", "warning", None):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.add_component_error("metadata_scanning", severity)
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_malformed_severity_is_skipped(self):
        self.report = copy.deepcopy(self.fixture)
        self.add_component_error("metadata_scanning", ["critical"])

        errors = validate_report_consistency(self.report)

        self.assertEqual(errors, [])

    def test_completed_rejects_error_severity(self):
        for severity in ("error", "critical"):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.add_component_error("metadata_scanning", severity)
                errors = validate_report_consistency(self.report)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("metadata_scanning", errors[0])
                self.assertIn("completed", errors[0])
                self.assertIn(severity, errors[0])

    def test_failed_accepts_error_or_critical_severity(self):
        for severity in ("error", "critical"):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status("metadata_scanning", "failed")
                self.add_component_error("metadata_scanning", severity)
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_failed_requires_serious_error_severity(self):
        for severity in ("warning", None):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status("metadata_scanning", "failed")
                self.add_component_error("metadata_scanning", severity)
                errors = validate_report_consistency(self.report)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("metadata_scanning", errors[0])
                self.assertIn("failed", errors[0])

    def test_failed_without_matching_error_record_is_invalid(self):
        self.report = copy.deepcopy(self.fixture)
        self.set_component_status("metadata_scanning", "failed")

        errors = validate_report_consistency(self.report)

        self.assertEqual(len(errors), 1, errors)
        self.assertIn("metadata_scanning", errors[0])
        self.assertIn("failed", errors[0])

    def test_failed_accepts_one_serious_error_among_multiple_records(self):
        self.set_component_status("metadata_scanning", "failed")
        self.add_component_error("metadata_scanning", "info")
        self.add_component_error("metadata_scanning", "warning")
        self.add_component_error("metadata_scanning", "error")
        self.assertEqual(validate_report_consistency(self.report), [])

    def test_not_available_allows_any_severity(self):
        for severity in ("info", "warning", "error", "critical", None):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status("metadata_scanning", "not_available")
                self.add_component_error("metadata_scanning", severity)
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_not_executed_allows_info_warning_and_missing_severity(self):
        for severity in ("info", "warning", None):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status("metadata_scanning", "not_executed")
                self.add_component_error("metadata_scanning", severity)
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_not_executed_rejects_error_and_critical(self):
        for severity in ("error", "critical"):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status("metadata_scanning", "not_executed")
                self.add_component_error("metadata_scanning", severity)
                errors = validate_report_consistency(self.report)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(severity, errors[0])

    def test_no_speech_allows_info_warning_and_missing_severity(self):
        for severity in ("info", "warning", None):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status("transcription", "no_speech")
                self.add_component_error("transcription", severity)
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_no_speech_rejects_error_and_critical(self):
        for severity in ("error", "critical"):
            with self.subTest(severity=severity):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status("transcription", "no_speech")
                self.add_component_error("transcription", severity)
                errors = validate_report_consistency(self.report)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("transcription", errors[0])
                self.assertIn("no_speech", errors[0])
                self.assertIn(severity, errors[0])

    def test_optional_missing_status_with_critical_error_is_invalid(self):
        self.report["analysis"].pop("keyframe_extraction")
        self.add_component_error("keyframe_extraction", "critical")
        errors = validate_report_consistency(self.report)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("keyframe_extraction", errors[0])

    def test_optional_missing_status_with_warning_is_allowed(self):
        self.report["analysis"].pop("keyframe_extraction")
        self.add_component_error("keyframe_extraction", "warning")
        self.assertEqual(validate_report_consistency(self.report), [])

    def test_missing_transcription_status_with_critical_error_is_invalid(self):
        self.report["analysis"].pop("transcription")
        self.add_component_error("transcription", "critical")
        errors = validate_report_consistency(self.report)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("transcription", errors[0])

    def test_missing_transcription_status_with_warning_is_allowed(self):
        self.report["analysis"].pop("transcription")
        self.add_component_error("transcription", "warning")
        self.assertEqual(validate_report_consistency(self.report), [])

    def test_malformed_transcription_status_is_skipped(self):
        malformed_values = (
            None,
            "invalid",
            123,
            [],
        )
        for value in malformed_values:
            with self.subTest(value=value):
                self.report = copy.deepcopy(self.fixture)
                self.report["analysis"]["transcription"] = value
                self.add_component_error("transcription", "critical")
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_transcription_status_object_without_status_is_skipped(self):
        self.report["analysis"]["transcription"] = {}
        self.add_component_error("transcription", "critical")
        self.assertEqual(validate_report_consistency(self.report), [])

    def test_unknown_error_component_is_ignored(self):
        self.add_component_error("unknown_component", "critical")
        self.assertEqual(validate_report_consistency(self.report), [])

    def test_multiple_violations_for_component_produce_one_message(self):
        self.add_component_error("metadata_scanning", "error")
        self.add_component_error("metadata_scanning", "critical")
        errors = validate_report_consistency(self.report)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("metadata_scanning", errors[0])
        self.assertIn("completed", errors[0])

    def test_non_string_component_status_is_skipped(self):
        for status in (None, 123, []):
            with self.subTest(status=status):
                self.report = copy.deepcopy(self.fixture)
                self.report["analysis"]["metadata_scanning"] = status
                self.add_component_error("metadata_scanning", "critical")

                self.assertEqual(validate_report_consistency(self.report), [])

    def test_multiple_violations_message_contains_all_serious_severities(self):
        self.add_component_error("metadata_scanning", "error")
        self.add_component_error("metadata_scanning", "critical")

        errors = validate_report_consistency(self.report)

        self.assertEqual(len(errors), 1, errors)
        self.assertIn("metadata_scanning", errors[0])
        self.assertIn("completed", errors[0])
        self.assertIn("error", errors[0])
        self.assertIn("critical", errors[0])

    # Block D: parameters.not_executed and component status mapping.
    # The not_available rule is a project contract decision, not behavior
    # inferred from the current Analyzer implementation.

    def set_not_executed_entries(self, entries, mode="normal"):
        analysis = self.report["analysis"]

        if mode == "parameters_missing":
            analysis.pop("parameters", None)
            return

        parameters = analysis.setdefault("parameters", {})

        if mode == "entries_missing":
            parameters.pop("not_executed", None)
        elif mode == "malformed_entries":
            parameters["not_executed"] = "whisper_transcription"
        else:
            parameters["not_executed"] = entries

    def assert_single_block_d_error(self, component, status=None):
        errors = validate_report_consistency(self.report)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn(component, errors[0])
        self.assertIn("parameters.not_executed", errors[0])
        if status is not None:
            self.assertIn(status, errors[0])

    def run_block_d_mapping_case(
        self, component, status, entries, expected_error,
        *, status_missing=False, parameters_mode="normal",
        add_serious_error=False
    ):
        self.report = copy.deepcopy(self.fixture)

        if status_missing:
            if component == "transcription":
                self.report["analysis"].pop("transcription", None)
            else:
                self.report["analysis"].pop("silence_detection", None)
        else:
            self.set_component_status(component, status)

        self.set_not_executed_entries(entries, parameters_mode)

        # Keep B2 satisfied for failed statuses, isolating Block D.
        if add_serious_error:
            self.add_component_error(component, "critical")

        if expected_error:
            self.assert_single_block_d_error(
                component,
                None if status_missing else status,
            )
        else:
            self.assertEqual(validate_report_consistency(self.report), [])

    def test_block_d_whisper_bidirectional_mapping(self):
        cases = (
            ("not_executed_with_entry", "not_executed",
             ["whisper_transcription"], False, False, "normal", False),
            ("not_executed_without_entry", "not_executed",
             [], True, False, "normal", False),
            ("not_executed_without_parameters", "not_executed",
             [], True, False, "parameters_missing", False),
            ("not_executed_without_list_field", "not_executed",
             [], True, False, "entries_missing", False),
            ("missing_status_with_entry", None,
             ["whisper_transcription"], True, True, "normal", False),
            ("missing_status_without_entry", None,
             [], False, True, "normal", False),
            ("completed_with_entry", "completed",
             ["whisper_transcription"], True, False, "normal", False),
            ("completed_without_entry", "completed",
             [], False, False, "normal", False),
            ("failed_with_entry", "failed",
             ["whisper_transcription"], True, False, "normal", True),
            ("failed_without_entry", "failed",
             [], False, False, "normal", True),
            ("not_available_with_entry", "not_available",
             ["whisper_transcription"], True, False, "normal", False),
            ("not_available_without_entry", "not_available",
             [], False, False, "normal", False),
            ("no_speech_with_entry", "no_speech",
             ["whisper_transcription"], True, False, "normal", False),
            ("no_speech_without_entry", "no_speech",
             [], False, False, "normal", False),
        )

        for (name, status, entries, expected_error, status_missing,
             parameters_mode, add_serious_error) in cases:
            with self.subTest(case=name):
                self.run_block_d_mapping_case(
                    "transcription", status, entries, expected_error,
                    status_missing=status_missing,
                    parameters_mode=parameters_mode,
                    add_serious_error=add_serious_error,
                )

    def test_block_d_silence_detection_bidirectional_mapping(self):
        cases = (
            ("not_executed_with_entry", "not_executed",
             ["silence_detection"], False, False, "normal", False),
            ("not_executed_without_entry", "not_executed",
             [], True, False, "normal", False),
            ("not_executed_without_parameters", "not_executed",
             [], True, False, "parameters_missing", False),
            ("not_executed_without_list_field", "not_executed",
             [], True, False, "entries_missing", False),
            ("missing_status_with_entry", None,
             ["silence_detection"], True, True, "normal", False),
            ("missing_status_without_entry", None,
             [], False, True, "normal", False),
            ("completed_with_entry", "completed",
             ["silence_detection"], True, False, "normal", False),
            ("completed_without_entry", "completed",
             [], False, False, "normal", False),
            ("failed_with_entry", "failed",
             ["silence_detection"], True, False, "normal", True),
            ("failed_without_entry", "failed",
             [], False, False, "normal", True),
            ("not_available_with_entry", "not_available",
             ["silence_detection"], True, False, "normal", False),
            ("not_available_without_entry", "not_available",
             [], False, False, "normal", False),
        )

        for (name, status, entries, expected_error, status_missing,
             parameters_mode, add_serious_error) in cases:
            with self.subTest(case=name):
                self.run_block_d_mapping_case(
                    "silence_detection", status, entries, expected_error,
                    status_missing=status_missing,
                    parameters_mode=parameters_mode,
                    add_serious_error=add_serious_error,
                )

    def test_block_d_transcription_nested_missing_status(self):
        cases = (
            ("missing_status_with_entry", ["whisper_transcription"], True),
            ("missing_status_without_entry", [], False),
        )

        for name, entries, expected_error in cases:
            with self.subTest(case=name):
                self.report = copy.deepcopy(self.fixture)
                self.report["analysis"]["transcription"].pop("status", None)
                self.set_not_executed_entries(entries)

                errors = validate_report_consistency(self.report)

                if expected_error:
                    self.assertEqual(len(errors), 1, errors)
                    self.assertIn("transcription", errors[0])
                    self.assertIn("status missing", errors[0])
                    self.assertIn("parameters.not_executed", errors[0])
                else:
                    self.assertEqual(errors, [])

    def test_block_d_explicit_none_status_is_skipped(self):
        cases = (
            ("transcription", "whisper_transcription"),
            ("silence_detection", "silence_detection"),
        )

        for component, entry in cases:
            with self.subTest(component=component):
                self.report = copy.deepcopy(self.fixture)

                if component == "transcription":
                    self.report["analysis"]["transcription"]["status"] = None
                else:
                    self.report["analysis"]["silence_detection"] = None

                self.set_not_executed_entries([entry])
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_block_d_malformed_structures_are_skipped(self):
        cases = (
            "parameters_not_object",
            "not_executed_not_list",
            "transcription_not_object",
            "transcription_string_not_object",
            "transcription_list_not_object",
            "transcription_status_not_string",
            "silence_detection_status_not_string",
            "silence_detection_integer_status",
            "silence_detection_object_not_string",
        )

        for case in cases:
            with self.subTest(case=case):
                self.report = copy.deepcopy(self.fixture)
                analysis = self.report["analysis"]

                if case == "parameters_not_object":
                    analysis["parameters"] = None
                    analysis["transcription"]["status"] = "not_executed"
                    analysis["silence_detection"] = "not_executed"
                elif case == "not_executed_not_list":
                    analysis["parameters"]["not_executed"] = "invalid"
                    analysis["transcription"]["status"] = "not_executed"
                    analysis["silence_detection"] = "not_executed"
                elif case == "transcription_not_object":
                    analysis["transcription"] = None
                    analysis["parameters"]["not_executed"] = []
                elif case == "transcription_string_not_object":
                    analysis["transcription"] = "not_executed"
                    analysis["parameters"]["not_executed"] = []
                elif case == "transcription_list_not_object":
                    analysis["transcription"] = []
                    analysis["parameters"]["not_executed"] = []
                elif case == "transcription_status_not_string":
                    analysis["transcription"]["status"] = 123
                    analysis["parameters"]["not_executed"] = []
                elif case == "silence_detection_status_not_string":
                    analysis["silence_detection"] = []
                    analysis["parameters"]["not_executed"] = []
                elif case == "silence_detection_integer_status":
                    analysis["silence_detection"] = 123
                    analysis["parameters"]["not_executed"] = []
                elif case == "silence_detection_object_not_string":
                    analysis["silence_detection"] = {"status": "not_executed"}
                    analysis["parameters"]["not_executed"] = []

                self.assertEqual(validate_report_consistency(self.report), [])

    def test_block_d_duplicate_entries_produce_one_message_per_component(self):
        cases = (
            ("transcription", "completed",
             ["whisper_transcription", "whisper_transcription"]),
            ("silence_detection", "completed",
             ["silence_detection", "silence_detection"]),
        )

        for component, status, entries in cases:
            with self.subTest(component=component):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status(component, status)
                self.set_not_executed_entries(entries)
                self.assert_single_block_d_error(component, status)

    def test_block_d_other_components_need_no_not_executed_entry(self):
        for component in (
            "metadata_scanning",
            "scene_detection",
            "keyframe_extraction",
        ):
            with self.subTest(component=component):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status(component, "not_executed")
                self.assertEqual(validate_report_consistency(self.report), [])

    def test_block_d_does_not_duplicate_block_b2_critical_violation(self):
        cases = (
            ("transcription", "whisper_transcription"),
            ("silence_detection", "silence_detection"),
        )

        for component, entry in cases:
            with self.subTest(component=component):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status(component, "not_executed")
                self.set_not_executed_entries([entry])
                self.add_component_error(component, "critical")

                errors = validate_report_consistency(self.report)

                self.assertEqual(len(errors), 1, errors)
                self.assertIn(component, errors[0])
                self.assertIn("not_executed", errors[0])
                self.assertIn("critical", errors[0])

    def test_block_d_and_block_b2_report_distinct_violations(self):
        cases = (
            ("transcription", "whisper_transcription"),
            ("silence_detection", "silence_detection"),
        )

        for component, entry in cases:
            with self.subTest(component=component):
                self.report = copy.deepcopy(self.fixture)
                self.set_component_status(component, "completed")
                self.set_not_executed_entries([entry])
                self.add_component_error(component, "critical")

                errors = validate_report_consistency(self.report)

                self.assertEqual(len(errors), 2, errors)
                d_errors = [
                    error for error in errors
                    if "parameters.not_executed" in error
                ]
                b2_errors = [
                    error for error in errors
                    if "critical" in error
                ]

                self.assertEqual(len(d_errors), 1, errors)
                self.assertIn("completed", d_errors[0])
                self.assertEqual(len(b2_errors), 1, errors)

if __name__ == "__main__":
    unittest.main()
