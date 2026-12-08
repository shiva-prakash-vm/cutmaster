#!/usr/bin/env python3
"""Install the cutmaster skills so an agent can use them outside this repository.

    python scripts/install_skills.py --tool claude              # ~/.claude/skills
    python scripts/install_skills.py --tool codex               # ~/.agents/skills
    python scripts/install_skills.py --tool antigravity         # ~/.gemini/config/skills
    python scripts/install_skills.py --tool all --project DIR   # DIR/.claude/skills and DIR/.agents/skills

Skills are copied by default; --link makes symlinks to this checkout instead.
Codex and Antigravity both read .agents/skills in a project, so they share one copy.
"""
import argparse
import shutil
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / ".agents" / "skills"

# tool -> (user folder under $HOME, project folder under the project root)
LOCATIONS = {
    "claude": (".claude/skills", ".claude/skills"),
    "codex": (".agents/skills", ".agents/skills"),
    "antigravity": (".gemini/config/skills", ".agents/skills"),
}


def destinations(tools, project):
    base = Path(project) if project else Path.home()
    index = 1 if project else 0
    dests = []
    for tool in tools:
        dest = base / LOCATIONS[tool][index]
        if dest not in dests:
            dests.append(dest)
    return dests


def install(dest: Path, link: bool) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for skill in sorted(p for p in SOURCE.iterdir() if (p / "SKILL.md").is_file()):
        target = dest / skill.name
        if target.is_symlink() or target.is_file():
            target.unlink()
        elif target.exists():
            shutil.rmtree(target)
        if link:
            target.symlink_to(skill, target_is_directory=True)
        else:
            shutil.copytree(skill, target)
        print(f"{'linked' if link else 'copied'} {skill.name} -> {target}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tool", choices=[*LOCATIONS, "all"], required=True)
    parser.add_argument("--project", metavar="DIR", help="install into this project instead of your home folder")
    parser.add_argument("--link", action="store_true", help="symlink to this checkout instead of copying")
    args = parser.parse_args()
    tools = list(LOCATIONS) if args.tool == "all" else [args.tool]
    for dest in destinations(tools, args.project):
        install(dest, args.link)
    return 0


if __name__ == "__main__":
    sys.exit(main())
