"""Run every check in one go and save a log you can keep or share.

    python owner_check.py            (uses your WORKFORCE_* settings,
    e.g. Ollama)

It runs: the unit tests (rehearsal server, no AI), the doctor (your real
model),
the support-desk exam (your real model), and the MCP test if the SDK is
installed.
Results go to owner_check_log.txt. Nothing is sent anywhere.
"""

import datetime
import platform
import subprocess
import sys

STEPS = [
    (
        "Unit tests (rehearsal, no AI)",
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
    ),
    ("Doctor (your model)", [sys.executable, "-m", "workforce.doctor"]),
    ("Exam (your model)", [sys.executable, "ch12_exam.py"]),
    ("Team (your model)", [sys.executable, "ch13_team.py"]),
]

with open("owner_check_log.txt", "w", encoding="utf-8") as log:
    log.write(
        f"{datetime.datetime.now().isoformat()}  {platform.platform()}  "
        f"Python {platform.python_version()}\n"
    )
    for title, command in STEPS:
        print(f"== {title}")
        done = subprocess.run(
            command, capture_output=True, text=True, timeout=3600
        )
        output = (done.stdout + done.stderr).strip()
        print(output[-1500:], "\n")
        log.write(
            f"\n== {title}  (exit code {done.returncode})\n{output}\n"
        )
print("Saved owner_check_log.txt")
