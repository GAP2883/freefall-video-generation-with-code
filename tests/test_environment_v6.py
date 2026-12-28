from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

import environment_renderer_v6 as v6


class EnvironmentV6Tests(unittest.TestCase):
    def test_auto_prefers_real_ghat_photo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ghat.jpg").write_bytes(b"placeholder")
            (root / "distant_bank.jpg").write_bytes(b"placeholder")
            self.assertEqual(v6.choose_source(root, "auto").name, "ghat.jpg")

    def test_missing_photo_is_a_hard_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                v6.choose_source(Path(tmp), "auto")

    def test_photo_plate_and_finish_preserve_requested_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "ghat.jpg"
            Image.new("RGB", (1200, 900), (110, 125, 135)).save(source)
            plate = v6.load_plate(source, (960, 540), (0.5, 0.62))
            finished = v6.finish_photo(plate, "dawn", 0.55, 0.45, 23)
            self.assertEqual(finished.size, (960, 540))
            self.assertEqual(finished.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
