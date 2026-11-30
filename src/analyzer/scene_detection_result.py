from typing import List

from src.analyzer.analysis_error import AnalysisError
from src.analyzer.models import Scene


class SceneDetectionResult:

    def __init__(
        self,
        scenes: List[Scene],
        errors: List[AnalysisError],
        success: bool,
    ):
        if not isinstance(success, bool):
            raise TypeError("success must be a boolean")

        if not isinstance(scenes, list):
            raise TypeError("scenes must be a list")

        if not all(isinstance(scene, Scene) for scene in scenes):
            raise TypeError("scenes must contain Scene instances")

        if not isinstance(errors, list):
            raise TypeError("errors must be a list")

        if not all(isinstance(error, AnalysisError) for error in errors):
            raise TypeError("errors must contain AnalysisError instances")

        if any(error.component != "scene_detection" for error in errors):
            raise ValueError("all errors must belong to scene_detection")

        serious_errors = [
            error for error in errors
            if error.severity in ("error", "critical")
        ]

        if success and serious_errors:
            raise ValueError(
                "successful detection cannot contain error or critical errors"
            )

        if not success and not serious_errors:
            raise ValueError(
                "failed detection requires an error or critical error"
            )

        self.scenes = list(scenes)
        self.errors = list(errors)
        self.success = success
