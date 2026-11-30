import os
from datetime import datetime, timezone
from typing import Optional
from src.analyzer.models import AnalysisReport
from src.analyzer.engine_analysis_result import EngineAnalysisResult
from src.analyzer.media_scanner import MediaScanner
from src.analyzer.scene_detector import SceneDetector
from src.analyzer.frame_extractor import FrameExtractor
from src.analyzer.report_generator import ReportGenerator
from src.analyzer.time_utils import format_utc_timestamp


class AnalyzerEngine:
    """
    Orchestrates the video analysis pipeline:
    1. Scan media metadata
    2. Detect scenes
    3. Extract frame thumbnails
    4. Generate JSON reports
    """

    def __init__(
        self,
        sensitivity: float = 27.0,
        output_dir: str = "projects/",
        frames_dir: str = "previews/frames/"
    ):
        """
        Initialize the analyzer engine.

        :param sensitivity: Scene detection threshold (lower = more sensitive)
        :param output_dir: Directory for JSON reports
        :param frames_dir: Directory for extracted frames
        """
        self.sensitivity = sensitivity
        self.output_dir = output_dir
        self.frames_dir = frames_dir

        self.media_scanner = MediaScanner()
        self.scene_detector = SceneDetector(sensitivity=sensitivity)
        self.frame_extractor = FrameExtractor(output_dir=frames_dir)
        self.report_generator = ReportGenerator(projects_dir=output_dir)

    def analyze_with_diagnostics(
        self, video_path: str
    ) -> EngineAnalysisResult:
        """
        Run the analysis pipeline and return component diagnostics.

        metadata_success describes metadata scanning only.
        Scene detection failure does not invalidate available metadata.
        """
        print("[*] Scanning media metadata...")
        scan_result = self.media_scanner.scan_with_diagnostics(video_path)
        errors = list(scan_result.errors)

        if not scan_result.success:
            print(
                "Error: Failed to scan video file or invalid format: "
                "{}".format(video_path)
            )
            return EngineAnalysisResult(
                report=None,
                unified_report=None,
                errors=errors,
                metadata_success=False,
            )

        media_metadata = scan_result.metadata

        print("  - Duration: {:.2f}s".format(media_metadata.duration))
        print(
            "  - Resolution: {}x{}".format(
                media_metadata.width, media_metadata.height
            )
        )
        print("  - FPS: {:.2f}".format(media_metadata.fps))
        print("  - Codec: {}".format(media_metadata.codec))

        print(
            "[*] Detecting scenes (sensitivity={})...".format(
                self.sensitivity
            )
        )
        detection_result = (
            self.scene_detector.detect_scenes_with_diagnostics(video_path)
        )
        errors.extend(detection_result.errors)

        scenes = (
            detection_result.scenes if detection_result.success else []
        )
        print("  - Detected {} scene(s)".format(len(scenes)))

        print("[*] Extracting frame thumbnails...")
        frame_paths = self.frame_extractor.extract_scene_frames(
            video_path, scenes
        )
        print("  - Extracted {} frame(s)".format(len(frame_paths)))

        if frame_paths:
            contact_sheet_path = os.path.join(
                self.output_dir, "contact_sheet.jpg"
            )
            self.frame_extractor.generate_contact_sheet(
                frame_paths, contact_sheet_path
            )
            print("  - Contact sheet saved to: {}".format(
                contact_sheet_path
            ))

        analysis_completed_at = datetime.now(timezone.utc)
        analysis_timestamp = format_utc_timestamp(analysis_completed_at)

        self.report_generator.save_reports(
            media_metadata, scenes, analysis_timestamp
        )
        print("  - Reports saved to: {}".format(self.output_dir))

        report = AnalysisReport(
            media=media_metadata,
            scenes=scenes,
            analysis_timestamp=analysis_timestamp,
        )

        return EngineAnalysisResult(
            report=report,
            unified_report=None,
            errors=errors,
            metadata_success=True,
        )

    def analyze(self, video_path: str) -> Optional[AnalysisReport]:
        """
        Preserve the legacy API: return only the AnalysisReport,
        or None when metadata scanning fails.
        """
        result = self.analyze_with_diagnostics(video_path)
        return result.report
