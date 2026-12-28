from fce.motion import cinematic_motion_filter


def test_motion_filter_has_stronger_push_and_directional_drift():
    vf = cinematic_motion_filter(
        640, 360, 24, 120,
        {"location": "Village riverbank", "heading": "Dawn"},
        {"shot_type": "ESTABLISHING", "visual_description": "Wide river view"},
    )
    assert "zoompan=" in vf
    assert "min(1+" in vf
    assert "sin(on/" in vf
    assert "on/119*iw*0.0140" in vf
    assert "drawbox=" in vf
    assert "mod(t*72,w+64)" in vf
    assert "h*0.805" in vf
    assert "1.075" in vf
    assert "format=yuv420p" in vf


def test_courtyard_gets_multiple_atmospheric_motes_not_water_streaks():
    vf = cinematic_motion_filter(
        640, 360, 24, 120,
        {"location": "Temple courtyard", "heading": "Evening"},
        {"visual_description": "Two characters speaking"},
    )
    assert vf.count("drawbox=") >= 5
    assert "h*0.3+" in vf
    assert "h*0.805" not in vf


def test_invalid_motion_dimensions_are_rejected():
    try:
        cinematic_motion_filter(0, 360, 24, 120, {}, {})
    except ValueError:
        pass
    else:
        raise AssertionError("Expected invalid dimensions to be rejected")


def test_closeup_gets_stronger_but_bounded_camera_push():
    vf = cinematic_motion_filter(
        640, 360, 24, 120,
        {"location": "Temple courtyard"},
        {"shot_type": "CLOSE_UP", "visual_description": "A devotional close-up"},
    )
    assert "1.115" in vf
    assert "on/119*iw*-0.0180" in vf
    assert "zoompan=" in vf


def test_cinematic_finish_adds_grade_vignette_sharpening_and_grain():
    vf = cinematic_motion_filter(
        640, 360, 24, 120, {"location": "Temple"}, {"shot_type": "MEDIUM"}
    )
    assert "eq=contrast=1.10:saturation=1.14" in vf
    assert "colorbalance=" in vf
    assert "vignette=PI/5" in vf
    assert "unsharp=" in vf
    assert "noise=alls=2:allf=t+u" in vf


def test_shot_types_use_distinct_camera_moves():
    wide = cinematic_motion_filter(640, 360, 24, 120, {}, {"shot_type": "WIDE"})
    detail = cinematic_motion_filter(640, 360, 24, 120, {}, {"shot_type": "DETAIL"})
    assert "1.080" in wide
    assert "1.125" in detail
    assert wide != detail
