import cv2
import os
from PIL import Image
from typing import List
from src.analyzer.models import Scene

class FrameExtractor:
    """Extracts representative frames and generates thumbnails from detected scenes."""

    def __init__(self, output_dir: str = "previews/frames/"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def extract_scene_frames(self, video_path: str, scenes: List[Scene]) -> List[str]:
        """
        Extracts one frame from the middle of each scene.
        Returns a list of paths to the extracted frames.
        """
        extracted_paths = []
        if not scenes:
            return extracted_paths

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return extracted_paths

        try:
            for i, scene in enumerate(scenes):
                # Extract frame from the middle of the scene to avoid transition artifacts
                mid_time = scene.start_time + (scene.duration / 2)

                # Set position in milliseconds
                cap.set(cv2.CAP_PROP_POS_MSEC, mid_time * 1000)
                ret, frame = cap.read()

                if ret:
                    frame_path = os.path.join(self.output_dir, f"scene_{i:03d}.jpg")
                    # Convert BGR to RGB for Pillow/standard JPEG compatibility
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    img = Image.fromarray(rgb_frame)
                    img.save(frame_path, quality=90)
                    extracted_paths.append(frame_path)
                else:
                    continue
        finally:
            cap.release()

        return extracted_paths

    def generate_contact_sheet(self, frame_paths: List[str], output_path: str, cols: int = 5):
        """
        Creates a single contact sheet image containing all extracted frames.
        """
        if not frame_paths:
            return

        images = []
        for path in frame_paths:
            try:
                img = Image.open(path)
                # Resize for the contact sheet
                img.thumbnail((200, 200))
                images.append(img)
            except Exception:
                continue

        if not images:
            return

        # Calculate grid size
        num_images = len(images)
        rows = (num_images + cols - 1) // cols

        # Determine max width and height for the grid
        max_w = max(img.width for img in images)
        max_h = max(img.height for img in images)

        contact_sheet = Image.new('RGB', (cols * max_w, rows * max_h), (255, 255, 255))

        for idx, img in enumerate(images):
            r = idx // cols
            c = idx % cols
            contact_sheet.paste(img, (c * max_w, r * max_h))

        contact_sheet.save(output_path)
