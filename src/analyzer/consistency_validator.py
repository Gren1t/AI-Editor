import re

from datetime import datetime, timedelta
from typing import List


DURATION_TOLERANCE = 0.01
BOUNDS_TOLERANCE = 0.01
WORD_SEGMENT_TOLERANCE = 0.01


def _get_block_d_status(analysis, component):
    """Return whether a component status is present, missing, or unreadable."""
    if component == "transcription":
        if component not in analysis:
            return "missing", None

        transcription = analysis[component]
        if not isinstance(transcription, dict):
            return "unreadable", None

        if "status" not in transcription:
            return "missing", None

        status = transcription["status"]
    else:
        if component not in analysis:
            return "missing", None

        status = analysis[component]

    if not isinstance(status, str):
        return "unreadable", None

    return "status", status


def _get_block_d_not_executed_entries(analysis):
    """Return entries, treating absent fields as empty and malformed data as unreadable."""
    if "parameters" not in analysis:
        return []

    parameters = analysis["parameters"]
    if not isinstance(parameters, dict):
        return None

    if "not_executed" not in parameters:
        return []

    entries = parameters["not_executed"]
    if not isinstance(entries, list):
        return None

    return entries



def _parse_utc_timestamp(value, label, errors):
    """Parse an ISO 8601 timestamp and require an explicit UTC timezone."""
    if not isinstance(value, str):
        errors.append("{} must be an ISO 8601 UTC timestamp".format(label))
        return None

    timestamp_pattern = (
        r"\d{4}-\d{2}-\d{2}T"
        r"\d{2}:\d{2}:\d{2}"
        r"(?:\.\d+)?"
        r"(?:Z|\+00:00)"
    )
    if re.fullmatch(timestamp_pattern, value) is None:
        errors.append("{} must be a valid ISO 8601 UTC timestamp".format(label))
        return None

    try:
        normalized = value.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        errors.append("{} must be a valid ISO 8601 timestamp".format(label))
        return None

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        errors.append("{} must include a UTC timezone".format(label))
        return None

    if parsed.utcoffset() != timedelta(0):
        errors.append("{} must use UTC timezone".format(label))
        return None

    return parsed


