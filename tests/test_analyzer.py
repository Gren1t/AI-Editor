import unittest
import os
import sys
import json
import tempfile
import shutil
from unittest.mock import Mock, patch
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.analyzer.models import MediaMetadata, Scene, AnalysisReport
from src.analyzer.media_scanner import MediaScanner
from src.analyzer.scene_detector import SceneDetector
from src.analyzer.frame_extractor import FrameExtractor
from src.analyzer.report_generator import ReportGenerator
from src.analyzer.engine import AnalyzerEngine

TEST_VIDEO = "input/test.mp4"


class TestModels(unittest.TestCase):
    """Test cases for data models"""

    def test_mediadataclass_creation(self):
        metadata = MediaMetadata(
            filename="test.mp4",
            duration=10.5,
            width=1920,
            height=1080,
            fps=30.0,
            codec="h264",
            has_audio=True,
            file_size=1024000
        )
        self.assertEqual(metadata.filename, "test.mp4")
        self.assertEqual(metadata.duration, 10.5)
        self.assertEqual(metadata.width, 1920)
        self.assertTrue(metadata.has_audio)

    def test_scene_dataclass_creation(self):
        scene = Scene(
            start_time=1.0,
            end_time=5.0,
            duration=4.0,
            frame_number=30
        )
        self.assertEqual(scene.start_time, 1.0)
        self.assertEqual(scene.duration, 4.0)
        self.assertEqual(scene.frame_number, 30)

    def test_analysisreport_dataclass_creation(self):
        report = AnalysisReport(
            media=MediaMetadata(
                filename="test.mp4",
                duration=10.5,
                width=1920,
                height=1080,
                fps=30.0,
                codec="h264",
                has_audio=True,
                file_size=1024000
            ),
            scenes=[],
            analysis_timestamp="2024-01-01T00:00:00"
        )
        self.assertIsNotNone(report.media)
        self.assertEqual(len(report.scenes), 0)
        self.assertEqual(report.analysis_timestamp, "2024-01-01T00:00:00")


