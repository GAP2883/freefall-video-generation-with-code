from __future__ import annotations
from pathlib import Path
import shutil
import subprocess


def ffmpeg_path() -> str | None:
    return shutil.which("ffmpeg")


def ffmpeg_version() -> str:
    exe = ffmpeg_path()
    if not exe:
        return "not found"
    p = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=10)
    return (p.stdout.splitlines() or ["unknown"])[0]


def render_still_to_video(image: Path, output: Path, width: int, height: int,
                          fps: int, seconds: int, crf: int = 25) -> None:
    exe = ffmpeg_path()
    if not exe:
        raise RuntimeError("FFmpeg is not installed or not on PATH.")
    if not image.is_file():
        raise FileNotFoundError(image)
    if seconds < 2 or seconds > 30:
        raise ValueError("FCE 0.1 demo duration must be between 2 and 30 seconds.")
    if width < 320 or height < 320 or width > 1920 or height > 1920:
        raise ValueError("Output dimensions must be between 320 and 1920.")
    output.parent.mkdir(parents=True, exist_ok=True)
    if not (1 <= fps <= 60):
        raise ValueError("FPS must be between 1 and 60.")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output}")
    frames = fps * seconds
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        f"zoompan=z='min(zoom+0.0005,1.06)':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={width}x{height}:fps={fps},format=yuv420p"
    )
    cmd = [
        exe, "-hide_banner", "-loglevel", "error", "-n",
        "-loop", "1", "-i", str(image),
        "-vf", vf, "-frames:v", str(frames),
        "-an", "-c:v", "libx264", "-preset", "ultrafast",
        "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if result.returncode != 0:
        output.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg failed: {(result.stderr or result.stdout)[-1800:]}")
    if not output.is_file() or output.stat().st_size < 10_000:
        output.unlink(missing_ok=True)
        raise RuntimeError("Render verification failed: output is missing or unexpectedly small.")
    probe = shutil.which("ffprobe")
    if probe:
        check = subprocess.run(
            [probe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(output)],
            capture_output=True, text=True, timeout=20
        )
        if check.returncode != 0 or not check.stdout.strip():
            output.unlink(missing_ok=True)
            raise RuntimeError("ffprobe could not validate the MP4.")
        try:
            actual_duration = float(check.stdout.strip())
        except ValueError:
            actual_duration = 0.0
        if abs(actual_duration - seconds) > 0.25:
            output.unlink(missing_ok=True)
            raise RuntimeError(
                f"MP4 duration check failed: expected {seconds}s, got {actual_duration:.2f}s."
            )
