
import json
import subprocess
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from src.analyzer.analysis_error import AnalysisError
from src.analyzer.media_scan_result import MediaScanResult
from src.analyzer.media_scanner import MediaScanner
from src.analyzer.models import MediaMetadata


class TestAnalysisError(unittest.TestCase):

    def test_to_dict_contains_all_fields(self):
        error = AnalysisError(
            component="metadata_scanning",
            message="FFprobe failed",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="error",
        )
        self.assertEqual(error.to_dict(), {
            "component": "metadata_scanning",
            "message": "FFprobe failed",
            "timestamp": "2026-01-01T00:00:00.000000Z",
            "severity": "error",
        })

    def test_rejects_unknown_component(self):
        with self.assertRaises(ValueError):
            AnalysisError(
                component="unknown",
                message="Failure",
                timestamp="2026-01-01T00:00:00.000000Z",
                severity="error",
            )

    def test_rejects_unknown_severity(self):
        with self.assertRaises(ValueError):
            AnalysisError(
                component="metadata_scanning",
                message="Failure",
                timestamp="2026-01-01T00:00:00.000000Z",
                severity="fatal",
            )

    def test_rejects_non_string_component(self):
        with self.assertRaises(TypeError):
            AnalysisError(
                component=[],
                message="Failure",
                timestamp="2026-01-01T00:00:00.000000Z",
                severity="error",
            )

    def test_rejects_non_string_severity(self):
        with self.assertRaises(TypeError):
            AnalysisError(
                component="metadata_scanning",
                message="Failure",
                timestamp="2026-01-01T00:00:00.000000Z",
                severity=[],
            )


class TestMediaScanResult(unittest.TestCase):

    def test_success_result(self):
        result = MediaScanResult(
            metadata=Mock(),
            errors=[],
            success=True,
        )

        self.assertIsNotNone(result.metadata)
        self.assertEqual(result.errors, [])
        self.assertTrue(result.success)

    def test_failure_result(self):
        error = AnalysisError(
            component="metadata_scanning",
            message="FFprobe failed",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="error",
        )

        result = MediaScanResult(
            metadata=None,
            errors=[error],
            success=False,
        )

        self.assertIsNone(result.metadata)
        self.assertEqual(result.errors, [error])
        self.assertFalse(result.success)

    def test_rejects_success_with_serious_errors(self):
        error = AnalysisError(
            component="metadata_scanning",
            message="FFprobe failed",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="error",
        )

        with self.assertRaises(ValueError):
            MediaScanResult(
                metadata=Mock(),
                errors=[error],
                success=True,
            )

    def test_rejects_failure_without_serious_errors(self):
        with self.assertRaises(ValueError):
            MediaScanResult(
                metadata=None,
                errors=[],
                success=False,
            )


