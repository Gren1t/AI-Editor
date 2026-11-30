import unittest
from datetime import datetime, timezone, timedelta

from src.analyzer.time_utils import (
    normalize_utc_datetime,
    format_utc_timestamp,
)


class TestTimeUtils(unittest.TestCase):

    def test_zero_microseconds_are_preserved(self):
        value = datetime(2024, 1, 1, 8, 0, 0, tzinfo=timezone.utc)

        self.assertEqual(
            format_utc_timestamp(value),
            "2024-01-01T08:00:00.000000Z",
        )

    def test_non_utc_datetime_is_converted_to_utc(self):
        value = datetime(
            2024, 1, 1, 10, 0, 0, 123456,
            tzinfo=timezone(timedelta(hours=2)),
        )

        self.assertEqual(
            format_utc_timestamp(value),
            "2024-01-01T08:00:00.123456Z",
        )

    def test_naive_datetime_is_rejected(self):
        value = datetime(2024, 1, 1, 8, 0, 0)

        with self.assertRaises(ValueError):
            normalize_utc_datetime(value)

        with self.assertRaises(ValueError):
            format_utc_timestamp(value)

    def test_format_matches_fixed_microsecond_pattern(self):
        value = datetime(
            2024, 6, 15, 12, 30, 45, 654321,
            tzinfo=timezone.utc,
        )

        result = format_utc_timestamp(value)

        self.assertRegex(
            result,
            r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$",
        )

    def test_normalize_returns_utc_datetime(self):
        value = datetime(
            2024, 1, 1, 10, 0, 0,
            tzinfo=timezone(timedelta(hours=2)),
        )

        result = normalize_utc_datetime(value)

        self.assertEqual(result.tzinfo, timezone.utc)
        self.assertEqual(result.hour, 8)

    def test_non_datetime_is_rejected(self):
        with self.assertRaises(TypeError):
            normalize_utc_datetime("2024-01-01T00:00:00Z")


if __name__ == "__main__":
    unittest.main(verbosity=2)
