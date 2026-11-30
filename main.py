#!/usr/bin/env python3
"""
AI Video Editor - Phase 1: Video Analyzer

CLI interface for analyzing video files using FFmpeg, PySceneDetect,
OpenCV, and generating structured reports.
"""

import argparse
import os
import sys
from src.analyzer.engine import AnalyzerEngine


def main():
    parser = argparse.ArgumentParser(
        description="AI Video Editor - Phase 1: Video Analyzer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s input/video.mp4
  %(prog)s --sensitivity 30 input/video.mp4
  %(prog)s --output ./reports input/video.mp4
        """
    )

    parser.add_argument(
        "video_path",
        help="Path to input video file"
    )

    parser.add_argument(
        "-s", "--sensitivity",
        type=float,
        default=27.0,
        help="Scene detection sensitivity (lower = more sensitive, 10-50) [default: 27.0]"
    )

    parser.add_argument(
        "-o", "--output",
        type=str,
        default="projects/",
        help="Output directory for reports and frames [default: projects/]"
    )

    parser.add_argument(
        "--frames-dir",
        type=str,
        default="previews/frames/",
        help="Directory for extracted frame thumbnails [default: previews/frames/]"
    )

    parser.add_argument(
        "--json-only",
        action="store_true",
        help="Generate JSON reports only, skip frame extraction"
    )

    args = parser.parse_args()

    # Validate video path
    if not os.path.exists(args.video_path):
        print(f"Error: Video file not found: {args.video_path}", file=sys.stderr)
        return 1

    if not os.path.isfile(args.video_path):
        print(f"Error: Path is not a file: {args.video_path}", file=sys.stderr)
        return 1

    # Map sensitivity parameter
    sensitivity = max(10.0, min(args.sensitivity, 50.0))
    if sensitivity != args.sensitivity:
        print(f"Warning: Sensitivity clamped to range [10.0, 50.0]: {sensitivity}", file=sys.stderr)

    # Initialize engine
    engine = AnalyzerEngine(
        sensitivity=sensitivity,
        output_dir=args.output,
        frames_dir=args.frames_dir
    )

    # Run analysis
    print("=" * 60)
    print("AI Video Editor - Phase 1: Video Analyzer")
    print("=" * 60)
    print(f"Input video: {args.video_path}")
    print(f"Sensitivity: {sensitivity}")
    print(f"Output directory: {args.output}")
    print("=" * 60)
    print()

    report = engine.analyze(args.video_path)

    # Report result
    print()
    print("=" * 60)
    if report:
        print("✓ Analysis completed successfully")
        print(f"  - Media: {report.media.filename}")
        print(f"  - Duration: {report.media.duration:.2f}s")
        print(f"  - Scenes detected: {len(report.scenes)}")
        print(f"  - Output directory: {args.output}")
        return 0
    else:
        print("✗ Analysis failed")
        print("  - Check the error messages above")
        return 1


if __name__ == "__main__":
    sys.exit(main())