from fce.motion import cinematic_motion_filter


def test_motion_filter_has_visible_push_and_drift():
    vf = cinematic_motion_filter(
        640, 360, 24, 120,
        {"location": "Village riverbank", "heading": "Dawn"},
        {"shot_type": "ESTABLISHING", "visual_description": "Wide river view"},
    )
    assert "zoompan=" in vf
    assert "min(1+" in vf
    assert "sin(on/" in vf
    assert "drawbox=" in vf
    # Riverbank scenes use moving water highlights, not courtyard motes.
    assert "mod(t*72,w+64)" in vf
    assert "h*0.805" in vf
    assert "1.035" in vf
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



def test_closeup_gets_a_stronger_but_bounded_camera_push():
    vf = cinematic_motion_filter(
        640, 360, 24, 120,
        {"location": "Temple courtyard"},
        {"shot_type": "CLOSE_UP", "visual_description": "A devotional close-up"},
    )
    assert "1.065" in vf
    assert "zoompan=" in vf
