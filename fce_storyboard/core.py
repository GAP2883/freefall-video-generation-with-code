"""Lightweight, offline script-to-storyboard drafting and validation.

This module deliberately creates a conservative *draft*. Creative interpretation,
visual continuity, and final shot choices should be supplied by the director (ChatGPT)
through the documented JSON plan format.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

MAX_SCRIPT_CHARS = 200_000
MAX_SCENES = 100
MAX_SHOTS = 500
MIN_SHOT_SECONDS = 2
MAX_SHOT_SECONDS = 12

SCENE_MARKERS = re.compile(
    r"^\s*(?:scene\s*\d+\b|दृश्य\s*\d+\b|સીન\s*\d+\b|"
    r"अध्याय\s*\d+\b|chapter\s*\d+\b|INT\.|EXT\.)",
    re.IGNORECASE,
)
SPEAKER_LINE = re.compile(r"^\s*([A-Z][A-Z0-9 _'-]{1,35}|[\u0900-\u097F][\u0900-\u097F ]{1,24}|[\u0A80-\u0AFF][\u0A80-\u0AFF ]{1,24})\s*:\s*(.+)$")

def _clean(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()

def _split_script(script: str) -> list[str]:
    if not isinstance(script, str):
        raise ValueError("Script must be text.")
    if not script.strip():
        raise ValueError("Script is empty.")
    if len(script) > MAX_SCRIPT_CHARS:
        raise ValueError(f"Script is too long (maximum {MAX_SCRIPT_CHARS:,} characters).")

    lines = script.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    groups: list[list[str]] = []
    current: list[str] = []

    for line in lines:
        stripped = line.strip()
        if SCENE_MARKERS.match(stripped):
            if current:
                groups.append(current)
                current = []
            current.append(stripped)
        elif not stripped:
            if current:
                groups.append(current)
                current = []
        else:
            current.append(stripped)
    if current:
        groups.append(current)

    paragraphs = ["\n".join(g).strip() for g in groups if "\n".join(g).strip()]
    if not paragraphs:
        raise ValueError("No usable script text was found.")
    return paragraphs

def _extract_speakers(text: str) -> list[str]:
    found: list[str] = []
    for line in text.splitlines():
        match = SPEAKER_LINE.match(line)
        if match:
            name = _clean(match.group(1)).strip(" :-")
            if name and name not in found:
                found.append(name)
    return found[:30]

def _duration_for(text: str) -> int:
    # Conservative narration/dialogue estimate, clamped for phone-friendly planning.
    words = len(re.findall(r"\S+", text))
    return max(6, min(30, round(words / 2.2)))

def draft_storyboard(script: str, title: str = "Untitled FCE Project") -> dict[str, Any]:
    blocks = _split_script(script)
    if len(blocks) > MAX_SCENES:
        raise ValueError(f"Draft would contain more than {MAX_SCENES} scenes. Split the script first.")

    scenes = []
    total_shots = 0
    for index, block in enumerate(blocks, start=1):
        lines = [x.strip() for x in block.splitlines() if x.strip()]
        marker = lines[0] if lines and SCENE_MARKERS.match(lines[0]) else ""
        body = "\n".join(lines[1:] if marker else lines).strip() or block
        seconds = _duration_for(body)
        # Split each draft scene into 2-3 bounded shots. These are placeholders,
        # not semantic scene understanding.
        shot_count = 2 if seconds <= 18 else 3
        per_shot = max(MIN_SHOT_SECONDS, min(MAX_SHOT_SECONDS, round(seconds / shot_count)))
        shots = []
        for shot_index in range(1, shot_count + 1):
            shots.append({
                "shot_id": f"S{index:02d}-SH{shot_index:02d}",
                "duration_seconds": per_shot,
                "shot_type": "ESTABLISHING" if shot_index == 1 else "MEDIUM",
                "visual_description": "DIRECTOR INPUT REQUIRED: describe the visible action and composition.",
                "camera": "DIRECTOR INPUT REQUIRED: choose framing and camera movement.",
                "action": "DIRECTOR INPUT REQUIRED: specify what changes during this shot.",
                "dialogue": [],
                "audio": {"ambience": "", "music": "", "effects": []},
                "assets": []
            })
        total_shots += len(shots)
        scenes.append({
            "scene_id": f"SC{index:02d}",
            "heading": marker or f"Draft scene {index}",
            "summary": "DIRECTOR INPUT REQUIRED: summarize the dramatic purpose of this scene.",
            "location": "",
            "time_of_day": "",
            "characters": _extract_speakers(body),
            "estimated_duration_seconds": sum(s["duration_seconds"] for s in shots),
            "script_excerpt": body,
            "shots": shots
        })

    if total_shots > MAX_SHOTS:
        raise ValueError(f"Draft would contain more than {MAX_SHOTS} shots.")

    return {
        "schema_version": "fce.storyboard.v1",
        "engine_version": "0.2.0",
        "title": _clean(title) or "Untitled FCE Project",
        "language": "und",
        "format": {"width": 1280, "height": 720, "fps": 24, "aspect_ratio": "16:9"},
        "creative_direction": {
            "visual_style": "DIRECTOR INPUT REQUIRED",
            "color_palette": [],
            "tone": "",
            "continuity_notes": []
        },
        "characters": [],
        "scenes": scenes,
        "production_notes": [
            "This is an offline structural draft, not a completed creative storyboard.",
            "Replace every DIRECTOR INPUT REQUIRED placeholder before production."
        ],
        "limits": {"max_scenes": MAX_SCENES, "max_shots": MAX_SHOTS}
    }

def validate_storyboard(plan: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["Top-level storyboard must be a JSON object."]
    if plan.get("schema_version") != "fce.storyboard.v1":
        errors.append("schema_version must be 'fce.storyboard.v1'.")
    if not isinstance(plan.get("title"), str) or not plan["title"].strip():
        errors.append("title must be a non-empty string.")

    fmt = plan.get("format")
    if not isinstance(fmt, dict):
        errors.append("format must be an object.")
    else:
        for key, allowed in (("width", {640, 854, 1280, 1920}), ("height", {360, 480, 720, 1080}), ("fps", {24, 25, 30})):
            if fmt.get(key) not in allowed:
                errors.append(f"format.{key} must be one of {sorted(allowed)}.")

    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("scenes must be a non-empty array.")
        return errors
    if len(scenes) > MAX_SCENES:
        errors.append(f"scene count exceeds {MAX_SCENES}.")
    shot_total = 0
    scene_ids = set()
    shot_ids = set()
    for si, scene in enumerate(scenes):
        label = f"scenes[{si}]"
        if not isinstance(scene, dict):
            errors.append(f"{label} must be an object.")
            continue
        sid = scene.get("scene_id")
        if not isinstance(sid, str) or not sid.strip():
            errors.append(f"{label}.scene_id is required.")
        elif sid in scene_ids:
            errors.append(f"duplicate scene_id: {sid}")
        else:
            scene_ids.add(sid)
        for field in ("summary", "location"):
            if not isinstance(scene.get(field, ""), str):
                errors.append(f"{label}.{field} must be text.")
        shots = scene.get("shots")
        if not isinstance(shots, list) or not shots:
            errors.append(f"{label}.shots must be a non-empty array.")
            continue
        for ji, shot in enumerate(shots):
            shot_total += 1
            slabel = f"{label}.shots[{ji}]"
            if not isinstance(shot, dict):
                errors.append(f"{slabel} must be an object.")
                continue
            jid = shot.get("shot_id")
            if not isinstance(jid, str) or not jid.strip():
                errors.append(f"{slabel}.shot_id is required.")
            elif jid in shot_ids:
                errors.append(f"duplicate shot_id: {jid}")
            else:
                shot_ids.add(jid)
            duration = shot.get("duration_seconds")
            if not isinstance(duration, (int, float)) or isinstance(duration, bool) or not MIN_SHOT_SECONDS <= duration <= MAX_SHOT_SECONDS:
                errors.append(f"{slabel}.duration_seconds must be between {MIN_SHOT_SECONDS} and {MAX_SHOT_SECONDS}.")
            for field in ("visual_description", "camera", "action"):
                if not isinstance(shot.get(field), str) or not shot[field].strip():
                    errors.append(f"{slabel}.{field} must be non-empty text.")
    if shot_total > MAX_SHOTS:
        errors.append(f"shot count exceeds {MAX_SHOTS}.")
    return errors

def write_project(script: str, output_dir: Path, title: str = "Untitled FCE Project") -> dict[str, str]:
    output_dir = output_dir.expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    plan = draft_storyboard(script, title)
    plan_path = output_dir / "storyboard.json"
    script_path = output_dir / "source-script.txt"
    markdown_path = output_dir / "storyboard.md"
    manifest_path = output_dir / "asset-manifest.json"

    # Refuse to overwrite existing project files.
    for path in (plan_path, script_path, markdown_path, manifest_path):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite existing file: {path}")

    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    script_path.write_text(script.rstrip() + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(plan), encoding="utf-8")
    manifest = {
        "schema_version": "fce.assets.v1",
        "assets": [],
        "note": "Assets are declared by the director and generated by later FCE production stages."
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "storyboard": str(plan_path),
        "script": str(script_path),
        "report": str(markdown_path),
        "asset_manifest": str(manifest_path)
    }

def render_markdown(plan: dict[str, Any]) -> str:
    lines = [f"# {plan.get('title', 'FCE Storyboard')}", "", f"Schema: `{plan.get('schema_version')}`", ""]
    fmt = plan.get("format", {})
    lines += [f"**Canvas:** {fmt.get('width')}×{fmt.get('height')} at {fmt.get('fps')} fps", ""]
    for scene in plan.get("scenes", []):
        lines += [f"## {scene.get('scene_id')} — {scene.get('heading', '')}", "",
                  f"**Summary:** {scene.get('summary', '')}", "",
                  f"**Location:** {scene.get('location', 'Unspecified')}  ",
                  f"**Characters:** {', '.join(scene.get('characters', [])) or 'Unspecified'}", "",
                  "### Source script", "", scene.get("script_excerpt", ""), "", "### Shots", ""]
        for shot in scene.get("shots", []):
            lines += [f"#### {shot.get('shot_id')} ({shot.get('duration_seconds')}s)",
                      f"- **Type:** {shot.get('shot_type', '')}",
                      f"- **Visual:** {shot.get('visual_description', '')}",
                      f"- **Camera:** {shot.get('camera', '')}",
                      f"- **Action:** {shot.get('action', '')}", ""]
    lines += ["## Production notes", ""]
    lines.extend(f"- {note}" for note in plan.get("production_notes", []))
    return "\n".join(lines).rstrip() + "\n"

def load_json(path: Path) -> Any:
    with path.expanduser().open("r", encoding="utf-8") as handle:
        return json.load(handle)
