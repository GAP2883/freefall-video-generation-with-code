from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class SafetyConfig:
    min_free_bytes: int = 5 * 1024**3
    min_available_ram_bytes: int = 700 * 1024**2
    # Different sensor classes need different limits. These are conservative
    # stop thresholds, not target operating temperatures.
    max_cpu_c: float = 70.0
    max_gpu_c: float = 65.0
    max_battery_c: float = 45.0
    max_skin_c: float = 42.0
    max_other_c: float = 60.0

@dataclass(frozen=True)
class RenderConfig:
    width: int = 1280
    height: int = 720
    fps: int = 24
    seconds: int = 10
    crf: int = 25
    preset: str = "ultrafast"

DEFAULT_SAFETY = SafetyConfig()
DEFAULT_RENDER = RenderConfig()
PROJECT_ROOT = Path("projects")
EXPORT_ROOT = Path("exports")
