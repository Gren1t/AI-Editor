import unittest
from unittest.mock import Mock

from src.analyzer.models import Scene
from src.analyzer.analysis_error import AnalysisError
from src.analyzer.scene_detection_result import SceneDetectionResult


def create_boundary_mock(seconds, frames):
    boundary = Mock()
    boundary.get_seconds.return_value = seconds
    boundary.get_frames.return_value = frames
    return boundary


class TestSceneDetectionResult(unittest.TestCase):

    def test_successful_result(self):
        scenes = [Scene(1.0, 5.0, 4.0, 30)]
        errors = []

        result = SceneDetectionResult(scenes, errors, True)

        self.assertTrue(result.success)
        self.assertEqual(result.scenes, scenes)
        self.assertEqual(result.errors, [])

    def test_empty_successful_result(self):
        result = SceneDetectionResult([], [], True)

        self.assertTrue(result.success)
        self.assertEqual(result.scenes, [])
        self.assertEqual(result.errors, [])

    def test_rejects_success_with_error_or_critical(self):
        error = AnalysisError(
            component="scene_detection",
            message="Detection failed",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="error",
        )

        with self.assertRaises(ValueError):
            SceneDetectionResult([], [error], True)

    def test_rejects_failure_without_serious_error(self):
        warning = AnalysisError(
            component="scene_detection",
            message="Minor detection warning",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="warning",
        )

        with self.assertRaises(ValueError):
            SceneDetectionResult([], [warning], False)

    def test_rejects_error_from_wrong_component(self):
        error = AnalysisError(
            component="metadata_scanning",
            message="Wrong component",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="error",
        )

        with self.assertRaises(ValueError):
            SceneDetectionResult([], [error], False)

    def test_rejects_non_boolean_success(self):
        with self.assertRaises(TypeError):
            SceneDetectionResult([], [], "True")

    def test_rejects_non_list_scenes(self):
        with self.assertRaises(TypeError):
            SceneDetectionResult("not a list", [], True)

    def test_rejects_invalid_scene_items(self):
        with self.assertRaises(TypeError):
            SceneDetectionResult(["not a Scene"], [], True)

    def test_rejects_non_list_errors(self):
        with self.assertRaises(TypeError):
            SceneDetectionResult([], "not a list", True)

    def test_copies_scenes_list(self):
        scenes = [Scene(1.0, 5.0, 4.0, 30)]
        result = SceneDetectionResult(scenes, [], True)

        scenes.clear()

        self.assertEqual(len(result.scenes), 1)

    def test_copies_errors_list(self):
        errors = [
            AnalysisError(
                component="scene_detection",
                message="Minor warning",
                timestamp="2026-01-01T00:00:00.000000Z",
                severity="warning",
            )
        ]
        result = SceneDetectionResult([], errors, True)

        errors.clear()

        self.assertEqual(len(result.errors), 1)

    def test_allows_warning_on_success(self):
        warning = AnalysisError(
            component="scene_detection",
            message="Minor warning",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="warning",
        )

        result = SceneDetectionResult([], [warning], True)

        self.assertTrue(result.success)
        self.assertEqual(result.errors, [warning])

    def test_allows_info_on_success(self):
        info = AnalysisError(
            component="scene_detection",
            message="Detection completed",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="info",
        )

        result = SceneDetectionResult([], [info], True)

        self.assertTrue(result.success)
        self.assertEqual(result.errors, [info])

    def test_accepts_failure_with_error(self):
        error = AnalysisError(
            component="scene_detection",
            message="Detection failed",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="error",
        )

        result = SceneDetectionResult([], [error], False)

        self.assertFalse(result.success)
        self.assertEqual(result.errors, [error])

    def test_accepts_failure_with_critical(self):
        error = AnalysisError(
            component="scene_detection",
            message="Critical detection failure",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="critical",
        )

        result = SceneDetectionResult([], [error], False)

        self.assertFalse(result.success)
        self.assertEqual(result.errors, [error])

    def test_rejects_invalid_error_items(self):
        with self.assertRaises(TypeError):
            SceneDetectionResult([], ["not an AnalysisError"], False)

    def test_rejects_success_with_critical(self):
        error = AnalysisError(
            component="scene_detection",
            message="Critical detection failure",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="critical",
        )

        with self.assertRaises(ValueError):
            SceneDetectionResult([], [error], True)


