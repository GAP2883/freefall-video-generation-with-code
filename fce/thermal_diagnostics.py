from __future__ import annotations

import json
from pathlib import Path

THERMAL_ROOT = Path("/sys/class/thermal")
MAX_ZONES = 160
MAX_TRIP_POINTS = 32


def _read(path: Path) -> str | None:
    try:
        value = path.read_text(errors="replace").strip()
    except (OSError, PermissionError):
        return None
    return value[:512]


def thermal_diagnostics(base: Path = THERMAL_ROOT, zone_filter: str | None = None) -> dict:
    """Read thermal sysfs metadata without changing device state."""
    zones: list[dict] = []
    try:
        candidates = sorted(base.glob("thermal_zone*"), key=lambda p: p.name)
    except OSError:
        candidates = []

    if zone_filter:
        candidates = [p for p in candidates if p.name == zone_filter or _read(p / "type") == zone_filter.lower()]
    for zone in candidates[:MAX_ZONES]:
        name = _read(zone / "type")
        raw = _read(zone / "temp")
        if name is None and raw is None:
            continue

        trip_points = []
        try:
            trip_files = sorted(zone.glob("trip_point_*_temp"))[:MAX_TRIP_POINTS]
        except OSError:
            trip_files = []
        for temp_file in trip_files:
            suffix = temp_file.name.removeprefix("trip_point_").removesuffix("_temp")
            trip_points.append({
                "index": suffix,
                "temp_raw": _read(temp_file),
                "type": _read(zone / f"trip_point_{suffix}_type"),
            })

        device_path = None
        try:
            device_path = str((zone / "device").resolve(strict=True))
        except (OSError, RuntimeError):
            pass

        zones.append({
            "zone": zone.name,
            "type": name,
            "temp_raw": raw,
            "mode": _read(zone / "mode"),
            "policy": _read(zone / "policy"),
            "uevent": _read(zone / "uevent"),
            "device_realpath": device_path,
            "trip_points": trip_points,
        })

    return {
        "source": str(base),
        "read_only": True,
        "zone_count": len(zones),
        "zones": zones,
        "notes": [
            "temp_raw is preserved exactly as exposed by sysfs.",
            "No unit conversion or sensor classification is performed.",
            "No sysfs files are written; this command does not alter thermal policy.",
        ],
    }


def main() -> int:
    print(json.dumps(thermal_diagnostics(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