def validate_report_consistency(report: dict) -> List[str]:
    """
    Validate logical consistency between sections of an analysis report.

    Structural validation (required fields and data types) is handled
    separately by JSON Schema.
    """
    errors = []

    source_media = report.get("source_media", {})
    duration = source_media.get("duration")

    if not isinstance(duration, (int, float)) or isinstance(duration, bool):
        return ["source_media.duration must be a number"]

    if duration < 0:
        return ["source_media.duration cannot be negative"]

    # Analysis timestamps
    analysis = report.get("analysis", {})
    start_timestamp = _parse_utc_timestamp(
        analysis.get("timestamp"),
        "analysis.timestamp",
        errors,
    )
    completed_timestamp = _parse_utc_timestamp(
        analysis.get("completed_at"),
        "analysis.completed_at",
        errors,
    )

    if (
        start_timestamp is not None
        and completed_timestamp is not None
        and start_timestamp > completed_timestamp
    ):
        errors.append(
            "analysis.timestamp must not be later than analysis.completed_at"
        )

    legacy_timestamp = report.get("analysis_timestamp")
    if legacy_timestamp is not None:
        parsed_legacy_timestamp = _parse_utc_timestamp(
            legacy_timestamp,
            "analysis_timestamp",
            errors,
        )
        if (
            parsed_legacy_timestamp is not None
            and completed_timestamp is not None
            and parsed_legacy_timestamp != completed_timestamp
        ):
            errors.append(
                "analysis_timestamp must match analysis.completed_at"
            )

    def check_bounds(value, label):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            errors.append("{} must be a number".format(label))
            return

        if value < -BOUNDS_TOLERANCE or value > duration + BOUNDS_TOLERANCE:
            errors.append(
                "{} is outside source media duration".format(label)
            )

    def check_interval(item, label):
        start = item.get("start_time")
        end = item.get("end_time")

        check_bounds(start, label + ".start_time")
        check_bounds(end, label + ".end_time")

        if (
            isinstance(start, (int, float))
            and not isinstance(start, bool)
            and isinstance(end, (int, float))
            and not isinstance(end, bool)
            and end < start
        ):
            errors.append(
                "{}.end_time is earlier than start_time".format(label)
            )

    # Scenes
    scenes = report.get("scenes", [])
    scene_ids = set()
    scene_id_to_data = {}

    for index, scene in enumerate(scenes):
        label = "scenes[{}]".format(index)
        scene_id = scene.get("id")

        if scene_id in scene_ids:
            errors.append("Duplicate scene ID: {}".format(scene_id))
        elif scene_id is not None:
            scene_ids.add(scene_id)
            scene_id_to_data[scene_id] = scene

        check_interval(scene, label)

        start = scene.get("start_time")
        end = scene.get("end_time")
        scene_duration = scene.get("duration")

        if all(
            isinstance(value, (int, float)) and not isinstance(value, bool)
            for value in (start, end, scene_duration)
        ):
            expected_duration = end - start

            if abs(scene_duration - expected_duration) > DURATION_TOLERANCE:
                errors.append(
                    "{}.duration does not match end_time - start_time".format(
                        label
                    )
                )

        frame_number = scene.get("frame_number")
        end_frame = scene.get("end_frame")

        if (
            isinstance(frame_number, int)
            and not isinstance(frame_number, bool)
            and isinstance(end_frame, int)
            and not isinstance(end_frame, bool)
            and end_frame <= frame_number
        ):
            errors.append(
                "{}.end_frame must be greater than frame_number".format(
                    label
                )
            )

    # Keyframes
    keyframes = report.get("keyframes", [])
    keyframe_ids = set()

    for index, keyframe in enumerate(keyframes):
        label = "keyframes[{}]".format(index)
        keyframe_id = keyframe.get("id")

        if keyframe_id in keyframe_ids:
            errors.append("Duplicate keyframe ID: {}".format(keyframe_id))
        elif keyframe_id is not None:
            keyframe_ids.add(keyframe_id)

        scene_id = keyframe.get("scene_id")

        if scene_id not in scene_id_to_data:
            errors.append(
                "{} references unknown scene ID: {}".format(label, scene_id)
            )
        else:
            scene = scene_id_to_data[scene_id]
            scene_start = scene.get("frame_number")
            scene_end = scene.get("end_frame")
            keyframe_frame = keyframe.get("frame_number")

            if all(
                isinstance(value, int) and not isinstance(value, bool)
                for value in (scene_start, scene_end, keyframe_frame)
            ):
                if not scene_start <= keyframe_frame < scene_end:
                    errors.append(
                        "{} frame_number is outside referenced scene frame interval".format(
                            label
                        )
                    )

        check_bounds(keyframe.get("timestamp"), label + ".timestamp")

    # Transcription segments
    transcription = report.get("transcription", {})
    segments = transcription.get("segments", [])
    segment_ids = set()
    segment_id_to_data = {}

    for index, segment in enumerate(segments):
        label = "transcription.segments[{}]".format(index)
        segment_id = segment.get("id")

        if segment_id in segment_ids:
            errors.append("Duplicate segment ID: {}".format(segment_id))
        elif segment_id is not None:
            segment_ids.add(segment_id)
            segment_id_to_data[segment_id] = segment

        check_interval(segment, label)

    # Transcription words
    words = transcription.get("words", [])

    for index, word in enumerate(words):
        label = "transcription.words[{}]".format(index)
        check_interval(word, label)

        segment_id = word.get("segment_id")
        segment = segment_id_to_data.get(segment_id)

        if segment is None:
            errors.append(
                "{} references unknown segment ID: {}".format(
                    label, segment_id
                )
            )
            continue

        word_start = word.get("start_time")
        word_end = word.get("end_time")
        segment_start = segment.get("start_time")
        segment_end = segment.get("end_time")

        values = (
            word_start,
            word_end,
            segment_start,
            segment_end,
        )

        if all(
            isinstance(value, (int, float)) and not isinstance(value, bool)
            for value in values
        ):
            if (
                word_start < segment_start - WORD_SEGMENT_TOLERANCE
                or word_end > segment_end + WORD_SEGMENT_TOLERANCE
            ):
                errors.append(
                    "{} falls outside its referenced segment".format(label)
                )

    # Silence regions
    silence_regions = report.get("silence_regions", [])

    for index, region in enumerate(silence_regions):
        label = "silence_regions[{}]".format(index)
        check_interval(region, label)

    # Block B2: status and error consistency
    known_components = (
        "metadata_scanning",
        "scene_detection",
        "keyframe_extraction",
        "transcription",
        "silence_detection",
    )
    optional_components = {
        "keyframe_extraction",
        "transcription",
        "silence_detection",
    }
    successful_statuses = {"completed", "not_executed", "no_speech"}
    serious_severities = {"error", "critical"}

    component_statuses = {}

    for component in known_components:
        if component == "transcription":
            if "transcription" not in analysis:
                component_statuses[component] = None
                continue

            transcription = analysis["transcription"]

            if not isinstance(transcription, dict):
                continue

            if "status" not in transcription:
                continue

            status = transcription["status"]
        else:
            if component not in analysis:
                if component in optional_components:
                    component_statuses[component] = None
                continue

            status = analysis[component]

        if not isinstance(status, str):
            continue

        component_statuses[component] = status

    component_errors = {}

    for component, status in component_statuses.items():
        if status == "failed":
            component_errors.setdefault(component, [])

    for error in report.get("errors", []):
        if not isinstance(error, dict):
            continue

        component = error.get("component")

        if component in known_components:
            component_errors.setdefault(component, []).append(error)

    for component, records in component_errors.items():
        if component not in component_statuses:
            continue

        status = component_statuses[component]
        serious_records = [
            record
            for record in records
            if isinstance(record.get("severity"), str)
            and record.get("severity") in serious_severities
        ]
        found_severities = sorted({
            record["severity"] for record in serious_records
        })

        if status is None:
            if serious_records:
                errors.append(
                    "{} status is missing but matching error records "
                    "contain severity {}".format(
                        component, ", ".join(found_severities)
                    )
                )
            continue

        if status == "failed":
            if not serious_records:
                errors.append(
                    "{} status is failed but no matching error record "
                    "has severity error or critical".format(component)
                )
        elif status in successful_statuses:
            if serious_records:
                errors.append(
                    "{} status is {} but matching error records "
                    "contain severity {}".format(
                        component, status, ", ".join(found_severities)
                    )
                )
        elif status == "not_available":
            continue

    # Block D: bidirectional mapping for optional components.
    not_executed_entries = _get_block_d_not_executed_entries(analysis)
    if not_executed_entries is not None:
        for component in ("transcription", "silence_detection"):
            state, status = _get_block_d_status(analysis, component)

            if state == "unreadable":
                continue

            entry_name = (
                "whisper_transcription"
                if component == "transcription"
                else component
            )
            is_listed = entry_name in not_executed_entries

            if state == "missing":
                if is_listed:
                    errors.append(
                        "{} status missing but parameters.not_executed "
                        "contains {}".format(component, entry_name)
                    )
                continue

            if status == "not_executed" and not is_listed:
                errors.append(
                    "{} status is not_executed but "
                    "parameters.not_executed is missing {}".format(
                        component, entry_name
                    )
                )
            elif status != "not_executed" and is_listed:
                errors.append(
                    "{} status is {} but parameters.not_executed "
                    "contains {}".format(component, status, entry_name)
                )

    return errors