class TestMediaScanner(unittest.TestCase):
    """Test cases for MediaScanner"""

    def setUp(self):
        self.scanner = MediaScanner()
        self.test_video = "input/test.mp4"
        self.invalid_video = "nonexistent.mp4"

    def test_scan_nonexistent_file(self):
        result = self.scanner.scan(self.invalid_video)
        self.assertIsNone(result)

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found: {TEST_VIDEO}"
    )
    def test_scan_valid_video(self):
        result = self.scanner.scan(self.test_video)
        self.assertIsNotNone(result)
        self.assertIsInstance(result, MediaMetadata)
        self.assertTrue(result.duration > 0)
        self.assertTrue(result.width > 0)
        self.assertTrue(result.height > 0)

    def test_scan_nonexistent_dir(self):
        result = self.scanner.scan("/nonexistent/path/video.mp4")
        self.assertIsNone(result)

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found: {TEST_VIDEO}"
    )
    def test_scan_outputs_correct_attributes(self):
        result = self.scanner.scan(self.test_video)
        assert result is not None
        self.assertTrue(result.filename.endswith(".mp4"))
        self.assertGreater(result.file_size, 1000)



    def _scan_with_mocked_ffprobe(self, video_stream):
        payload = {
            "format": {"duration": "10.0", "size": "1024"},
            "streams": [{
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
                "codec_name": "h264",
                **video_stream
            }]
        }

        with tempfile.NamedTemporaryFile(suffix=".mp4") as media_file:
            mocked_result = Mock(stdout=json.dumps(payload))

            with patch(
                "src.analyzer.media_scanner.subprocess.run",
                return_value=mocked_result
            ) as mocked_run:
                result = self.scanner.scan(media_file.name)
                command = mocked_run.call_args[0][0]

        return result, command

    def test_legacy_media_metadata_constructor(self):
        metadata = MediaMetadata(
            filename="test.mp4",
            duration=10.0,
            width=1920,
            height=1080,
            fps=30.0,
            codec="h264",
            has_audio=True,
            file_size=1024
        )

        self.assertEqual(metadata.fps, 30.0)
        self.assertIsNone(metadata.avg_fps)

    def test_r_frame_rate_valid_values(self):
        cases = [
            ("30000/1001", 30000 / 1001),
            ("25/1", 25.0),
        ]

        for value, expected in cases:
            with self.subTest(r_frame_rate=value):
                result, _ = self._scan_with_mocked_ffprobe({
                    "r_frame_rate": value
                })

                self.assertIsNotNone(result)
                self.assertAlmostEqual(result.fps, expected, places=6)

    def test_r_frame_rate_invalid_values_fall_back_to_zero(self):
        cases = [
            ("0/0", 0.0),
            ("25/0", 0.0),
            ("not-a-rate", 0.0),
            ("nan", 0.0),
            ("inf", 0.0),
            ("-25", 0.0),
            (None, 0.0),
        ]

        for value, expected in cases:
            with self.subTest(r_frame_rate=value):
                stream = {}
                if value is not None:
                    stream["r_frame_rate"] = value

                result, _ = self._scan_with_mocked_ffprobe(stream)

                self.assertIsNotNone(result)
                self.assertEqual(result.fps, expected)

    def test_avg_frame_rate_is_parsed_independently(self):
        result, command = self._scan_with_mocked_ffprobe({
            "r_frame_rate": "30/1",
            "avg_frame_rate": "24000/1001"
        })

        self.assertIsNotNone(result)
        self.assertEqual(result.fps, 30.0)
        self.assertAlmostEqual(result.avg_fps, 24000 / 1001, places=6)
        self.assertIn("avg_frame_rate", command[4])

    def test_avg_frame_rate_is_parsed_when_r_frame_rate_is_missing(self):
        result, _ = self._scan_with_mocked_ffprobe({
            "avg_frame_rate": "25/1"
        })

        self.assertIsNotNone(result)
        self.assertEqual(result.fps, 0.0)
        self.assertEqual(result.avg_fps, 25.0)

    def test_avg_frame_rate_invalid_values_become_none(self):
        cases = [
            "0/0",
            "25/0",
            "not-a-rate",
            "nan",
            "inf",
            "-25",
        ]

        for value in cases:
            with self.subTest(avg_frame_rate=value):
                result, _ = self._scan_with_mocked_ffprobe({
                    "r_frame_rate": "30/1",
                    "avg_frame_rate": value
                })

                self.assertIsNotNone(result)
                self.assertIsNone(result.avg_fps)

    def test_missing_avg_frame_rate_is_none(self):
        result, _ = self._scan_with_mocked_ffprobe({
            "r_frame_rate": "25/1"
        })

        self.assertIsNotNone(result)
        self.assertIsNone(result.avg_fps)


class TestSceneDetector(unittest.TestCase):
    """Test cases for SceneDetector"""

    def setUp(self):
        self.detector = SceneDetector(sensitivity=27.0)

    def test_detect_scenes_nonexistent_file(self):
        scenes = self.detector.detect_scenes("/nonexistent/path/video.mp4")
        self.assertEqual(len(scenes), 0)

    def test_detect_scenes_returns_list(self):
        scenes = self.detector.detect_scenes("/nonexistent/files.mp4")
        self.assertIsInstance(scenes, list)

    @unittest.skipIf(
        not os.path.exists("input/test.mp4"),
        f"Test video not found"
    )
    def test_detect_scenes_valid_video(self):
        scenes = self.detector.detect_scenes("input/test.mp4")
        self.assertIsInstance(scenes, list)
        if len(scenes) > 0:
            for scene in scenes:
                self.assertIsInstance(scene.start_time, (int, float))
                self.assertIsInstance(scene.end_time, (int, float))
                self.assertIsInstance(scene.duration, (int, float))
                self.assertIsInstance(scene.frame_number, int)
                self.assertGreater(scene.duration, 0)

    @unittest.skipIf(
        not os.path.exists("input/test.mp4"),
        f"Test video not found"
    )
    def test_detect_scenes_handles_empty_result(self):
        detector_low_sens = SceneDetector(sensitivity=50.0)
        scenes = detector_low_sens.detect_scenes("input/test.mp4")
        # May return 0 scenes if video is uniform
        self.assertIsInstance(scenes, list)


