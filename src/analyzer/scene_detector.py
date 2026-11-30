import os
import re
from datetime import datetime, timezone
from typing import List

from scenedetect import ContentDetector, SceneManager, open_video

from src.analyzer.analysis_error import AnalysisError
from src.analyzer.models import Scene
from src.analyzer.scene_detection_result import SceneDetectionResult
from src.analyzer.time_utils import format_utc_timestamp


class SceneDetector:
    """Detects scenes in a video using PySceneDetect."""

    def __init__(self, sensitivity: float = 27.0):
        self.threshold = sensitivity

    def detect_scenes(self, video_path: str) -> List[Scene]:
        """Preserve the legacy API and return type."""
        result = self.detect_scenes_with_diagnostics(video_path)

        if not result.success and os.path.exists(video_path):
            print("Scene detection failed: {}".format(result.errors[0].message))

        return result.scenes if result.success else []

    def detect_scenes_with_diagnostics(
        self,
        video_path: str,
    ) -> SceneDetectionResult:
        """Detect scenes and return structured diagnostics."""
        if not os.path.isfile(video_path):
            return self._create_failure(
                "Video file not found: {}".format(os.path.basename(video_path))
            )

        scenes_list = []
        video = None

        try:
            video = open_video(video_path)

            scene_manager = SceneManager()
            scene_manager.add_detector(
                ContentDetector(threshold=self.threshold)
            )
            scene_manager.detect_scenes(video)

            scene_list = scene_manager.get_scene_list()

            for start_time, end_time in scene_list:
                start_sec = float(start_time.get_seconds())
                end_sec = float(end_time.get_seconds())

                scenes_list.append(
                    Scene(
                        start_time=start_sec,
                        end_time=end_sec,
                        duration=end_sec - start_sec,
                        frame_number=int(start_time.get_frames()),
                        end_frame=int(end_time.get_frames()),
                    )
                )

            return SceneDetectionResult(
                scenes=scenes_list,
                errors=[],
                success=True,
            )

        except Exception as error:
            message = self._sanitize_error_message(str(error), video_path)
            return self._create_failure(message)

        finally:
            if video is not None:
                video.capture.release()

    @staticmethod
    def _sanitize_error_message(message: str, video_path: str) -> str:
        basename = os.path.basename(video_path)

        if video_path:
            message = message.replace(video_path, basename)

        message = re.sub(
            r'(?<![\w:/])/(?:[^/\s:]+/)*[^/\s:]+',
            lambda match: os.path.basename(match.group(0)),
            message,
        )

        return message[:500]

    @staticmethod
    def _create_failure(message: str) -> SceneDetectionResult:
        error = AnalysisError(
            component="scene_detection",
            message=message[:500],
            timestamp=format_utc_timestamp(datetime.now(timezone.utc)),
            severity="error",
        )

        return SceneDetectionResult(
            scenes=[],
            errors=[error],
            success=False,
        )
