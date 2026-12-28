from pathlib import Path
import wave

import pytest

from fce.production import _scene_plate, _write_stereo_wav, _voice_tracks


def test_scene_plate_is_full_resolution_and_nonempty(tmp_path: Path):
    path = tmp_path / "plate.png"
    _scene_plate(
        path,
        {"shot_type": "WIDE"},
        {"heading": "सुबह का गाँव", "location": "riverside village"},
        seed=41,
        w=640,
        h=360,
    )
    from PIL import Image
    with Image.open(path) as image:
        assert image.size == (640, 360)
        assert image.mode == "RGB"
    assert path.stat().st_size > 10_000


def test_procedural_score_is_stereo_pcm(tmp_path: Path):
    path = tmp_path / "score.wav"
    _write_stereo_wav(path, 1.0)
    with wave.open(str(path), "rb") as audio:
        assert audio.getnchannels() == 2
        assert audio.getframerate() == 44100
        assert audio.getnframes() == 44100


def test_dialogue_cannot_silently_fall_back_to_no_voice(tmp_path: Path, monkeypatch):
    import fce.production as production
    monkeypatch.setattr(production.shutil, "which", lambda name: None)
    plan = {
        "language": "hi",
        "scenes": [{
            "shots": [{
                "duration_seconds": 4,
                "dialogue": [{"speaker": "कृष्ण", "text": "राधे, प्रेम में सबसे बड़ा सत्य क्या है?"}],
            }]
        }],
    }
    with pytest.raises(RuntimeError, match="Hindi voice is required"):
        _voice_tracks(plan, tmp_path)


def test_silent_storyboard_is_rejected(tmp_path: Path, monkeypatch):
    import fce.production as production
    monkeypatch.setattr(production.shutil, "which", lambda name: "/fake/espeak")
    plan = {"language": "hi", "scenes": [{"shots": [{"duration_seconds": 4, "dialogue": []}]}]}
    with pytest.raises(RuntimeError, match="No dialogue or narration"):
        _voice_tracks(plan, tmp_path)

def test_establishing_and_character_shots_have_distinct_compositions(tmp_path: Path):
    from PIL import Image, ImageChops

    wide = tmp_path / "wide.png"
    dialogue = tmp_path / "dialogue.png"
    _scene_plate(
        wide,
        {
            "shot_type": "EXTREME_WIDE_ESTABLISHING",
            "visual_description": "A broad cinematic view of a quiet Indian village at dawn.",
            "action": "The sky gradually brightens.",
        },
        {"heading": "सुबह का गाँव", "location": "riverside village", "characters": ["राधा"]},
        seed=17, w=640, h=360,
    )
    _scene_plate(
        dialogue,
        {
            "shot_type": "MEDIUM_TWO_SHOT",
            "visual_description": "Krishna and Radha face one another in a temple courtyard.",
            "action": "They speak calmly.",
        },
        {"heading": "मंदिर का आँगन", "location": "temple courtyard", "characters": ["राधा", "कृष्ण"]},
        seed=18, w=640, h=360,
    )
    with Image.open(wide) as a, Image.open(dialogue) as b:
        assert a.size == b.size == (640, 360)
        assert ImageChops.difference(a, b).getbbox() is not None
    assert wide.stat().st_size > 10_000
    assert dialogue.stat().st_size > 10_000


def test_closeup_hands_uses_a_different_plate_than_full_character(tmp_path: Path):
    from PIL import Image, ImageChops

    close = tmp_path / "hands.png"
    medium = tmp_path / "radha.png"
    scene = {"heading": "सुबह का गाँव", "location": "riverside village", "characters": ["राधा"]}
    _scene_plate(close, {
        "shot_type": "CLOSE_UP",
        "visual_description": "Close view of Radha's hands shielding the diya flame.",
        "action": "The wick catches fire.",
    }, scene, seed=22, w=640, h=360)
    _scene_plate(medium, {
        "shot_type": "MEDIUM",
        "visual_description": "Radha stands beside the river in her rose-pink sari.",
        "action": "She looks across the water.",
    }, scene, seed=23, w=640, h=360)
    with Image.open(close) as a, Image.open(medium) as b:
        assert ImageChops.difference(a, b).getbbox() is not None

