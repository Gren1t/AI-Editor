"""Assembler for Unified Analysis Report v1."""

import re
import uuid
from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, List, Optional

from src.analyzer.time_utils import (
    format_utc_timestamp,
    normalize_utc_datetime,
)

_SHA256_PATTERN = re.compile(r"^[a-fA-F0-9]{64}$")


class UnifiedReportBuilder:
    """Assemble already-prepared v1 data without running analysis."""

    def build(
        self,
        source_media: Dict[str, Any],
        scenes: List[Dict[str, Any]],
        keyframes: List[Dict[str, Any]],
        statuses: Dict[str, Any],
        errors: List[Dict[str, Any]],
        analysis_started_at: datetime,
        analysis_completed_at: datetime,
        analysis_id: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self._require_dict(source_media, "source_media")
        self._require_dict(statuses, "statuses")
        self._require_list_of_dicts(scenes, "scenes")
        self._require_list_of_dicts(keyframes, "keyframes")
        self._require_list_of_dicts(errors, "errors")

        if "metadata_scanning" not in statuses:
            raise ValueError("statuses must include metadata_scanning")
        if "scene_detection" not in statuses:
            raise ValueError("statuses must include scene_detection")

        if parameters is not None:
            self._require_dict(parameters, "parameters")

        self._validate_sha256(source_media)

        started = self._normalize_datetime(
            analysis_started_at, "analysis_started_at"
        )
        completed = self._normalize_datetime(
            analysis_completed_at, "analysis_completed_at"
        )

        if started > completed:
            raise ValueError(
                "analysis_started_at must not be later than "
                "analysis_completed_at"
            )

        if analysis_id is None:
            report_id = str(uuid.uuid4())
        else:
            report_id = self._validate_analysis_id(analysis_id)

        # keyframe_extraction is intentionally excluded from E1.
        analysis_statuses = {
            key: deepcopy(value)
            for key, value in statuses.items()
            if key != "keyframe_extraction"
        }

        analysis = {
            **analysis_statuses,
            "timestamp": self._format_datetime(started),
            "completed_at": self._format_datetime(completed),
        }

        if parameters is not None:
            analysis["parameters"] = deepcopy(parameters)

        report = {
            "schema_version": "1.0.0",
            "analysis_id": report_id,
            "source_media": deepcopy(source_media),
            "analysis": analysis,
            "scenes": deepcopy(scenes),
        }

        if keyframes:
            report["keyframes"] = deepcopy(keyframes)

        if errors:
            report["errors"] = deepcopy(errors)

        return report

    @staticmethod
    def _require_dict(value: Any, name: str) -> None:
        if not isinstance(value, dict):
            raise TypeError("{} must be a dictionary".format(name))

    @staticmethod
    def _require_list_of_dicts(value: Any, name: str) -> None:
        if not isinstance(value, list):
            raise TypeError("{} must be a list".format(name))
        if any(not isinstance(item, dict) for item in value):
            raise TypeError(
                "Every item in {} must be a dictionary".format(name)
            )

    @staticmethod
    def _validate_sha256(source_media: Dict[str, Any]) -> None:
        if "sha256" not in source_media:
            return

        value = source_media["sha256"]
        if not isinstance(value, str) or not _SHA256_PATTERN.fullmatch(value):
            raise ValueError("source_media.sha256 must contain 64 hex characters")

    @staticmethod
    def _normalize_datetime(value: datetime, name: str) -> datetime:
        try:
            return normalize_utc_datetime(value)
        except TypeError:
            raise TypeError("{} must be a datetime".format(name))
        except ValueError:
            raise ValueError("{} must be timezone-aware".format(name))

    @staticmethod
    def _format_datetime(value: datetime) -> str:
        return format_utc_timestamp(value)

    @staticmethod
    def _validate_analysis_id(value: str) -> str:
        if not isinstance(value, str):
            raise TypeError("analysis_id must be a string")

        try:
            parsed = uuid.UUID(value)
        except (ValueError, AttributeError, TypeError):
            raise ValueError("analysis_id must be a canonical lowercase UUID")

        if str(parsed) != value:
            raise ValueError("analysis_id must be a canonical lowercase UUID")

        return value
