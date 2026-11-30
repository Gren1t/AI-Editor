import os
import tempfile
import unittest

from unittest.mock import Mock, patch

from src.analyzer.analysis_error import AnalysisError
from src.analyzer.engine_analysis_result import EngineAnalysisResult
from src.analyzer.engine import AnalyzerEngine
from src.analyzer.media_scan_result import MediaScanResult
from src.analyzer.models import AnalysisReport, MediaMetadata, Scene
from src.analyzer.scene_detection_result import SceneDetectionResult


def make_metadata():
    return MediaMetadata(
        filename="video.mp4",
        duration=2.0,
        width=320,
        height=240,
        fps=25.0,
        codec="h264",
        has_audio=False,
        file_size=1024,
    )


def make_error(component, severity="error"):
    return AnalysisError(
        component=component,
        message="Test diagnostic error",
        timestamp="2026-01-01T00:00:00.000000Z",
        severity=severity,
    )


def make_report(scenes=None):
    return AnalysisReport(
        media=make_metadata(),
        scenes=[] if scenes is None else scenes,
        analysis_timestamp="2026-01-01T00:00:00.000000Z",
    )


class TestEngineAnalysisResult(unittest.TestCase):

    def test_accepts_successful_metadata_state(self):
        result = EngineAnalysisResult(
            report=make_report(),
            unified_report=None,
            errors=[],
            metadata_success=True,
        )
        self.assertTrue(result.metadata_success)
        self.assertIsNotNone(result.report)
        self.assertIsNone(result.unified_report)

    def test_accepts_metadata_failure_state(self):
        error = make_error("metadata_scanning")
        result = EngineAnalysisResult(
            report=None,
            unified_report=None,
            errors=[error],
            metadata_success=False,
        )
        self.assertFalse(result.metadata_success)
        self.assertIsNone(result.report)
        self.assertEqual(result.errors, [error])

    def test_allows_scene_error_with_successful_metadata(self):
        error = make_error("scene_detection")
        result = EngineAnalysisResult(
            report=make_report(),
            unified_report=None,
            errors=[error],
            metadata_success=True,
        )
        self.assertTrue(result.metadata_success)
        self.assertEqual(result.errors, [error])

    def test_rejects_report_when_metadata_failed(self):
        with self.assertRaises(ValueError):
            EngineAnalysisResult(
                report=make_report(),
                unified_report=None,
                errors=[make_error("metadata_scanning")],
                metadata_success=False,
            )

    def test_rejects_missing_report_when_metadata_succeeded(self):
        with self.assertRaises(ValueError):
            EngineAnalysisResult(
                report=None,
                unified_report=None,
                errors=[],
                metadata_success=True,
            )

    def test_rejects_metadata_failure_without_serious_error(self):
        with self.assertRaises(ValueError):
            EngineAnalysisResult(
                report=None,
                unified_report=None,
                errors=[],
                metadata_success=False,
            )

    def test_rejects_unified_report_when_metadata_failed(self):
        with self.assertRaises(ValueError):
            EngineAnalysisResult(
                report=None,
                unified_report={"schema_version": "1.0"},
                errors=[make_error("metadata_scanning")],
                metadata_success=False,
            )

    def test_rejects_serious_metadata_error_when_metadata_succeeded(self):
        with self.assertRaises(ValueError):
            EngineAnalysisResult(
                report=make_report(),
                unified_report=None,
                errors=[make_error("metadata_scanning", "critical")],
                metadata_success=True,
            )

    def test_copies_errors_and_unified_report(self):
        errors = [make_error("scene_detection")]
        unified_report = {"schema_version": "1.0"}

        result = EngineAnalysisResult(
            report=make_report(),
            unified_report=unified_report,
            errors=errors,
            metadata_success=True,
        )

        errors.clear()
        unified_report["schema_version"] = "changed"

        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.unified_report["schema_version"], "1.0")


