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
