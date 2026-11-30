"""Shared UTC datetime utilities."""

from datetime import datetime, timezone


def normalize_utc_datetime(value: datetime) -> datetime:
    """Validate an aware datetime and normalize it to UTC."""
    if not isinstance(value, datetime):
        raise TypeError("value must be a datetime")

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("value must be timezone-aware")

    return value.astimezone(timezone.utc)


def format_utc_timestamp(value: datetime) -> str:
    """Format an aware datetime as an ISO 8601 UTC timestamp."""
    normalized = normalize_utc_datetime(value)
    return normalized.isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )
