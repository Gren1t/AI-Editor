import json
import os
from datetime import datetime, timezone
from typing import List, Any
from src.analyzer.models import MediaMetadata, Scene, AnalysisReport
from src.analyzer.time_utils import format_utc_timestamp

class ReportGenerator:
    """Generates JSON reports for the analysis results."""

    def __init__(self, projects_dir: str = "projects/"):
        self.projects_dir = projects_dir
        os.makedirs(self.projects_dir, exist_ok=True)

    def save_reports(
    self,
    media: MediaMetadata,
    scenes: List[Scene],
    analysis_timestamp: str = None
):
        """
        Saves the media, scenes, and full analysis report to JSON files.
        """
        if analysis_timestamp is None:
            generated_at = datetime.now(timezone.utc)
            analysis_timestamp = format_utc_timestamp(generated_at)
	 # Prepare data for serialization
        media_data = vars(media)

        scenes_data = []
        for s in scenes:
            scenes_data.append({
                "start_time": s.start_time,
                "end_time": s.end_time,
                "duration": s.duration,
                "frame_number": s.frame_number
            })

        report_data = {
            "media": media_data,
            "scenes": scenes_data,
            "analysis_timestamp": analysis_timestamp
        }

        # Write individual files
        self._write_json(os.path.join(self.projects_dir, "media.json"), media_data)
        self._write_json(os.path.join(self.projects_dir, "scenes.json"), scenes_data)
        self._write_json(os.path.join(self.projects_dir, "analysis_report.json"), report_data)

    def _write_json(self, path: str, data: any):
        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
