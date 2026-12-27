from pathlib import Path
import pytest
from fce.safety import thermal_readings, enforce_render_safety, SafetyError


def _zone(root: Path, index: int, name: str, raw: str) -> None:
    zone = root / f"thermal_zone{index}"
    zone.mkdir(parents=True)
    (zone / "type").write_text(name)
    (zone / "temp").write_text(raw)


def test_qualcomm_policy_zones_are_ignored(tmp_path: Path):
    _zone(tmp_path, 0, "cpu-0-0-usr", "49600")
    _zone(tmp_path, 1, "lmh-dcvs-01", "75000")
    _zone(tmp_path, 2, "cpu-0-0-step", "49600")
    _zone(tmp_path, 3, "pa-therm2", "715614")
    readings = thermal_readings(tmp_path)
    assert readings == [{"name": "cpu-0-0-usr", "kind": "cpu", "celsius": 49.6}]


def test_skin_over_limit_blocks_render(tmp_path: Path, monkeypatch):
    _zone(tmp_path / "thermal", 0, "skin-therm", "43000")
    monkeypatch.setattr("fce.safety.thermal_readings", lambda: thermal_readings(tmp_path / "thermal"))
    monkeypatch.setattr("fce.safety.available_ram_bytes", lambda: 2 * 1024**3)
    with pytest.raises(SafetyError, match="skin-therm"):
        enforce_render_safety(tmp_path / "out")


def test_soc_sensor_over_limit_blocks_render(tmp_path: Path, monkeypatch):
    _zone(tmp_path / "thermal", 0, "soc", "75000")
    monkeypatch.setattr("fce.safety.thermal_readings", lambda: thermal_readings(tmp_path / "thermal"))
    monkeypatch.setattr("fce.safety.available_ram_bytes", lambda: 2 * 1024**3)
    with pytest.raises(SafetyError, match="soc reports 75.0°C"):
        enforce_render_safety(tmp_path / "out")
