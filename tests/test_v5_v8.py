from pathlib import Path
import pytest
from PIL import Image

from fce.image_studio.environment import generate_environment
from fce.character import render_character_clip
from fce.director import direct_storyboard
from fce.effects import build_effect_filters


@pytest.mark.parametrize("biome", ["forest","desert","temple","village","mountain"])
def test_environment_plates_are_transparent_rgba(tmp_path: Path, biome: str):
    path=generate_environment(tmp_path/f"{biome}.png",320,180,biome)
    with Image.open(path) as im:
        assert im.size==(320,180) and im.mode=="RGBA"
        assert im.getchannel("A").getbbox() is not None


def test_environment_rejects_unknown_biome(tmp_path: Path):
    with pytest.raises(ValueError):
        generate_environment(tmp_path/"x.png",biome="underwater")


def test_director_adds_shot_grammar_without_mutating_source():
    source={"scenes":[{"location":"river","heading":"River","shots":[
        {"shot_id":"a","visual_description":"wide river","action":"walk"},
        {"shot_id":"b","visual_description":"face expression","action":"dialogue"}
    ]}]}
    result=direct_storyboard(source)
    assert "director_camera" not in source["scenes"][0]["shots"][0]
    assert result["scenes"][0]["shots"][0]["director_camera"]=="slow_dolly_in"
    assert result["scenes"][0]["shots"][1]["shot_type"]=="CLOSE_UP"
    assert result["scenes"][0]["shots"][0]["render_mode"]=="PARALLAX"


def test_effect_filters_are_allowlisted():
    assert "vignette" in build_effect_filters(["rain","vignette"],640,360)
    with pytest.raises(ValueError):
        build_effect_filters(["arbitrary_filter"],640,360)


def test_character_clip_requires_ffmpeg_and_safe_settings(tmp_path: Path):
    with pytest.raises(ValueError):
        render_character_clip(tmp_path/"x.mov",640,360,24,24,action="teleport")