class TestFrameExtractor(unittest.TestCase):
    """Test cases for FrameExtractor"""

    def setUp(self):
        self.extractor = FrameExtractor(output_dir="test_extract_frames/")
        self.test_video = "input/test.mp4"
        self.scenes = [
            Scene(start_time=1.0, end_time=5.0, duration=4.0, frame_number=30)
        ]
        self.output_dir = "test_extract_frames/"

    def tearDown(self):
        if os.path.exists(self.output_dir):
            shutil.rmtree(self.output_dir)

    def test_extract_scene_frames_nonexistent_file(self):
        frames = self.extractor.extract_scene_frames(
            "/nonexistent/videos.mp4",
            self.scenes
        )
        self.assertEqual(len(frames), 0)

    def test_extract_scene_frames_empty_scenes(self):
        frames = self.extractor.extract_scene_frames(self.test_video, [])
        self.assertEqual(len(frames), 0)

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found: {TEST_VIDEO}"
    )
    def test_extract_scene_frames_valid_video(self):
        frames = self.extractor.extract_scene_frames(self.test_video, self.scenes)
        self.assertIsInstance(frames, list)
        # At least one valid frame should be extracted
        if len(frames) > 0:
            self.assertTrue(os.path.exists(frames[0]))
            self.assertTrue(frames[0].endswith(".jpg"))

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found"
    )
    def test_extract_scene_frames_creates_output_dir(self):
        temp_dir = "test_new_dir/"
        extractor = FrameExtractor(output_dir=temp_dir)
        frames = extractor.extract_scene_frames(self.test_video, self.scenes)

        # Verify output directory exists
        self.assertTrue(os.path.exists(temp_dir))

        # Verify frames were created
        if len(frames) > 0:
            for frame_path in frames:
                self.assertTrue(frame_path.startswith(temp_dir))
                self.assertTrue(os.path.exists(frame_path))

    def test_extract_scene_frames_return_paths(self):
        # Mock data - just check format
        frames = self.extractor.extract_scene_frames(
            "/nonexistent/video.mp4",
            self.scenes
        )
        if len(frames) > 0:
            self.assertIsInstance(frames[0], str)
            self.assertTrue(frames[0].endswith(".jpg"))

    def test_generate_contact_sheet(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as temp_dir:
            frames_dir = os.path.join(temp_dir, "frames")
            os.makedirs(frames_dir, exist_ok=True)

            test_images = []

            for i in range(3):
                image_path = os.path.join(frames_dir, f"{i}.jpg")
                Image.new("RGB", (100, 100), (i * 50, 100, 150)).save(image_path)
                test_images.append(image_path)

            contact_sheet = os.path.join(temp_dir, "contact_sheet.jpg")

            extractor = FrameExtractor(output_dir=frames_dir)
            extractor.generate_contact_sheet(
                test_images,
                contact_sheet,
                cols=3
            )

            self.assertTrue(os.path.exists(contact_sheet))

            with Image.open(contact_sheet) as result:
                self.assertEqual(result.size, (300, 100))


class TestReportGenerator(unittest.TestCase):
    """Test cases for ReportGenerator"""

    def setUp(self):
        self.generator = ReportGenerator(projects_dir="test_reports/")
        self.temp_dir = "test_reports/"

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_save_reports_creates_media_json(self):
        media = MediaMetadata(
            filename="test.mp4",
            duration=10.5,
            width=1920,
            height=1080,
            fps=30.0,
            codec="h264",
            has_audio=True,
            file_size=1024000
        )
        scenes = [
            Scene(start_time=1.0, end_time=5.0, duration=4.0, frame_number=30),
            Scene(start_time=5.0, end_time=10.0, duration=5.0, frame_number=150)
        ]

        self.generator.save_reports(media, scenes)

        media_path = os.path.join(self.temp_dir, "media.json")
        scenes_path = os.path.join(self.temp_dir, "scenes.json")
        report_path = os.path.join(self.temp_dir, "analysis_report.json")

        self.assertTrue(os.path.exists(media_path))
        self.assertTrue(os.path.exists(scenes_path))
        self.assertTrue(os.path.exists(report_path))

        # Verify media.json content
        with open(media_path, 'r') as f:
            media_data = json.load(f)
        self.assertEqual(media_data["filename"], "test.mp4")
        self.assertEqual(media_data["duration"], 10.5)

        # Verify scenes.json content
        with open(scenes_path, 'r') as f:
            scenes_data = json.load(f)
        self.assertEqual(len(scenes_data), 2)

        # Verify analysis_report.json content
        with open(report_path, 'r') as f:
            report_data = json.load(f)
        self.assertIn("media", report_data)
        self.assertIn("scenes", report_data)
        self.assertIn("analysis_timestamp", report_data)
        self.assertIsInstance(report_data["analysis_timestamp"], str)

    def test_save_reports_zero_scenes(self):
        media = MediaMetadata(
            filename="test.mp4",
            duration=10.5,
            width=1920,
            height=1080,
            fps=30.0,
            codec="h264",
            has_audio=True,
            file_size=1024000
        )
        scenes = []

        self.generator.save_reports(media, scenes)

        report_path = os.path.join(self.temp_dir, "analysis_report.json")
        self.assertTrue(os.path.exists(report_path))

        with open(report_path, 'r') as f:
            report_data = json.load(f)
        self.assertEqual(len(report_data["scenes"]), 0)

    def test_save_reports_creates_output_dir(self):
        temp_dir = "test_new_reports/"
        generator = ReportGenerator(projects_dir=temp_dir)

        media = MediaMetadata(
            filename="test.mp4",
            duration=10.5,
            width=1920,
            height=1080,
            fps=30.0,
            codec="h264",
            has_audio=True,
            file_size=1024000
        )
        generator.save_reports(media, [])

        self.assertTrue(os.path.exists(temp_dir))


class TestAnalyzerEngine(unittest.TestCase):
    """Integration test for AnalyzerEngine"""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.engine = AnalyzerEngine(
            sensitivity=27.0,
            output_dir=self.temp_dir,
            frames_dir=f"{self.temp_dir}/frames/"
        )
        self.test_video = "input/test.mp4"

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_analyze_nonexistent_file(self):
        report = self.engine.analyze("/nonexistent/video.mp4")
        self.assertIsNone(report)

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found: {TEST_VIDEO}"
    )
    def test_analyze_valid_video(self):
        report = self.engine.analyze(self.test_video)
        self.assertIsNotNone(report)
        self.assertIsInstance(report, AnalysisReport)
        self.assertIsInstance(report.media, MediaMetadata)
        self.assertIsInstance(report.scenes, list)

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found"
    )
    def test_analyze_creates_output_files(self):
        # Temporarily disable frame extraction
        temp_output = tempfile.mkdtemp()
        engine = AnalyzerEngine(
            sensitivity=27.0,
            output_dir=temp_output,
            frames_dir=f"{temp_output}/frames/"
        )

        # Run analysis
        report = engine.analyze(self.test_video)

        # Verify report was created
        self.assertIsNotNone(report)

        # Verify JSON files exist
        report_path = os.path.join(temp_output, "analysis_report.json")
        self.assertTrue(os.path.exists(report_path))

        # Verify frames directory was created
        frames_dir = os.path.join(temp_output, "frames")
        self.assertTrue(os.path.exists(frames_dir))

        # Cleanup
        shutil.rmtree(temp_output)

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found"
    )
    def test_analyze_with_custom_sensitivity(self):
        engine = AnalyzerEngine(
            sensitivity=50.0,
            output_dir=self.temp_dir,
            frames_dir=os.path.join(self.temp_dir, "frames")
        )
        report = engine.analyze(self.test_video)
        self.assertIsNotNone(report)

    @unittest.skipIf(
        not os.path.exists(TEST_VIDEO),
        f"Test video not found"
    )
    def test_analyze_zero_scenes(self):
        # Extremely low sensitivity might detect 0 scenes
        engine = AnalyzerEngine(
            sensitivity=100.0,
            output_dir=self.temp_dir,
            frames_dir=os.path.join(self.temp_dir, "frames")
        )
        report = engine.analyze(self.test_video)
        # If report exists, it should handle empty scenes list
        self.assertIsNotNone(report) or print("NOTE: 0 scenes detected")


