import subprocess
import json
import os
import math
from datetime import datetime, timezone
from typing import Optional

from src.analyzer.models import MediaMetadata
from src.analyzer.analysis_error import AnalysisError
from src.analyzer.media_scan_result import MediaScanResult
from src.analyzer.time_utils import format_utc_timestamp


class MediaScanner:
    """Scans media files to extract technical metadata using ffprobe."""

    def __init__(self, ffprobe_path: str = "ffprobe"):
        self.ffprobe_path = ffprobe_path

    def _create_failure(self, message: str) -> MediaScanResult:
        error = AnalysisError(
            component="metadata_scanning",
            message=message[:500],
            timestamp=format_utc_timestamp(datetime.now(timezone.utc)),
            severity="error",
        )
        return MediaScanResult(
            metadata=None,
            errors=[error],
            success=False,
        )

    def scan_with_diagnostics(self, file_path: str) -> MediaScanResult:
        """Scan a media file and return metadata together with diagnostics."""

        filename = os.path.basename(file_path)

        if not os.path.exists(file_path):
            return self._create_failure(
                "Media file not found: {}".format(filename),
            )

        try:
            cmd = [
                self.ffprobe_path,
                "-v", "error",
                "-show_entries",
                "format=duration,size,bit_rate:stream=width,height,r_frame_rate,avg_frame_rate,codec_name,codec_type",
                "-of", "json",
                file_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)

            if not data or 'streams' not in data:
                return self._create_failure(
                    "FFprobe returned no stream data for {}".format(filename),
                )

            # Find video stream
            video_stream = next((s for s in data['streams'] if s['codec_type'] == 'video'), None)
            if not video_stream:
                return self._create_failure(
                    "No video stream found in {}".format(filename),
                )

            # Find audio stream
            audio_stream = next((s for s in data['streams'] if s['codec_type'] == 'audio'), None)
            has_audio = audio_stream is not None

            # Parse nominal and average FPS independently.
            def parse_positive_fps(value, default):
                try:
                    if value is None:
                        return default
                    if isinstance(value, str) and '/' in value:
                        parts = value.split('/')
                        if len(parts) != 2:
                            return default
                        numerator = float(parts[0])
                        denominator = float(parts[1])
                        if denominator == 0:
                            return default
                        parsed = numerator / denominator
                    else:
                        parsed = float(value)
                    if math.isfinite(parsed) and parsed > 0:
                        return parsed
                except (TypeError, ValueError, ZeroDivisionError, OverflowError):
                    pass
                return default

            fps = parse_positive_fps(
                video_stream.get('r_frame_rate'),
                0.0
            )
            avg_fps = parse_positive_fps(
                video_stream.get('avg_frame_rate'),
                None
            )

            metadata = MediaMetadata(
                filename=os.path.basename(file_path),
                duration=float(data['format'].get('duration', 0.0)),
                width=int(video_stream.get('width', 0)),
                height=int(video_stream.get('height', 0)),
                fps=fps,
                avg_fps=avg_fps,
                codec=video_stream.get('codec_name', 'unknown'),
                has_audio=has_audio,
                file_size=int(data['format'].get('size', 0))
            )

            return MediaScanResult(
                metadata=metadata,
                errors=[],
                success=True,
            )

        except Exception as error:
            message = "Media scan failed for {} ({})".format(
                filename,
                type(error).__name__,
            )
            return self._create_failure(message)

    def scan(self, file_path: str) -> Optional[MediaMetadata]:
        """
        Legacy interface.

        Returns MediaMetadata on success and None on failure.
        """
        result = self.scan_with_diagnostics(file_path)
        return result.metadata if result.success else None
