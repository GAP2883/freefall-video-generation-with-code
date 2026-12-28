"""Bounded multi-shot still-image timeline renderer.

Each storyboard shot references one imported image asset through asset-manifest.json.
This stage assembles still-image shots; it does not synthesize new images, characters,
dialogue, or motion beyond a restrained Ken Burns camera move.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any

from fce.jobs import JobStore
from fce.motion import cinematic_motion_filter
from fce.image_studio.parallax import generate_parallax_layers, render_parallax_shot
from fce.character import render_character_clip
from fce.image_studio.environment import generate_environment
from fce.director import direct_storyboard
from PIL import Image
from fce.safety import enforce_render_safety
from fce_storyboard.core import validate_storyboard

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def validate_phone_limits(shots: list[tuple[dict[str, Any], Path]],
                          fmt: dict[str, Any]) -> tuple[int, int, int, float]:
    """Validate bounded phone render dimensions, frame rate, shot count and duration."""
    if not shots or len(shots) > 30:
        raise ValueError("Phone timeline limit is 1–30 shots per render.")
    total_seconds = sum(float(shot["duration_seconds"]) for shot, _ in shots)
    if total_seconds > 60:
        raise ValueError("Phone timeline limit is 60 seconds per render.")
    width, height, fps = int(fmt["width"]), int(fmt["height"]), int(fmt["fps"])
    if width > 1280 or height > 720 or fps > 30:
        raise ValueError("Phone render limit is 1280x720 at 30 fps.")
    return width, height, fps, total_seconds


def resolve_shot_assets(plan: dict[str, Any], manifest: dict[str, Any],
                        project_root: Path) -> list[tuple[dict[str, Any], Path]]:
    """Resolve the first declared asset for every shot without allowing path escape."""
    root = project_root.resolve()
    entries = manifest.get("assets")
    if not isinstance(entries, list):
        raise ValueError("Asset manifest 'assets' must be an array.")
    asset_map: dict[str, Path] = {}
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("Each asset manifest entry must be an object.")
        asset_id, rel = item.get("id"), item.get("path")
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValueError("Each asset needs a non-empty id.")
        if not isinstance(rel, str) or not rel.strip():
            raise ValueError(f"Asset {asset_id!r} needs a relative path.")
        candidate = (root / rel).resolve()
        if candidate == root or root not in candidate.parents:
            raise ValueError(f"Asset path escapes the project directory: {rel}")
        if candidate.suffix.lower() not in _IMAGE_SUFFIXES:
            raise ValueError(f"Unsupported image type for asset {asset_id!r}.")
        if asset_id in asset_map:
            raise ValueError(f"Duplicate asset id: {asset_id}")
        if not candidate.is_file():
            raise FileNotFoundError(f"Asset file is missing: {rel}")
        asset_map[asset_id] = candidate

    resolved: list[tuple[dict[str, Any], Path]] = []
    for scene in plan["scenes"]:
        for shot in scene["shots"]:
            declared = shot.get("assets", [])
            if not isinstance(declared, list) or not declared:
                raise ValueError(f"Shot {shot['shot_id']} has no declared asset.")
            selected = next((asset_map[x] for x in declared
                             if isinstance(x, str) and x in asset_map), None)
            if selected is None:
                raise ValueError(
                    f"Shot {shot['shot_id']} has no matching image in the asset manifest."
                )
            resolved.append((shot, selected))
    return resolved


def _probe_duration(ffprobe: str, output: Path) -> float:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(output)],
        capture_output=True, text=True, timeout=20
    )
    if result.returncode != 0:
        raise RuntimeError("ffprobe could not validate the assembled MP4.")
    try:
        return float(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError("ffprobe returned an invalid duration.") from exc


def render_storyboard(storyboard_path: Path, manifest_path: Path,
                      output: Path, crf: int = 25) -> dict[str, Any]:
    """Render a storyboard as a sequence of image-based H.264 shots."""
    storyboard_path = storyboard_path.expanduser().resolve()
    manifest_path = manifest_path.expanduser().resolve()
    output = output.expanduser().resolve()
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output}")
    if not 18 <= crf <= 30:
        raise ValueError("CRF must be between 18 and 30.")
    if not storyboard_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError("Storyboard JSON and asset manifest must both exist.")
    if storyboard_path.parent != manifest_path.parent:
        raise ValueError("Storyboard and asset manifest must be in the same project directory.")

    plan = json.loads(storyboard_path.read_text(encoding="utf-8"))
    errors = validate_storyboard(plan)
    if errors:
        raise ValueError("Invalid storyboard: " + "; ".join(errors[:8]))
    if bool(plan.get("creative_direction", {}).get("auto_director", False)):
        plan = direct_storyboard(plan)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    shots = resolve_shot_assets(plan, manifest, storyboard_path.parent)
    scene_by_shot = {
        shot["shot_id"]: scene
        for scene in plan["scenes"]
        for shot in scene["shots"]
    }

    # Hard limits keep a director-authored plan bounded on phone hardware.
    width, height, fps, _total_seconds = validate_phone_limits(shots, plan["format"])
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("Both FFmpeg and ffprobe must be installed.")

    output.parent.mkdir(parents=True, exist_ok=True)
    resources = enforce_render_safety(output.parent)
    job_id = "fce-" + uuid.uuid4().hex[:12]
    store = JobStore(output.parent / (output.stem + "_fce_project") / "database" / "jobs.sqlite3")
    store.create(job_id, "storyboard_timeline", str(output))
    store.update(job_id, "RUNNING", f"Rendering {len(shots)} storyboard shots.")
    temp_path: Path | None = None
    owns_temp_path = False
    try:
        with store.render_lease(job_id):
            with tempfile.TemporaryDirectory(prefix=".fce-timeline-", dir=output.parent) as work:
                workdir = Path(work)
                segments: list[Path] = []
                total_frames = 0
                for index, (shot, image) in enumerate(shots, start=1):
                    enforce_render_safety(output.parent)
                    duration = float(shot["duration_seconds"])
                    frames = max(1, round(duration * fps))
                    total_frames += frames
                    segment = workdir / f"shot-{index:04d}.mp4"
                    scene = scene_by_shot.get(shot["shot_id"], {})
                    render_mode = str(shot.get("render_mode", "")).upper()
                    if render_mode in {"PARALLAX", "PARALLAX_CHARACTER"}:
                        layer_dir = workdir / f"layers-{index:04d}"
                        layers = generate_parallax_layers(
                            layer_dir, width, height,
                            seed=int(shot.get("seed", index * 29))
                        )
                        biome = shot.get("biome")
                        if biome:
                            dressing = generate_environment(
                                layer_dir / f"environment-{biome}.png",
                                width, height, str(biome),
                                seed=int(shot.get("seed", index * 29))
                            )
                            with Image.open(layers["foreground"]).convert("RGBA") as base_layer:
                                with Image.open(dressing).convert("RGBA") as dressing_layer:
                                    Image.alpha_composite(base_layer, dressing_layer).save(
                                        layers["foreground"], optimize=True
                                    )
                        effects = shot.get("effects", [])
                        if not isinstance(effects, list):
                            raise ValueError("shot.effects must be an array of allowlisted effects.")
                        if render_mode == "PARALLAX_CHARACTER":
                            base_video = workdir / f"base-{index:04d}.mp4"
                            character_video = workdir / f"character-{index:04d}.mov"
                            render_parallax_shot(layers, base_video, width, height, fps, frames, crf, effects)
                            character = shot.get("character", {})
                            if not isinstance(character, dict):
                                raise ValueError("shot.character must be an object.")
                            render_character_clip(
                                character_video, width, height, fps, frames,
                                action=str(character.get("action", "walk")),
                                x_position=float(character.get("x_position", .52)),
                                scale=float(character.get("scale", 1.0))
                            )
                            result = subprocess.run(
                                [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                                 "-i", str(base_video), "-i", str(character_video),
                                 "-filter_complex", "[0:v][1:v]overlay=shortest=1:format=auto,format=yuv420p[v]",
                                 "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "ultrafast",
                                 "-crf", str(crf), "-pix_fmt", "yuv420p", "-r", str(fps), str(segment)],
                                capture_output=True, text=True, timeout=300
                            )
                            if result.returncode != 0 or not segment.is_file():
                                raise RuntimeError(f"Character composite failed: {(result.stderr or result.stdout)[-1200:]}")
                        else:
                            render_parallax_shot(layers, segment, width, height, fps, frames, crf, effects)
                    else:
                        vf = cinematic_motion_filter(width, height, fps, frames, scene, shot)
                        cmd = [
                            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                            "-loop", "1", "-framerate", str(fps), "-i", str(image),
                            "-vf", vf, "-frames:v", str(frames), "-an",
                            "-c:v", "libx264", "-preset", "ultrafast", "-crf", str(crf),
                            "-pix_fmt", "yuv420p", "-r", str(fps), str(segment)
                        ]
                        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                        if result.returncode != 0 or not segment.is_file():
                            raise RuntimeError(
                                f"Shot {shot['shot_id']} failed: {(result.stderr or result.stdout)[-1200:]}"
                            )
                    segments.append(segment)

                concat_file = workdir / "concat.txt"
                lines = []
                for segment in segments:
                    safe_path = str(segment).replace("'", "'\\''")
                    lines.append(f"file '{safe_path}'")
                concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
                temp_path = output.parent / (output.name + ".partial.mp4")
                # Reserve exclusively so a pre-existing partial file is never deleted
                # or overwritten by this job.
                try:
                    with temp_path.open("xb"):
                        pass
                except FileExistsError:
                    raise FileExistsError(
                        f"Temporary output already exists; refusing to touch it: {temp_path}"
                    )
                owns_temp_path = True
                transition = float(plan["format"].get("transition_seconds", 0))
                if not 0 <= transition <= 1:
                    raise ValueError("transition_seconds must be between 0 and 1.")
                if transition and len(segments) > 1:
                    durations = [round(float(shot["duration_seconds"]), 6)
                                 for shot, _ in shots]
                    if any(transition >= duration for duration in durations):
                        raise ValueError("Each shot must be longer than its cross-fade.")
                    inputs = []
                    graph = []
                    for segment in segments:
                        inputs += ["-i", str(segment)]
                    current = "[0:v]"
                    elapsed = durations[0]
                    for idx in range(1, len(segments)):
                        out_label = f"[xf{idx}]"
                        offset = elapsed - transition * idx
                        graph.append(
                            f"{current}[{idx}:v]xfade=transition=fade:"
                            f"duration={transition:.6f}:offset={offset:.6f}{out_label}"
                        )
                        current = out_label
                        elapsed += durations[idx]
                    graph.append(f"{current}format=yuv420p[vout]")
                    result = subprocess.run(
                        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                         *inputs, "-filter_complex", ";".join(graph),
                         "-map", "[vout]", "-an", "-r", str(fps),
                         "-c:v", "libx264", "-preset", "ultrafast", "-crf", str(crf),
                         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temp_path)],
                        capture_output=True, text=True, timeout=600
                    )
                    expected = sum(durations) - transition * (len(segments) - 1)
                else:
                    result = subprocess.run(
                        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                         "-f", "concat", "-safe", "0", "-i", str(concat_file),
                         "-c", "copy", "-movflags", "+faststart", str(temp_path)],
                        capture_output=True, text=True, timeout=600
                    )
                    expected = total_frames / fps
                if result.returncode != 0 or not temp_path.is_file():
                    raise RuntimeError(f"Timeline assembly failed: {(result.stderr or result.stdout)[-1600:]}")
                actual = _probe_duration(ffprobe, temp_path)
                if temp_path.stat().st_size < 10_000 or abs(actual - expected) > max(0.25, 1 / fps):
                    raise RuntimeError(
                        f"Output verification failed: expected {expected:.2f}s, got {actual:.2f}s."
                    )
                temp_path.replace(output)
        store.update(job_id, "COMPLETED", "Storyboard MP4 assembled and verified.")
        return {
            "job_id": job_id, "status": "COMPLETED", "video": str(output),
            "video_bytes": output.stat().st_size, "shots": len(shots),
            "duration_seconds": round(actual, 3), "width": width,
            "height": height, "fps": fps, "resources_before_render": resources
        }
    except Exception as exc:
        if temp_path is not None and owns_temp_path:
            temp_path.unlink(missing_ok=True)
        store.update(job_id, "FAILED", str(exc))
        raise
