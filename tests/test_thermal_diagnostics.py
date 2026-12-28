from pathlib import Path

from fce.thermal_diagnostics import thermal_diagnostics


def test_diagnostics_preserve_raw_values_and_trip_points(tmp_path: Path):
    zone = tmp_path / "thermal_zone64"
    zone.mkdir()
    (zone / "type").write_text("soc\n")
    (zone / "temp").write_text("70\n")
    (zone / "mode").write_text("enabled\n")
    (zone / "policy").write_text("step_wise\n")
    (zone / "trip_point_0_temp").write_text("85000\n")
    (zone / "trip_point_0_type").write_text("passive\n")

    report = thermal_diagnostics(tmp_path)

    assert report["read_only"] is True
    assert report["zone_count"] == 1
    item = report["zones"][0]
    assert item["type"] == "soc"
    assert item["temp_raw"] == "70"
    assert item["trip_points"] == [
        {"index": "0", "temp_raw": "85000", "type": "passive"}
    ]
    focused = thermal_diagnostics(tmp_path, zone_filter="soc")
    assert focused["zone_count"] == 1
    assert focused["zones"][0]["zone"] == "thermal_zone64"


def test_diagnostics_skip_unreadable_empty_zones(tmp_path: Path):
    (tmp_path / "thermal_zone0").mkdir()
    report = thermal_diagnostics(tmp_path)
    assert report["zones"] == []
