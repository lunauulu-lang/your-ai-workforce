"""Find secrets that were pasted into files by mistake, before you share
a folder."""

from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERNS = {
    "OpenAI-style key": re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    "Anthropic-style key": re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    "Google API key": re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    "GitHub token": re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"),
    "AWS access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "Private key block": re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    ),
    "Key assigned in code": re.compile(
        r"(?i)(api_key|apikey|secret|token|password)"
        r"\s*=\s*['\"][^'\"\s]{12,}['\"]"
    ),
}
SKIP = {".git", ".venv", "venv", "__pycache__", "node_modules"}


def scan(root: str | Path) -> list[tuple[str, int, str]]:
    hits = []
    for path in Path(root).rglob("*"):
        if not path.is_file() or any(part in SKIP for part in path.parts):
            continue
        if path.stat().st_size > 2_000_000:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(lines, start=1):
            for label, pattern in PATTERNS.items():
                if pattern.search(line):
                    hits.append((str(path), number, label))
    return hits


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    hits = scan(root)
    for path, number, label in hits:
        print(f"POSSIBLE SECRET  {path}:{number}  ({label})")
    print(
        "No secrets found."
        if not hits
        else f"{len(hits)} possible secret(s). Remove them."
    )
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