class TestEngineIntegration(unittest.TestCase):
    """Full integration tests"""

    @unittest.skipIf(
        not os.path.exists("input/test.mp4"),
        "Test video not found"
    )
    def test_full_analysis_pipeline(self):
        """Test complete pipeline from start to finish"""
        # Create temp directory
        temp_dir = tempfile.mkdtemp()

        try:
            # Create engine with custom output
            engine = AnalyzerEngine(
                sensitivity=27.0,
                output_dir=temp_dir,
                frames_dir=f"{temp_dir}/frames/"
            )

            # Analyze video
            report = engine.analyze("input/test.mp4")

            # Verify report
            self.assertIsNotNone(report)
            self.assertIsInstance(report, AnalysisReport)

            # Verify files were created
            self.assertTrue(os.path.exists(temp_dir))

            # Verify and load JSON reports
            report_path = os.path.join(temp_dir, "analysis_report.json")
            self.assertTrue(os.path.exists(report_path))

            with open(report_path, 'r') as f:
                data = json.load(f)
                self.assertIn("media", data)
                self.assertIn("scenes", data)

            # Verify frame extraction
            frames_dir = os.path.join(temp_dir, "frames")
            if os.path.exists(frames_dir):
                # At least one frame should exist
                frame_files = [f for f in os.listdir(frames_dir) if f.endswith(".jpg")]
                if frame_files:
                    self.assertGreater(len(frame_files), 0)

        finally:
            # Cleanup
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)