class TestSceneDetectorDiagnostics(unittest.TestCase):

    def test_missing_file_returns_failure(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch
        from src.analyzer.analysis_error import AnalysisError

        detector = SceneDetector()

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=False):
            result = detector.detect_scenes_with_diagnostics("/tmp/missing.mp4")

        self.assertFalse(result.success)
        self.assertEqual(result.scenes, [])
        self.assertEqual(len(result.errors), 1)
        self.assertIsInstance(result.errors[0], AnalysisError)
        self.assertEqual(result.errors[0].component, "scene_detection")
        self.assertEqual(result.errors[0].severity, "error")

    def test_directory_path_returns_failure(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch

        detector = SceneDetector()

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=False):
            result = detector.detect_scenes_with_diagnostics("/tmp/test_directory")

        self.assertFalse(result.success)
        self.assertEqual(result.scenes, [])
        self.assertEqual(result.errors[0].severity, "error")

    def test_successful_detection_releases_video(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch, Mock

        detector = SceneDetector()

        video = Mock()
        video.capture = Mock()

        start = create_boundary_mock(1.0, 25)
        end = create_boundary_mock(3.0, 75)

        scene_manager = Mock()
        scene_manager.get_scene_list.return_value = [(start, end)]

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch("src.analyzer.scene_detector.open_video", return_value=video), \
             patch("src.analyzer.scene_detector.SceneManager", return_value=scene_manager), \
             patch("src.analyzer.scene_detector.ContentDetector"):
            result = detector.detect_scenes_with_diagnostics("/tmp/video.mp4")

        self.assertTrue(result.success)
        self.assertEqual(len(result.scenes), 1)
        self.assertEqual(result.scenes[0].frame_number, 25)
        video.capture.release.assert_called_once_with()

    def test_empty_detection_is_successful(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch, Mock

        detector = SceneDetector()
        video = Mock()
        video.capture = Mock()
        scene_manager = Mock()
        scene_manager.get_scene_list.return_value = []

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch("src.analyzer.scene_detector.open_video", return_value=video), \
             patch("src.analyzer.scene_detector.SceneManager", return_value=scene_manager), \
             patch("src.analyzer.scene_detector.ContentDetector"):
            result = detector.detect_scenes_with_diagnostics("/tmp/video.mp4")

        self.assertTrue(result.success)
        self.assertEqual(result.scenes, [])
        self.assertEqual(result.errors, [])
        video.capture.release.assert_called_once_with()

    def test_detection_exception_returns_failure(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch

        detector = SceneDetector()

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch("src.analyzer.scene_detector.open_video", side_effect=RuntimeError("decode failed")):
            result = detector.detect_scenes_with_diagnostics("/tmp/video.mp4")

        self.assertFalse(result.success)
        self.assertEqual(result.scenes, [])
        self.assertEqual(result.errors[0].component, "scene_detection")
        self.assertEqual(result.errors[0].severity, "error")

    def test_releases_video_after_detection_exception(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch, Mock

        detector = SceneDetector()
        video = Mock()
        video.capture = Mock()
        scene_manager = Mock()
        scene_manager.detect_scenes.side_effect = RuntimeError("decode failed")

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch("src.analyzer.scene_detector.open_video", return_value=video), \
             patch("src.analyzer.scene_detector.SceneManager", return_value=scene_manager), \
             patch("src.analyzer.scene_detector.ContentDetector"):
            result = detector.detect_scenes_with_diagnostics("/tmp/video.mp4")

        self.assertFalse(result.success)
        video.capture.release.assert_called_once_with()

    def test_keyboard_interrupt_propagates(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch

        detector = SceneDetector()

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch("src.analyzer.scene_detector.open_video", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                detector.detect_scenes_with_diagnostics("/tmp/video.mp4")

    def test_error_message_does_not_expose_absolute_path(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch

        detector = SceneDetector()
        absolute_path = "/Users/alex/private/video.mp4"

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch(
                 "src.analyzer.scene_detector.open_video",
                 side_effect=RuntimeError("Cannot decode " + absolute_path),
             ):
            result = detector.detect_scenes_with_diagnostics(absolute_path)

        self.assertFalse(result.success)
        self.assertNotIn(absolute_path, result.errors[0].message)
        self.assertIn("video.mp4", result.errors[0].message)

    def test_error_message_is_limited_to_500_characters(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch

        detector = SceneDetector()
        long_message = "X" * 1000

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch(
                 "src.analyzer.scene_detector.open_video",
                 side_effect=RuntimeError(long_message),
             ):
            result = detector.detect_scenes_with_diagnostics("/tmp/video.mp4")

        self.assertLessEqual(len(result.errors[0].message), 500)

    def test_error_timestamp_is_utc_iso_format(self):
        from datetime import datetime
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch

        detector = SceneDetector()

        with patch("src.analyzer.scene_detector.os.path.isfile", return_value=True), \
             patch(
                 "src.analyzer.scene_detector.open_video",
                 side_effect=RuntimeError("decode failed"),
             ):
            result = detector.detect_scenes_with_diagnostics("/tmp/video.mp4")

        timestamp = result.errors[0].timestamp
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))

        self.assertIsNotNone(parsed.tzinfo)
        self.assertEqual(parsed.utcoffset().total_seconds(), 0)
        self.assertTrue(timestamp.endswith("Z"))

    def test_legacy_method_returns_scenes_on_success(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch, Mock

        detector = SceneDetector()
        scene = Scene(1.0, 3.0, 2.0, 25)

        with patch.object(
            detector,
            "detect_scenes_with_diagnostics",
            return_value=Mock(success=True, scenes=[scene]),
        ):
            result = detector.detect_scenes("/tmp/video.mp4")

        self.assertEqual(result, [scene])
        self.assertIsInstance(result, list)

    def test_legacy_method_returns_empty_list_on_failure(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch, Mock

        detector = SceneDetector()

        with patch.object(
            detector,
            "detect_scenes_with_diagnostics",
            return_value=Mock(success=False, scenes=[]),
        ):
            result = detector.detect_scenes("/tmp/video.mp4")

        self.assertEqual(result, [])
        self.assertIsInstance(result, list)

    def test_legacy_and_diagnostic_methods_are_consistent(self):
        from src.analyzer.scene_detector import SceneDetector
        from unittest.mock import patch, Mock

        detector = SceneDetector()
        scene = Scene(1.0, 3.0, 2.0, 25)
        diagnostic_result = Mock(success=True, scenes=[scene])

        with patch.object(
            detector,
            "detect_scenes_with_diagnostics",
            return_value=diagnostic_result,
        ) as diagnostic_method:
            legacy_result = detector.detect_scenes("/tmp/video.mp4")

        diagnostic_method.assert_called_once_with("/tmp/video.mp4")
        self.assertEqual(legacy_result, diagnostic_result.scenes)
