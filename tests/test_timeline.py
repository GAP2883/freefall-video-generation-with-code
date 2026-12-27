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


def test_phone_timeline_limits_reject_more_than_sixty_seconds():
    shots = [({"duration_seconds": 12}, Path("shot.png")) for _ in range(6)]
    with pytest.raises(ValueError, match="60 seconds"):
        from fce.renderer.timeline import validate_phone_limits
        validate_phone_limits(shots, {"width": 1280, "height": 720, "fps": 24})


def test_phone_timeline_limits_reject_more_than_thirty_shots():
    shots = [({"duration_seconds": 2}, Path("shot.png")) for _ in range(31)]
    with pytest.raises(ValueError, match="1–30 shots"):
        from fce.renderer.timeline import validate_phone_limits
        validate_phone_limits(shots, {"width": 1280, "height": 720, "fps": 24})


def test_phone_timeline_limits_reject_full_hd():
    shots = [({"duration_seconds": 2}, Path("shot.png"))]
    with pytest.raises(ValueError, match="1280x720"):
        from fce.renderer.timeline import validate_phone_limits
        validate_phone_limits(shots, {"width": 1920, "height": 1080, "fps": 24})
