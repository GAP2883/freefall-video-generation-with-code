from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import load_json, render_markdown, validate_storyboard, write_project

def main() -> int:
    parser = argparse.ArgumentParser(prog="fce-storyboard", description="Offline FCE script-to-storyboard tools.")
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="Create a conservative storyboard draft from a script.")
    build.add_argument("--script", required=True, help="Path to UTF-8 script text.")
    build.add_argument("--output", required=True, help="New project output directory; existing files are never overwritten.")
    build.add_argument("--title", default="Untitled FCE Project")

    validate = sub.add_parser("validate", help="Validate a director-authored storyboard JSON file.")
    validate.add_argument("storyboard")

    report = sub.add_parser("report", help="Regenerate a Markdown report from a valid storyboard JSON.")
    report.add_argument("storyboard")
    report.add_argument("--output", required=True)

    args = parser.parse_args()
    try:
        if args.command == "build":
            script = Path(args.script).expanduser().read_text(encoding="utf-8")
            paths = write_project(script, Path(args.output), args.title)
            print(json.dumps({"status": "DRAFT_CREATED", "files": paths}, ensure_ascii=False, indent=2))
            print("NOTE: This is a structural draft. Ask your director to complete the creative fields before production.")
            return 0
        if args.command == "validate":
            plan = load_json(Path(args.storyboard))
            errors = validate_storyboard(plan)
            if errors:
                print(json.dumps({"status": "INVALID", "errors": errors}, ensure_ascii=False, indent=2))
                return 2
            print(json.dumps({"status": "VALID", "scenes": len(plan["scenes"]), "shots": sum(len(s["shots"]) for s in plan["scenes"])}, indent=2))
            return 0
        if args.command == "report":
            plan = load_json(Path(args.storyboard))
            errors = validate_storyboard(plan)
            if errors:
                print(json.dumps({"status": "INVALID", "errors": errors}, ensure_ascii=False, indent=2))
                return 2
            output = Path(args.output).expanduser()
            if output.exists():
                raise FileExistsError(f"Refusing to overwrite existing file: {output}")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(render_markdown(plan), encoding="utf-8")
            print(json.dumps({"status": "REPORT_CREATED", "output": str(output)}, indent=2))
            return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 1
