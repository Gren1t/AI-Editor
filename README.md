
# AI-Editor

**A local-first AI video editing project — video analysis engine.**

AI-Editor is an open-source project designed to become a local-first AI-powered video editor. Its current foundation focuses on analyzing video files, detecting scenes, extracting frames, and generating structured analysis reports.

The project is developed with an emphasis on local processing, modular architecture, and extensibility.

## Current Features

### Video Analysis
- Video metadata extraction using FFmpeg and ffprobe.
- Video scene detection using PySceneDetect.
- Frame extraction using OpenCV.
- Contact sheet generation.
- Scene timing and boundary information.

### Diagnostics and Reliability
- Structured diagnostic error reporting.
- Metadata scanning and scene detection diagnostics.
- SHA-256 file hashing.
- Stable scene identifiers.
- UTC timestamps.
- Legacy report compatibility.

### Structured Reports
- JSON analysis reports.
- Versioned JSON Schema (Draft 2020-12).
- Unified report builder.
- Report consistency validation.

## Project Structure

```text
AI-Editor/
├── main.py
├── requirements.txt
├── src/
│   └── analyzer/
│       ├── engine.py
│       ├── media_scanner.py
│       ├── scene_detector.py
│       ├── frame_extractor.py
│       ├── report_generator.py
│       ├── analysis_error.py
│       ├── consistency_validator.py
│       ├── unified_report_builder.py
│       ├── schemas/
│       └── ...
└── tests/
```

## Requirements

- Python 3.9 or newer
- FFmpeg and ffprobe
- Dependencies listed in `requirements.txt`

## Installation

Clone the repository:

```bash
git clone https://github.com/Gren1t/AI-Editor.git
cd AI-Editor
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

Install FFmpeg on macOS:

```bash
brew install ffmpeg
```

## Usage

Analyze a video:

```bash
python3 main.py input/video.mp4
```

Set scene detection sensitivity:

```bash
python3 main.py input/video.mp4 --sensitivity 30
```

Choose an output directory:

```bash
python3 main.py input/video.mp4 --output ./reports
```

Choose a directory for extracted frames:

```bash
python3 main.py input/video.mp4 --frames-dir ./frames
```

## Generated Output

The analyzer generates:

- `media.json` — video metadata.
- `scenes.json` — detected scenes.
- `analysis_report.json` — combined legacy analysis report.
- `contact_sheet.jpg` — visual overview of extracted frames, when available.
- Extracted scene frames in the configured frames directory.

## Python API

The analyzer can also be used from Python:

```python
from src.analyzer.engine import AnalyzerEngine

engine = AnalyzerEngine()

result = engine.analyze_with_diagnostics("input/video.mp4")

if result.report is not None:
    print("Analysis completed")
    print("Scenes:", len(result.report.scenes))

for error in result.errors:
    print(error)
```

The legacy API is also available:

```python
report = engine.analyze("input/video.mp4")
```

## Tests

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

## Development Status

This repository represents the verified E3 development milestone.

The current implementation provides the video analysis foundation. It is not yet a complete automatic video editor: automated editing, full video assembly, and final video rendering remain future development goals.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
