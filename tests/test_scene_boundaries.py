import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.analyzer.analysis_error import ALLOWED_COMPONENTS, AnalysisError
from src.analyzer.models import Scene
from src.analyzer.scene_detector import SceneDetector


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = (
    PROJECT_ROOT
    / "src"
    / "analyzer"
    / "schemas"
    / "analysis_report.v1.schema.json"
)


class TestSceneModelEndFrame(unittest.TestCase):

    def test_legacy_positional_constructor_remains_compatible(self):
        scene = Scene(0.0, 1.0, 1.0, 0)

        self.assertEqual(scene.start_time, 0.0)
        self.assertEqual(scene.end_time, 1.0)
        self.assertEqual(scene.frame_number, 0)
        self.assertIsNone(scene.end_frame)

    def test_legacy_keyword_constructor_remains_compatible(self):
        scene = Scene(
            start_time=0.0,
            end_time=1.0,
            duration=1.0,
            frame_number=0,
        )

        self.assertIsNone(scene.end_frame)

    def test_accepts_explicit_end_frame(self):
        scene = Scene(
            start_time=0.0,
            end_time=1.0,
            duration=1.0,
            frame_number=0,
            end_frame=25,
        )

        self.assertEqual(scene.end_frame, 25)


class TestSceneDetectorEndFrame(unittest.TestCase):

    def test_detector_preserves_exclusive_end_frame(self):
        video = Mock()
        video.capture = Mock()

        start = Mock()
        start.get_seconds.return_value = 1.0
        start.get_frames.return_value = 25

        end = Mock()
        end.get_seconds.return_value = 2.0
        end.get_frames.return_value = 50

        manager = Mock()
        manager.get_scene_list.return_value = [(start, end)]

        with patch(
            "src.analyzer.scene_detector.os.path.isfile",
            return_value=True,
        ), patch(
            "src.analyzer.scene_detector.open_video",
            return_value=video,
        ), patch(
            "src.analyzer.scene_detector.SceneManager",
            return_value=manager,
        ), patch(
            "src.analyzer.scene_detector.ContentDetector",
        ):
            result = SceneDetector().detect_scenes_with_diagnostics(
                "/tmp/test.mp4"
            )

        self.assertTrue(result.success)
        self.assertEqual(len(result.scenes), 1)
        self.assertEqual(result.scenes[0].frame_number, 25)
        self.assertEqual(result.scenes[0].end_frame, 50)
        self.assertGreater(
            result.scenes[0].end_frame,
            result.scenes[0].frame_number,
        )
        video.capture.release.assert_called_once_with()


@unittest.skipUnless(
    shutil.which("ffmpeg"),
    "ffmpeg is required for the generated-video integration test",
)
class TestRealSceneBoundaries(unittest.TestCase):

    def test_three_color_video_has_exact_exclusive_boundaries(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            video_path = Path(temp_dir) / "three_colors.mp4"

            command = [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f", "lavfi",
                "-i", "color=c=red:s=320x240:r=25:d=1",
                "-f", "lavfi",
                "-i", "color=c=green:s=320x240:r=25:d=1",
                "-f", "lavfi",
                "-i", "color=c=blue:s=320x240:r=25:d=1",
                "-filter_complex",
                "[0:v][1:v][2:v]concat=n=3:v=1:a=0[out]",
                "-map", "[out]",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-g", "25",
                "-sc_threshold", "0",
                str(video_path),
            ]

            subprocess.run(
                command,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            result = SceneDetector().detect_scenes_with_diagnostics(
                str(video_path)
            )

            self.assertTrue(result.success, result.errors)
            self.assertEqual(len(result.scenes), 3)

            expected_boundaries = [
                (0, 25),
                (25, 50),
                (50, 75),
            ]

            actual_boundaries = [
                (scene.frame_number, scene.end_frame)
                for scene in result.scenes
            ]

            self.assertEqual(actual_boundaries, expected_boundaries)

            for scene in result.scenes:
                self.assertGreater(scene.end_frame, scene.frame_number)

            for previous, following in zip(
                result.scenes,
                result.scenes[1:],
            ):
                self.assertEqual(
                    previous.end_frame,
                    following.frame_number,
                )

            self.assertEqual(result.scenes[-1].end_frame, 75)


class TestAnalysisErrorComponentSchema(unittest.TestCase):

    def test_allowed_components_match_schema_enum(self):
        with SCHEMA_PATH.open("r", encoding="utf-8") as file:
            schema = json.load(file)

        schema_components = (
            schema["$defs"]["error"]["properties"]["component"]["enum"]
        )

        self.assertEqual(
            set(ALLOWED_COMPONENTS),
            set(schema_components),
        )

    def test_accepts_keyframe_extraction_component(self):
        error = AnalysisError(
            component="keyframe_extraction",
            message="Keyframe extraction failed",
            timestamp="2026-01-01T00:00:00.000000Z",
            severity="error",
        )

        self.assertEqual(
            error.to_dict()["component"],
            "keyframe_extraction",
        )

    def test_rejects_frame_extraction_component(self):
        with self.assertRaises(ValueError):
            AnalysisError(
                component="frame_extraction",
                message="Unknown component",
                timestamp="2026-01-01T00:00:00.000000Z",
                severity="error",
            )


if __name__ == "__main__":
    unittest.main()