class TestAnalyzerEngineDiagnostics(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.video_path = os.path.join(self.temp_dir.name, "video.mp4")
        with open(self.video_path, "wb") as file:
            file.write(b"test")

        self.output_dir = os.path.join(self.temp_dir.name, "projects")
        self.frames_dir = os.path.join(self.temp_dir.name, "frames")

        self.engine = AnalyzerEngine(
            output_dir=self.output_dir,
            frames_dir=self.frames_dir,
        )

    def successful_scan(self):
        return MediaScanResult(
            metadata=make_metadata(),
            errors=[],
            success=True,
        )

    def failed_scan(self):
        return MediaScanResult(
            metadata=None,
            errors=[make_error("metadata_scanning")],
            success=False,
        )

    def successful_detection(self):
        return SceneDetectionResult(
            scenes=[Scene(0.0, 1.0, 1.0, 0, 25)],
            errors=[],
            success=True,
        )

    def failed_detection(self):
        return SceneDetectionResult(
            scenes=[],
            errors=[make_error("scene_detection")],
            success=False,
        )

    def test_scene_failure_keeps_legacy_report_and_error(self):
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            return_value=self.successful_scan()
        )
        self.engine.scene_detector.detect_scenes_with_diagnostics = Mock(
            return_value=self.failed_detection()
        )
        self.engine.frame_extractor.extract_scene_frames = Mock(
            return_value=[]
        )

        result = self.engine.analyze_with_diagnostics(self.video_path)

        self.assertTrue(result.metadata_success)
        self.assertIsNotNone(result.report)
        self.assertEqual(result.report.scenes, [])
        self.assertEqual(
            [error.component for error in result.errors],
            ["scene_detection"],
        )

    def test_metadata_failure_returns_no_report_and_writes_no_files(self):
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            return_value=self.failed_scan()
        )
        self.engine.report_generator.save_reports = Mock()

        result = self.engine.analyze_with_diagnostics(self.video_path)

        self.assertFalse(result.metadata_success)
        self.assertIsNone(result.report)
        self.assertIsNone(result.unified_report)
        self.engine.report_generator.save_reports.assert_not_called()

        for filename in (
            "media.json",
            "scenes.json",
            "analysis_report.json",
        ):
            self.assertFalse(
                os.path.exists(os.path.join(self.output_dir, filename))
            )

    def test_scene_failure_still_writes_three_legacy_files(self):
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            return_value=self.successful_scan()
        )
        self.engine.scene_detector.detect_scenes_with_diagnostics = Mock(
            return_value=self.failed_detection()
        )
        self.engine.frame_extractor.extract_scene_frames = Mock(
            return_value=[]
        )

        result = self.engine.analyze_with_diagnostics(self.video_path)

        self.assertIsNotNone(result.report)
        for filename in (
            "media.json",
            "scenes.json",
            "analysis_report.json",
        ):
            self.assertTrue(
                os.path.isfile(os.path.join(self.output_dir, filename))
            )

    def test_legacy_analyze_returns_diagnostic_report(self):
        expected_report = make_report()
        diagnostic_result = EngineAnalysisResult(
            report=expected_report,
            unified_report=None,
            errors=[make_error("scene_detection")],
            metadata_success=True,
        )

        with patch.object(
            self.engine,
            "analyze_with_diagnostics",
            return_value=diagnostic_result,
        ):
            self.assertIs(
                self.engine.analyze(self.video_path),
                expected_report,
            )

    def test_legacy_analyze_returns_none_on_metadata_failure(self):
        diagnostic_result = EngineAnalysisResult(
            report=None,
            unified_report=None,
            errors=[make_error("metadata_scanning")],
            metadata_success=False,
        )

        with patch.object(
            self.engine,
            "analyze_with_diagnostics",
            return_value=diagnostic_result,
        ):
            self.assertIsNone(self.engine.analyze(self.video_path))

    def test_diagnostic_result_preserves_component_error_timestamp(self):
        error = make_error("scene_detection")
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            return_value=self.successful_scan()
        )
        self.engine.scene_detector.detect_scenes_with_diagnostics = Mock(
            return_value=SceneDetectionResult(
                scenes=[],
                errors=[error],
                success=False,
            )
        )
        self.engine.frame_extractor.extract_scene_frames = Mock(
            return_value=[]
        )

        result = self.engine.analyze_with_diagnostics(self.video_path)

        self.assertEqual(result.errors[0].timestamp, error.timestamp)

    def test_keyboard_interrupt_from_scanner_propagates(self):
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            side_effect=KeyboardInterrupt
        )
        with self.assertRaises(KeyboardInterrupt):
            self.engine.analyze_with_diagnostics(self.video_path)

    def test_system_exit_from_scanner_propagates(self):
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            side_effect=SystemExit
        )
        with self.assertRaises(SystemExit):
            self.engine.analyze_with_diagnostics(self.video_path)

    def test_keyboard_interrupt_from_detector_propagates(self):
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            return_value=self.successful_scan()
        )
        self.engine.scene_detector.detect_scenes_with_diagnostics = Mock(
            side_effect=KeyboardInterrupt
        )
        with self.assertRaises(KeyboardInterrupt):
            self.engine.analyze_with_diagnostics(self.video_path)

    def test_system_exit_from_detector_propagates(self):
        self.engine.media_scanner.scan_with_diagnostics = Mock(
            return_value=self.successful_scan()
        )
        self.engine.scene_detector.detect_scenes_with_diagnostics = Mock(
            side_effect=SystemExit
        )
        with self.assertRaises(SystemExit):
            self.engine.analyze_with_diagnostics(self.video_path)


if __name__ == "__main__":
    unittest.main()
