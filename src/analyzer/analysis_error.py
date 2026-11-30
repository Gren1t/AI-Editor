from typing import Dict


ALLOWED_COMPONENTS = (
    "metadata_scanning",
    "scene_detection",
    "keyframe_extraction",
    "transcription",
    "silence_detection",
)

ALLOWED_SEVERITIES = (
    "info",
    "warning",
    "error",
    "critical",
)


class AnalysisError:

    def __init__(
        self,
        component: str,
        message: str,
        timestamp: str,
        severity: str,
    ):
        if not isinstance(component, str):
            raise TypeError("component must be a string")

        if component not in ALLOWED_COMPONENTS:
            raise ValueError("Unknown analysis component")

        if not isinstance(severity, str):
            raise TypeError("severity must be a string")

        if severity not in ALLOWED_SEVERITIES:
            raise ValueError("Unknown error severity")

        if not isinstance(message, str):
            raise TypeError("message must be a string")

        if len(message) > 500:
            raise ValueError("message must not exceed 500 characters")

        if not isinstance(timestamp, str):
            raise TypeError("timestamp must be a string")

        self.component = component
        self.message = message
        self.timestamp = timestamp
        self.severity = severity

    def to_dict(self) -> Dict[str, str]:
        return {
            "component": self.component,
            "message": self.message,
            "timestamp": self.timestamp,
            "severity": self.severity,
        }
