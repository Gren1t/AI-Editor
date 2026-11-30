import hashlib
from pathlib import Path


def calculate_file_sha256(path, block_size=1024 * 1024):
    if isinstance(path, str):
        path = Path(path)
    elif not isinstance(path, Path):
        raise TypeError("path must be str or pathlib.Path")

    if isinstance(block_size, bool) or not isinstance(block_size, int):
        raise TypeError("block_size must be an integer")

    if block_size <= 0:
        raise ValueError("block_size must be positive")

    digest = hashlib.sha256()

    with path.open("rb") as file:
        while True:
            chunk = file.read(block_size)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()
