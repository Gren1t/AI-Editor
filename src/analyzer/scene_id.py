import re


SCENE_ID_PATTERN = r"^scene_[0-9a-f]{16}_[0-9]+$"

_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def generate_scene_id(sha256, start_frame):
    if not isinstance(sha256, str):
        raise TypeError("sha256 must be a string")

    if not _SHA256_PATTERN.fullmatch(sha256):
        raise ValueError("sha256 must contain exactly 64 lowercase hex characters")

    if isinstance(start_frame, bool) or not isinstance(start_frame, int):
        raise TypeError("start_frame must be an integer")

    if start_frame < 0:
        raise ValueError("start_frame must be non-negative")

    return "scene_{}_{}".format(sha256[:16], start_frame)
