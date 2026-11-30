from typing import Dict, List, Optional

from src.analyzer.analysis_error import AnalysisError
from src.analyzer.models import AnalysisReport


class EngineAnalysisResult:
    """
    Result of the diagnostic analysis pipeline.

    metadata_success specifically describes metadata scanning success,
    not the success of the entire analysis pipeline.
    """

    def __init__(
        self,
        report: Optional[AnalysisReport],
        unified_report: Optional[Dict],
        errors: List[AnalysisError],
        metadata_success: bool,
    ):
        if not isinstance(metadata_success, bool):
            raise TypeError("metadata_success must be a bool")

        if report is not None and not isinstance(report, AnalysisReport):
            raise TypeError("report must be an AnalysisReport or None")

        if unified_report is not None and not isinstance(unified_report, dict):
            raise TypeError("unified_report must be a dict or None")

        if not isinstance(errors, list):
            raise TypeError("errors must be a list")

        if not all(isinstance(error, AnalysisError) for error in errors):
            raise TypeError("errors must contain only AnalysisError instances")

        serious_metadata_errors = [
            error
            for error in errors
            if error.component == "metadata_scanning"
            and error.severity in ("error", "critical")
        ]

        if metadata_success:
            if report is None:
                raise ValueError(
                    "report is required when metadata_success is True"
                )
            if serious_metadata_errors:
                raise ValueError(
                    "serious metadata_scanning errors are forbidden "
                    "when metadata_success is True"
                )
        else:
            if report is not None:
                raise ValueError(
                    "report must be None when metadata_success is False"
                )
            if unified_report is not None:
                raise ValueError(
                    "unified_report must be None when metadata_success is False"
                )
            if not serious_metadata_errors:
                raise ValueError(
                    "metadata failure requires a serious metadata_scanning error"
                )

        self.report = report
        self.unified_report = (
            dict(unified_report) if unified_report is not None else None
        )
        self.errors = list(errors)
        self.metadata_success = metadata_success
