from pathlib import Path

import pytest
from PIL import Image

from fce.image_studio.parallax import generate_parallax_layers


def test_parallax_layers_are_full_size_rgba_and_separate(tmp_path: Path):
    layers = generate_parallax_layers(tmp_path / "layers", 640, 360, seed=4)
    assert set(layers) == {"background", "midground", "foreground"}
    for path in layers.values():
        with Image.open(path) as image:
            assert image.size == (640, 360)
            assert image.mode == "RGBA"
    with Image.open(layers["midground"]) as image:
        assert image.getchannel("A").getbbox() is not None
        assert image.getpixel((0, 0))[3] == 0


@pytest.mark.parametrize("width,height", [(319, 360), (640, 179), (1282, 720), (641, 360)])
def test_parallax_rejects_unsafe_dimensions(tmp_path: Path, width: int, height: int):
    with pytest.raises(ValueError):
        generate_parallax_layers(tmp_path, width, height)
