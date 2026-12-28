from fce.motion import cinematic_motion_filter


def test_motion_filter_has_visible_push_and_drift():
    vf = cinematic_motion_filter(
        640, 360, 24, 120,
        {"location": "Village riverbank", "heading": "Dawn"},
        {"visual_description": "Wide river view"},
    )
    assert "zoompan=" in vf
    assert "min(1+" in vf
    assert "sin(on/" in vf
    assert "drawbox=" in vf
    assert "format=yuv420p" in vf


def test_courtyard_gets_atmospheric_motes_not_water_streaks():
    vf = cinematic_motion_filter(
        640, 360, 24, 120,
        {"location": "Temple courtyard", "heading": "Evening"},
        {"visual_description": "Two characters speaking"},
    )
    assert "drawbox=" in vf
    assert "h*0.36" in vf
    assert "h*0.805" not in vf


def test_invalid_motion_dimensions_are_rejected():
    try:
        cinematic_motion_filter(0, 360, 24, 120, {}, {})
    except ValueError:
        pass
    else:
        raise AssertionError("Expected invalid dimensions to be rejected")
