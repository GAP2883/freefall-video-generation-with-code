from pathlib import Path
from PIL import Image
from fce.image_studio.landscape import generate_landscape

def test_landscape_dimensions(tmp_path: Path):
    out = generate_landscape(tmp_path / "scene.png", 640, 360)
    assert out.exists()
    with Image.open(out) as im:
        assert im.size == (640, 360)
        assert im.mode == "RGB"
