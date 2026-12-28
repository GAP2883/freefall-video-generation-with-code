from __future__ import annotations
import argparse
import json
import shutil
import uuid
from pathlib import Path
from . import __version__
from .config import DEFAULT_SAFETY
from .safety import inspect_resources, enforce_render_safety, SafetyError
from .image_studio.landscape import generate_landscape
from .renderer.ffmpeg import ffmpeg_version, render_still_to_video
from .jobs import JobStore
from .renderer.timeline import render_storyboard
from .thermal_diagnostics import thermal_diagnostics
from .production import render_production

def doctor(args) -> int:
    target = Path(args.path)
    report = inspect_resources(target)
    report["python"] = __import__("sys").version.split()[0]
    report["fce_version"] = __version__
    report["ffmpeg"] = ffmpeg_version()
    try:
        safety = enforce_render_safety(target)
        report["render_safety"] = {"status": "READY", "reason": None}
    except SafetyError as exc:
        report["render_safety"] = {"status": "BLOCKED", "reason": str(exc)}
    print(json.dumps(report, indent=2))
    if report["ffmpeg"] == "not found":
        print("ACTION: Install FFmpeg before attempting a video render.")
        return 2
    if report["render_safety"]["status"] == "BLOCKED":
        print("ACTION: Do not render until the reported resource limit is resolved.")
        return 2
    return 0

def demo(args) -> int:
    output = Path(args.output).expanduser().resolve()
    work = output.parent / (output.stem + "_fce_project")
    assets = work / "assets"
    job_id = "fce-" + uuid.uuid4().hex[:12]
    db = None
    try:
        if output.exists():
            raise FileExistsError(f"Refusing to overwrite existing output: {output}")
        if not (1 <= args.fps <= 60):
            raise ValueError("FPS must be between 1 and 60.")
        if not (2 <= args.seconds <= 30):
            raise ValueError("Demo duration must be between 2 and 30 seconds.")
        if not (320 <= args.width <= 1920 and 320 <= args.height <= 1920):
            raise ValueError("Image dimensions must be between 320 and 1920 pixels.")
        if not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg is not installed. Install it before rendering.")
        output.parent.mkdir(parents=True, exist_ok=True)
        db = JobStore(work / "database" / "jobs.sqlite3")
        db.create(job_id, "procedural_image_to_video", str(output))
        db.update(job_id, "RUNNING", "Preparing local procedural landscape and rendering MP4.")
        with db.render_lease(job_id):
            resources = enforce_render_safety(output.parent)
            source = assets / "procedural-landscape.png"
            generate_landscape(source, args.width, args.height)
            # Recheck immediately before the CPU-intensive FFmpeg step.
            resources = enforce_render_safety(output.parent)
            render_still_to_video(source, output, args.width, args.height, args.fps, args.seconds)
        db.update(job_id, "COMPLETED", "MP4 verified.")
        print(json.dumps({
            "job_id": job_id, "status": "COMPLETED",
            "image": str(source), "video": str(output),
            "video_bytes": output.stat().st_size, "resources_before_render": resources
        }, indent=2))
        return 0
    except Exception as exc:
        if db is not None:
            try:
                db.update(job_id, "FAILED", str(exc))
            except Exception:
                pass
        print(f"FCE stopped safely: {exc}")
        return 1

def render_storyboard_command(args) -> int:
    try:
        result = render_storyboard(
            Path(args.storyboard), Path(args.assets), Path(args.output), args.crf
        )
        print(json.dumps(result, indent=2))
        return 0
    except Exception as exc:
        print(f"FCE stopped safely: {exc}")
        return 1


def thermal_diagnose(args) -> int:
    print(json.dumps(thermal_diagnostics(zone_filter=args.zone), indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="fce", description="Freefall Cinematic Engine")
    parser.add_argument("--version", action="version", version=f"FCE {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    p_thermal = sub.add_parser(
        "thermal-diagnose",
        help="Read-only raw thermal-zone metadata diagnostic"
    )
    p_thermal.add_argument("--zone", help="Optional exact thermal zone name or sensor type")
    p_thermal.set_defaults(func=thermal_diagnose)
    p_doctor = sub.add_parser("doctor", help="Read-only device and dependency check")
    p_doctor.add_argument("--path", default=".")
    p_doctor.set_defaults(func=doctor)
    p_demo = sub.add_parser("demo", help="Generate a local landscape and animate it into MP4")
    p_demo.add_argument("--output", default="exports/fce-demo.mp4")
    p_demo.add_argument("--width", type=int, default=1280)
    p_demo.add_argument("--height", type=int, default=720)
    p_demo.add_argument("--fps", type=int, default=24)
    p_demo.add_argument("--seconds", type=int, default=10)
    p_demo.set_defaults(func=demo)
    p_production = sub.add_parser(
        "render-production",
        help="Render a bounded, locally generated voiced production preview"
    )
    p_production.add_argument("--storyboard", required=True, help="Director storyboard JSON path")
    p_production.add_argument("--output", required=True, help="New MP4 output path")
    p_production.add_argument("--crf", type=int, default=21)
    def production_command(args) -> int:
        try:
            result = render_production(Path(args.storyboard), Path(args.output), args.crf)
            print(json.dumps(result, indent=2))
            return 0
        except Exception as exc:
            print(f"FCE stopped safely: {exc}")
            return 1
    p_production.set_defaults(func=production_command)
    p_timeline = sub.add_parser(
        "render-storyboard",
        help="Render validated still-image shots from a storyboard and asset manifest"
    )
    p_timeline.add_argument("--storyboard", required=True, help="Storyboard JSON path")
    p_timeline.add_argument("--assets", required=True, help="Asset manifest JSON path")
    p_timeline.add_argument("--output", required=True, help="New MP4 output path")
    p_timeline.add_argument("--crf", type=int, default=25)
    p_timeline.set_defaults(func=render_storyboard_command)
    args = parser.parse_args()
    return args.func(args)
