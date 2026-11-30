import os
import tempfile
import unittest

from unittest.mock import patch

from src.analyzer.engine import AnalyzerEngine


class TestLegacyMetadataFailure(unittest.TestCase):

    def test_analyze_returns_none_and_writes_no_reports(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            video_path = os.path.join(temp_dir, "input.mp4")
            output_dir = os.path.join(temp_dir, "projects")
            frames_dir = os.path.join(temp_dir, "frames")

            with open(video_path, "wb") as file:
                file.write(b"test")

            engine = AnalyzerEngine(
                output_dir=output_dir,
                frames_dir=frames_dir,
            )

            from src.analyzer.media_scan_result import MediaScanResult
            from src.analyzer.analysis_error import AnalysisError

            failure = MediaScanResult(
                metadata=None,
                errors=[
                    AnalysisError(
                        component="metadata_scanning",
                        message="Test metadata failure",
                        timestamp="2026-01-01T00:00:00.000000Z",
                        severity="error",
                    )
                ],
                success=False,
            )

            with patch.object(
                engine.media_scanner,
                "scan_with_diagnostics",
                return_value=failure,
            ), patch.object(
                engine.report_generator,
                "save_reports",
            ) as save_reports:
                result = engine.analyze(video_path)

            self.assertIsNone(result)
            save_reports.assert_not_called()

            for filename in (
                "media.json",
                "scenes.json",
                "analysis_report.json",
            ):
                self.assertFalse(
                    os.path.exists(os.path.join(output_dir, filename))
                )


if __name__ == "__main__":
    unittest.main()
