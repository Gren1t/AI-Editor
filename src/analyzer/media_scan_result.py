from typing import List, Optional

from src.analyzer.analysis_error import AnalysisError
from src.analyzer.models import MediaMetadata


class MediaScanResult:

    def __init__(
        self,
        metadata: Optional[MediaMetadata],
        errors: List[AnalysisError],
        success: bool,
    ):
        if not isinstance(success, bool):
            raise TypeError("success must be a boolean")

        if not isinstance(errors, list):
            raise TypeError("errors must be a list")

        if not all(isinstance(error, AnalysisError) for error in errors):
            raise TypeError("errors must contain AnalysisError instances")

        serious_errors = [
            error for error in errors
            if error.severity in ("error", "critical")
        ]

        if success:
            if metadata is None:
                raise ValueError("successful scan requires metadata")

            if serious_errors:
                raise ValueError(
                    "successful scan cannot contain error or critical errors"
                )
        else:
            if metadata is not None:
                raise ValueError("failed scan cannot contain metadata")

            if not serious_errors:
                raise ValueError(
                    "failed scan requires an error or critical error"
                )

        self.metadata = metadata
        self.errors = errors
        self.success = success
