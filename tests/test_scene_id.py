import unittest

from src.analyzer.scene_id import SCENE_ID_PATTERN, generate_scene_id


class TestSceneId(unittest.TestCase):

    def test_generates_expected_id(self):
        result = generate_scene_id("a" * 64, 0)

        self.assertEqual(result, "scene_" + ("a" * 16) + "_0")

    def test_uses_same_prefix_for_scenes_of_same_file(self):
        file_hash = "0123456789abcdef" + ("a" * 48)

        first = generate_scene_id(file_hash, 0)
        second = generate_scene_id(file_hash, 90)

        self.assertEqual(
            first,
            "scene_0123456789abcdef_0",
        )
        self.assertEqual(
            second,
            "scene_0123456789abcdef_90",
        )

    def test_different_file_hashes_produce_different_prefixes(self):
        first = generate_scene_id("a" * 64, 0)
        second = generate_scene_id("b" * 64, 0)

        self.assertNotEqual(first, second)

    def test_same_input_produces_same_id(self):
        file_hash = "1234567890abcdef" + ("0" * 48)

        first = generate_scene_id(file_hash, 125)
        second = generate_scene_id(file_hash, 125)

        self.assertEqual(first, second)

    def test_supports_large_frame_numbers(self):
        result = generate_scene_id("c" * 64, 1234567890)

        self.assertEqual(
            result,
            "scene_" + ("c" * 16) + "_1234567890",
        )

    def test_rejects_uppercase_hash(self):
        with self.assertRaises(ValueError):
            generate_scene_id("A" * 64, 10)

    def test_rejects_invalid_hash(self):
        invalid_hashes = [
            "",
            "a" * 63,
            "a" * 65,
            "g" * 64,
            None,
            123,
        ]

        for value in invalid_hashes:
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    generate_scene_id(value, 0)

    def test_rejects_negative_frame_number(self):
        with self.assertRaises(ValueError):
            generate_scene_id("a" * 64, -1)

    def test_rejects_boolean_frame_number(self):
        with self.assertRaises(TypeError):
            generate_scene_id("a" * 64, True)

    def test_rejects_non_integer_frame_number(self):
        with self.assertRaises(TypeError):
            generate_scene_id("a" * 64, 1.5)


    def test_generated_id_matches_pattern(self):
        result = generate_scene_id("a" * 64, 123)

        self.assertRegex(result, SCENE_ID_PATTERN)


if __name__ == "__main__":
    unittest.main()