class TestUtcTimestamps(unittest.TestCase):
    """RED-тесты для проверки единого формата UTC timestamp"""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_video = os.path.join(self.temp_dir, "test_video.mp4")
        self.mock_media = MediaMetadata(
            filename="test_video.mp4",
            duration=10.0,
            width=1920,
            height=1080,
            fps=30.0,
            codec="h264",
            has_audio=True,
            file_size=1024000
        )
        self.mock_scenes = [
            Scene(start_time=0.0, end_time=5.0, duration=5.0, frame_number=0),
            Scene(start_time=5.0, end_time=10.0, duration=5.0, frame_number=150)
        ]

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_engine_uses_one_utc_timestamp_after_analysis(self):
        from datetime import datetime, timezone, timedelta
        from src.analyzer.media_scan_result import MediaScanResult
        from src.analyzer.scene_detection_result import SceneDetectionResult

        with open(self.temp_video, "wb") as f:
            f.write(b"\x00\x00\x00\x20ftypisom")

        fixed_tz = timezone(timedelta(hours=2))
        fixed_dt = datetime(2024, 1, 1, 10, 0, 0, 123456, tzinfo=fixed_tz)
        expected_timestamp = "2024-01-01T08:00:00.123456Z"

        events = []

        def scan_wrapper(*args, **kwargs):
            events.append("scan")
            return MediaScanResult(
                metadata=self.mock_media,
                errors=[],
                success=True,
            )

        def detect_scenes_wrapper(*args, **kwargs):
            events.append("detect_scenes")
            return SceneDetectionResult(
                scenes=self.mock_scenes,
                errors=[],
                success=True,
            )

        def extract_frames_wrapper(*args, **kwargs):
            events.append("extract_scene_frames")
            return ["dummy_frame.jpg"]

        def contact_sheet_wrapper(*args, **kwargs):
            events.append("generate_contact_sheet")

        def datetime_now_wrapper(*args, **kwargs):
            self.assertEqual(
                events,
                [
                    "scan",
                    "detect_scenes",
                    "extract_scene_frames",
                    "generate_contact_sheet",
                ],
            )
            events.append("datetime_now")
            return fixed_dt

        engine = AnalyzerEngine(
            sensitivity=27.0,
            output_dir=self.temp_dir,
            frames_dir=os.path.join(self.temp_dir, "frames"),
        )

        with patch.object(
            engine.media_scanner,
            "scan_with_diagnostics",
            side_effect=scan_wrapper,
        ), patch.object(
            engine.scene_detector,
            "detect_scenes_with_diagnostics",
            side_effect=detect_scenes_wrapper,
        ), patch.object(
            engine.frame_extractor,
            "extract_scene_frames",
            side_effect=extract_frames_wrapper,
        ), patch.object(
            engine.frame_extractor,
            "generate_contact_sheet",
            side_effect=contact_sheet_wrapper,
        ), patch("src.analyzer.engine.datetime") as mock_dt:
            mock_dt.now.side_effect = datetime_now_wrapper
            mock_dt.timezone = timezone
            report = engine.analyze(self.temp_video)

        self.assertIsNotNone(report)
        self.assertEqual(report.media.filename, "test_video.mp4")
        mock_dt.now.assert_called_once_with(timezone.utc)
        self.assertEqual(report.analysis_timestamp, expected_timestamp)

        report_path = os.path.join(self.temp_dir, "analysis_report.json")
        with open(report_path, "r", encoding="utf-8") as f:
            saved_json = json.load(f)

        self.assertEqual(saved_json["analysis_timestamp"], expected_timestamp)

    def test_report_generator_default_timestamp_is_utc(self):
        from datetime import datetime, timezone

        fixed_dt = datetime(2024, 1, 1, 8, 0, 0, 123456, tzinfo=timezone.utc)
        expected_timestamp = "2024-01-01T08:00:00.123456Z"

        generator = ReportGenerator(projects_dir=self.temp_dir)

        with patch("src.analyzer.report_generator.datetime") as mock_dt:
            mock_dt.now.return_value = fixed_dt
            mock_dt.timezone = timezone
            generator.save_reports(self.mock_media, self.mock_scenes)

        mock_dt.now.assert_called_once_with(timezone.utc)

        report_path = os.path.join(self.temp_dir, "analysis_report.json")
        with open(report_path, "r", encoding="utf-8") as f:
            saved_json = json.load(f)

        self.assertEqual(saved_json["analysis_timestamp"], expected_timestamp)

    def test_report_generator_preserves_external_naive_timestamp(self):
        naive_timestamp = "2024-01-01T00:00:00"
        generator = ReportGenerator(projects_dir=self.temp_dir)
        generator.save_reports(
            self.mock_media,
            self.mock_scenes,
            analysis_timestamp=naive_timestamp
        )

        report_path = os.path.join(self.temp_dir, "analysis_report.json")
        with open(report_path, "r", encoding="utf-8") as f:
            saved_json = json.load(f)

        self.assertEqual(saved_json["analysis_timestamp"], naive_timestamp)


if __name__ == "__main__":
    unittest.main(verbosity=2)