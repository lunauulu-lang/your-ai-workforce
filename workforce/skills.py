"""Load and check Agent Skills: folders with a SKILL.md file.

The format follows the open Agent Skills specification (agentskills.io):
SKILL.md starts with YAML front matter between two '---' lines. Two fields
are required: `name` and `description`. Then comes Markdown with
instructions.

This small reader understands simple `key: value` front matter, which is
all
the examples in this book use. For full YAML, use the official validator
(`skills-ref validate`) described in the book.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


@dataclass
class Skill:
    name: str
    description: str
    body: str
    folder: Path
    extra: dict = field(default_factory=dict)

    def summary(self) -> str:
        """What an agent sees before it decides to load the full skill."""
        return f"- {self.name}: {self.description}"


def parse_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        raise ValueError("SKILL.md must start with a '---' line")
    parts = text.split("\n---", 1)
    if len(parts) != 2:
        raise ValueError("front matter is not closed with a '---' line")
    header, body = parts[0][3:], parts[1].lstrip("-").lstrip("\n")
    data: dict = {}
    parent = None
    for line in header.strip().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"cannot read front matter line: {line!r}")
        key, value = line.split(":", 1)
        value = value.strip().strip('"').strip("'")
        if line[0] in " \t" and isinstance(parent, dict):
            parent[key.strip()] = (
                value  # one level of nesting, e.g. metadata
            )
        elif value == "":
            parent = data[key.strip()] = {}
        else:
            data[key.strip()], parent = value, None
    return data, body


def validate(folder: str | Path) -> list[str]:
    """Return a list of problems; empty means the skill folder looks
    valid."""
    folder = Path(folder)
    path = folder / "SKILL.md"
    if not path.exists():
        return ["SKILL.md is missing"]
    try:
        data, body = parse_front_matter(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [str(exc)]
    problems = []
    name = data.get("name", "")
    if not name:
        problems.append("'name' is required")
    elif len(name) > 64 or not NAME.match(name):
        problems.append(
            "'name' must be 1-64 lowercase letters, digits "
            "and single hyphens"
        )
    elif name != folder.name:
        problems.append(
            f"'name' ({name}) must match the folder name ({folder.name})"
        )
    description = data.get("description", "")
    if not description:
        problems.append("'description' is required")
    elif len(description) > 1024:
        problems.append("'description' must be at most 1024 characters")
    if len(body.splitlines()) > 500:
        problems.append(
            "keep SKILL.md under 500 lines; move details to references/"
        )
    return problems


def load(folder: str | Path) -> Skill:
    problems = validate(folder)
    if problems:
        raise ValueError(f"{folder}: " + "; ".join(problems))
    folder = Path(folder)
    data, body = parse_front_matter(
        (folder / "SKILL.md").read_text(encoding="utf-8")
    )
    extra = {
        k: v for k, v in data.items() if k not in {"name", "description"}
    }
    return Skill(
        name=data["name"],
        description=data["description"],
        body=body.strip(),
        folder=folder,
        extra=extra,
    )


def load_all(root: str | Path) -> dict[str, Skill]:
    return {
        s.name: s
        for s in (
            load(p)
            for p in sorted(Path(root).iterdir())
            if (p / "SKILL.md").exists()
        )
    }


def catalog(skills: dict[str, Skill]) -> str:
    return "Available skills (ask for one with use_skill):\n" + "\n".join(
        s.summary() for s in skills.values()
    )
