from __future__ import annotations

import shutil
from pathlib import Path

from .config import DEFAULT_SAFETY, SafetyConfig


class SafetyError(RuntimeError):
    pass


def available_ram_bytes() -> int | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


def _read_raw_temperature(path: Path) -> tuple[int, float] | None:
    """Read a Linux thermal-zone value; sysfs temperatures are millidegrees."""
    try:
        raw = int(path.read_text().strip())
    except (OSError, ValueError):
        return None
    value = raw / 1000.0
    if not -20 <= value <= 125:
        return None
    return raw, round(value, 2)


def _temperature_value(path: Path) -> float | None:
    reading = _read_raw_temperature(path)
    return reading[1] if reading else None


def _is_soc_limit_zone(zone: Path, name: str) -> bool:
    """Recognize Qualcomm BCL state-of-charge limit zones, not heat sensors.

    The sysfs zone named 'soc' is not sufficient by itself. Require the
    low_limits_cap governor and at least one low-percentage passive trip.
    This prevents accidentally suppressing a genuine temperature zone that
    happens to have a generic name.
    """
    if name != "soc":
        return False
    try:
        policy = (zone / "policy").read_text().strip()
        if policy != "low_limits_cap":
            return False
        trips = []
        for path in zone.glob("trip_point_*_temp"):
            try:
                value = int(path.read_text().strip())
            except (OSError, ValueError):
                continue
            trips.append(value)
        types = []
        for path in zone.glob("trip_point_*_type"):
            try:
                types.append(path.read_text().strip().lower())
            except OSError:
                continue
    except OSError:
        return False
    # Qualcomm BCL SOC trips are expressed as small percentage thresholds
    # (for example 5 and 15), unlike thermal trip temperatures (millidegrees).
    return bool(trips) and max(trips) <= 100 and "passive" in types


def thermal_readings(base: Path = Path("/sys/class/thermal")) -> list[dict]:
    """Return plausible physical temperature sensors; omit proven BCL SOC zones."""
    readings: list[dict] = []
    try:
        zones = sorted(base.glob("thermal_zone*"), key=lambda p: p.name)
    except OSError:
        return readings
    for zone in zones:
        try:
            name = (zone / "type").read_text().strip().lower()
        except OSError:
            continue
        if not name:
            continue
        if ("lmh-dcvs" in name or name.endswith(("-step", "-lowf"))
                or "-lvl" in name or name == "pa-therm2"):
            continue
        if _is_soc_limit_zone(zone, name):
            continue
        reading = _read_raw_temperature(zone / "temp")
        if reading is None:
            continue
        raw, value = reading
        if "cpu" in name or "cpuss" in name or name.startswith("apc-"):
            kind = "cpu"
        elif "gpu" in name:
            kind = "gpu"
        elif "battery" in name or name == "bms" or name.startswith(("pm8150", "pm8150b", "pm8150l")):
            kind = "battery"
        elif "skin" in name:
            kind = "skin"
        else:
            kind = "other"
        readings.append({
            "name": name, "kind": kind, "raw_value": raw,
            "unit": "millidegrees_celsius", "celsius": value,
        })
    return readings


def temperatures_c() -> list[float]:
    return [item["celsius"] for item in thermal_readings()]


def inspect_resources(path: Path) -> dict:
    path.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(path)
    ram = available_ram_bytes()
    sensors = thermal_readings()
    temps = [item["celsius"] for item in sensors]
    return {
        "path": str(path.resolve()),
        "disk_free_bytes": usage.free,
        "disk_free_gib": round(usage.free / 1024**3, 2),
        "ram_available_bytes": ram,
        "ram_available_mib": round(ram / 1024**2, 1) if ram is not None else None,
        "thermal_sensors": sensors,
        "temperatures_c": temps,
        "max_temperature_c": max(temps) if temps else None,
    }


def enforce_render_safety(path: Path, config: SafetyConfig = DEFAULT_SAFETY) -> dict:
    report = inspect_resources(path)
    if report["disk_free_bytes"] < config.min_free_bytes:
        raise SafetyError(
            f"Only {report['disk_free_gib']} GiB free. "
            f"FCE requires at least {config.min_free_bytes / 1024**3:.1f} GiB free."
        )
    ram = report["ram_available_bytes"]
    if ram is not None and ram < config.min_available_ram_bytes:
        raise SafetyError(
            f"Only {report['ram_available_mib']} MiB RAM available; "
            f"need at least {config.min_available_ram_bytes / 1024**2:.0f} MiB."
        )
    limits = {
        "cpu": config.max_cpu_c, "gpu": config.max_gpu_c,
        "battery": config.max_battery_c, "skin": config.max_skin_c,
        "other": config.max_other_c,
    }
    for sensor in report["thermal_sensors"]:
        limit = limits[sensor["kind"]]
        if sensor["celsius"] >= limit:
            raise SafetyError(
                f"Thermal guard: {sensor['name']} reports {sensor['celsius']:.1f}°C "
                f"(limit {limit:.0f}°C for {sensor['kind']})."
            )
    return report
