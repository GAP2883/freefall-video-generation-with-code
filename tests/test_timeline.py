from pathlib import Path

import pytest

from fce.renderer.timeline import resolve_shot_assets


def _plan():
    return {
        "scenes": [{
            "shots": [{
                "shot_id": "SC01-SH01",
                "assets": ["river_dawn"],
            }]
        }]
    }


def test_resolve_shot_asset_inside_project(tmp_path: Path):
    image = tmp_path / "assets" / "river.png"
    image.parent.mkdir()
    image.write_bytes(b"test-image-placeholder")
    manifest = {"assets": [{"id": "river_dawn", "path": "assets/river.png"}]}

    resolved = resolve_shot_assets(_plan(), manifest, tmp_path)

    assert resolved == [(_plan()["scenes"][0]["shots"][0], image.resolve())]


def test_reject_asset_path_escape(tmp_path: Path):
    outside = tmp_path.parent / "outside.png"
    outside.write_bytes(b"not-an-image")
    manifest = {"assets": [{"id": "river_dawn", "path": "../outside.png"}]}

    with pytest.raises(ValueError, match="escapes"):
        resolve_shot_assets(_plan(), manifest, tmp_path)