class TestMediaScannerDiagnostics(unittest.TestCase):

    def setUp(self):
        self.scanner = MediaScanner()

    def valid_payload(self):
        return {
            "format": {"duration": "10.0", "size": "1024"},
            "streams": [{
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
                "codec_name": "h264",
                "r_frame_rate": "30/1",
                "avg_frame_rate": "30/1",
            }],
        }

    def scan_with_payload(self, payload):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                return_value=Mock(stdout=json.dumps(payload)),
            ):
                return self.scanner.scan_with_diagnostics("sample.mp4")

    def test_success_returns_metadata_without_error(self):
        result = self.scan_with_payload(self.valid_payload())

        self.assertIsInstance(result, MediaScanResult)
        self.assertIsInstance(result.metadata, MediaMetadata)
        self.assertTrue(result.success)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.metadata.filename, "sample.mp4")

    def test_missing_file_returns_error(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=False,
        ):
            result = self.scanner.scan_with_diagnostics("missing.mp4")

        self.assertFalse(result.success)
        self.assertIsNone(result.metadata)
        self.assertTrue(result.errors)
        self.assertIsInstance(result.errors[0], AnalysisError)
        self.assertEqual(result.errors[0].component, "metadata_scanning")
        self.assertEqual(result.errors[0].severity, "error")

    def test_ffprobe_failure_returns_error(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                side_effect=subprocess.CalledProcessError(1, ["ffprobe"]),
            ):
                result = self.scanner.scan_with_diagnostics("sample.mp4")

        self.assertFalse(result.success)
        self.assertIsNone(result.metadata)
        self.assertTrue(result.errors)
        self.assertIsInstance(result.errors[0], AnalysisError)

    def test_ffprobe_os_error_returns_error(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                side_effect=OSError("ffprobe executable not found"),
            ):
                result = self.scanner.scan_with_diagnostics("sample.mp4")

        self.assertFalse(result.success)
        self.assertIsNone(result.metadata)
        self.assertTrue(result.errors)
        self.assertIsInstance(result.errors[0], AnalysisError)
        self.assertEqual(result.errors[0].severity, "error")

    def test_invalid_json_returns_error(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                return_value=Mock(stdout="{invalid json"),
            ):
                result = self.scanner.scan_with_diagnostics("sample.mp4")

        self.assertFalse(result.success)
        self.assertIsNone(result.metadata)
        self.assertTrue(result.errors)
        self.assertIsInstance(result.errors[0], AnalysisError)

    def test_missing_video_stream_returns_error(self):
        payload = {
            "format": {"duration": "10.0", "size": "1024"},
            "streams": [{"codec_type": "audio"}],
        }

        result = self.scan_with_payload(payload)

        self.assertFalse(result.success)
        self.assertIsNone(result.metadata)
        self.assertTrue(result.errors)
        self.assertIsInstance(result.errors[0], AnalysisError)

    def test_unexpected_exception_returns_error(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                side_effect=RuntimeError("unexpected failure"),
            ):
                result = self.scanner.scan_with_diagnostics("sample.mp4")

        self.assertFalse(result.success)
        self.assertIsNone(result.metadata)
        self.assertTrue(result.errors)
        self.assertIsInstance(result.errors[0], AnalysisError)

    def test_error_message_is_limited_to_500_characters(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                side_effect=RuntimeError("x" * 1000),
            ):
                result = self.scanner.scan_with_diagnostics("sample.mp4")

        self.assertLessEqual(len(result.errors[0].message), 500)

    def test_error_message_does_not_expose_absolute_path(self):
        path = "/Users/example/private/video.mp4"

        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                side_effect=RuntimeError("failed to read " + path),
            ):
                result = self.scanner.scan_with_diagnostics(path)

        self.assertNotIn(path, result.errors[0].message)
        self.assertNotIn("/Users/", result.errors[0].message)

    def test_error_timestamp_uses_shared_utc_formatter(self):
        fixed_time = datetime(
            2026, 1, 2, 3, 4, 5, 6789, tzinfo=timezone.utc
        )

        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=False,
        ):
            with patch(
                "src.analyzer.media_scanner.datetime"
            ) as mocked_datetime:
                mocked_datetime.now.return_value = fixed_time
                result = self.scanner.scan_with_diagnostics("missing.mp4")

        self.assertEqual(
            result.errors[0].timestamp,
            "2026-01-02T03:04:05.006789Z",
        )

    def test_legacy_scan_matches_diagnostic_scan_on_success(self):
        payload = self.valid_payload()
        mock_result = Mock(stdout=json.dumps(payload))

        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                return_value=mock_result,
            ):
                diagnostic_result = self.scanner.scan_with_diagnostics(
                    "sample.mp4"
                )
                legacy_result = self.scanner.scan("sample.mp4")

        self.assertTrue(diagnostic_result.success)
        self.assertEqual(diagnostic_result.metadata, legacy_result)
        self.assertEqual(diagnostic_result.errors, [])

    def test_legacy_scan_returns_none_for_missing_file(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=False,
        ):
            self.assertIsNone(self.scanner.scan("missing.mp4"))

    def test_legacy_scan_returns_metadata_on_success(self):
        with patch(
            "src.analyzer.media_scanner.os.path.exists",
            return_value=True,
        ):
            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                return_value=Mock(
                    stdout=json.dumps(self.valid_payload())
                ),
            ):
                result = self.scanner.scan("sample.mp4")

        self.assertIsInstance(result, MediaMetadata)


if __name__ == "__main__":
    unittest.main()
