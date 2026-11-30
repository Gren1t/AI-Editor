import hashlib
import tempfile
import unittest
from pathlib import Path

from src.analyzer.file_hash import calculate_file_sha256


class TestFileHash(unittest.TestCase):

    def test_hashes_empty_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "empty.bin"
            path.write_bytes(b"")

            result = calculate_file_sha256(path)

        self.assertEqual(
            result,
            hashlib.sha256(b"").hexdigest(),
        )

    def test_hashes_known_content(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "sample.txt"
            path.write_bytes(b"abc")

            result = calculate_file_sha256(path)

        self.assertEqual(
            result,
            "ba7816bf8f01cfea414140de5dae2223"
            "b00361a396177a9cb410ff61f20015ad",
        )

    def test_hashes_file_larger_than_one_megabyte(self):
        content = b"AI-Editor-" * 200000

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "large.bin"
            path.write_bytes(content)

            result = calculate_file_sha256(path)

        self.assertEqual(result, hashlib.sha256(content).hexdigest())

    def test_returns_lowercase_hex_digest(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "sample.txt"
            path.write_bytes(b"abc")

            result = calculate_file_sha256(path)

        self.assertEqual(len(result), 64)
        self.assertEqual(result, result.lower())
        self.assertTrue(all(c in "0123456789abcdef" for c in result))

    def test_missing_file_raises_file_not_found_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "missing.bin"

            with self.assertRaises(FileNotFoundError):
                calculate_file_sha256(path)

    def test_directory_raises_is_a_directory_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(IsADirectoryError):
                calculate_file_sha256(Path(temp_dir))


    def test_accepts_string_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / "string_path.txt"
            file_path.write_bytes(b"abc")

            result = calculate_file_sha256(str(file_path))

            self.assertEqual(
                result,
                "ba7816bf8f01cfea414140de5dae2223"
                "b00361a396177a9cb410ff61f20015ad",
            )


if __name__ == "__main__":
    unittest.main()

