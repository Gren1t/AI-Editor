from dataclasses import dataclass, asdict
from typing import List, Optional

@dataclass
class MediaMetadata:
    filename: str
    duration: float
    width: int
    height: int
    fps: float
    codec: str
    has_audio: bool
    file_size: int
    avg_fps: Optional[float] = None

@dataclass
class Scene:
    start_time: float
    end_time: float
    duration: float
    frame_number: int
    end_frame: Optional[int] = None

@dataclass
class AnalysisReport:
    media: MediaMetadata
    scenes: List[Scene]
    analysis_timestamp: str
