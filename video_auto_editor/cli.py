from __future__ import annotations

import argparse
import json
from pathlib import Path

from video_auto_editor.config import WorkflowConfig, load_config
from video_auto_editor.media import analyze_directory, discover_media
from video_auto_editor.planner import RoughCutPlan, build_rough_cut_plan
from video_auto_editor.renderer import render_plan


DEFAULT_CONFIG = Path("configs/workflow.json")


def main() -> int:
    parser = argparse.ArgumentParser(description="Automated rough-cut workflow for publishable videos.")
    parser.add_argument("command", choices=["init", "analyze", "plan", "render", "run"])
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Path to workflow JSON config.")
    args = parser.parse_args()

    if args.command == "init":
        create_project_skeleton()
        return 0

    config = load_config(Path(args.config))
    if args.command == "analyze":
        media = analyze_directory(config.raw_dir)
        print(json.dumps([item.__dict__ | {"path": str(item.path)} for item in media], indent=2))
        return 0

    if args.command == "plan":
        plan = _build_plan(config)
        _write_plan(plan, config.work_dir)
        print(f"Planned {len(plan.clips)} clips, {plan.duration:.1f}s total.")
        return 0

    if args.command == "render":
        plan = _build_plan(config)
        output_file = config.output_dir / config.final_filename
        render_plan(plan, config.work_dir, output_file, config.target)
        print(f"Rendered {output_file}")
        return 0

    if args.command == "run":
        media_paths = discover_media(config.raw_dir)
        print(f"Found {len(media_paths)} source files.")
        plan = _build_plan(config)
        _write_plan(plan, config.work_dir)
        output_file = config.output_dir / config.final_filename
        render_plan(plan, config.work_dir, output_file, config.target)
        print(f"Rendered {output_file}")
        return 0

    return 1


def create_project_skeleton() -> None:
    config = WorkflowConfig()
    Path("raw").mkdir(exist_ok=True)
    Path("work").mkdir(exist_ok=True)
    Path("output").mkdir(exist_ok=True)
    Path("configs").mkdir(exist_ok=True)
    if not DEFAULT_CONFIG.exists():
        DEFAULT_CONFIG.write_text(
            json.dumps(
                {
                    "project_name": config.project_name,
                    "raw_dir": str(config.raw_dir),
                    "work_dir": str(config.work_dir),
                    "output_dir": str(config.output_dir),
                    "final_filename": config.final_filename,
                    "target": config.target.__dict__,
                    "rough_cut": config.rough_cut.__dict__,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    print("Created raw/, work/, output/, and configs/workflow.json")


def _build_plan(config: WorkflowConfig) -> RoughCutPlan:
    media = analyze_directory(config.raw_dir)
    return build_rough_cut_plan(media, config.rough_cut)


def _write_plan(plan: RoughCutPlan, work_dir: Path) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    plan_path = work_dir / "rough_cut_plan.json"
    plan_path.write_text(
        json.dumps(
            {
                "duration": plan.duration,
                "clips": [
                    {"source": str(clip.source), "start": clip.start, "end": clip.end, "duration": clip.duration}
                    for clip in plan.clips
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return plan_path


if __name__ == "__main__":
    raise SystemExit(main())
