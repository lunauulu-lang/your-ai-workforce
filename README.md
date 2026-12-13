# YOUR AI WORKFORCE: companion code

<img src="docs/cover.jpg" alt="Cover of the book YOUR AI WORKFORCE by Alai Bek" width="220" align="right">

Companion code for the book **YOUR AI WORKFORCE: Build AI Digital
Employees with Python and Local AI Models** by Alai Bek
(ALAI BOOKS, First Edition, December 2026).

Plain Python, no framework. The core needs only Python 3.11 or newer
(tested with 3.11, 3.12 and 3.13 on Linux).

## Download

- **Easiest:** click the green **Code** button above, then **Download ZIP**.
  Unzip it and rename the folder `your-ai-workforce-main` to `companion`.
- **Fixed version:** open **Releases** on the right and download
  `your-ai-workforce-v1.0.0.zip`. Its SHA-256 checksum is listed in the
  release notes.

You don't need a GitHub account to download.

## Quick start (free, on your own computer)

1. Install Python (python.org) and Ollama (ollama.com/download).
2. `ollama pull qwen3:4b`
3. In this folder: `python -m workforce.doctor`
4. Try: `python ch06_agent.py "How much is MM-101?"`

On macOS and Linux, type `python3` instead of `python`
(or activate a virtual environment first).

No model yet? Practice with the rehearsal server. **It is not AI:**
it follows fixed rules so you can test the plumbing.

    python -m workforce.rehearsal
    # in a second terminal (macOS/Linux):
    export WORKFORCE_BASE_URL=http://127.0.0.1:11500/v1 WORKFORCE_MODEL=rehearsal
    # Windows PowerShell:
    $env:WORKFORCE_BASE_URL="http://127.0.0.1:11500/v1"; $env:WORKFORCE_MODEL="rehearsal"

## What was tested

- `python -m unittest discover -s tests` runs 32 automatic tests against
  the rehearsal server. They check the code, not the quality of any model.
- Every program was run against the rehearsal server.
- The MCP examples were run with the official MCP Python SDK 2.3.0.
- No output of a real AI model was recorded. Run `python owner_check.py`
  with your own model to check everything on your computer.

## Files

| File | Chapter |
|---|---|
| ch04_hello.py, ch04_chat.py | 4 First conversation |
| ch05_json.py | 5 Answers as data |
| ch06_agent.py | 6 Tools and the agent loop |
| ch07_desk.py, ch07_meaning.py | 7 Answering from documents |
| ch08_memory.py | 8 Memory |
| ch09_skills.py, skills/ | 9 Skills |
| ch10_approval.py | 10 Safety |
| mcp_shop_server.py, ch11_mcp_client.py, ch11_mcp_agent.py | 11 MCP |
| ch12_exam.py, shop/exam_cases.jsonl | 12 Exams and cost |
| ch13_team.py | 13 Team |
| run_shop.py, shop/inbox.jsonl | 14-15 Daily operation |
| workforce/ | the small library all chapters use |
| solutions/ | Appendix E (`python -m solutions.ex13_2`) |
| tests/ | automatic tests |
| owner_check.py | run every check and save a log |

## Optional: MCP (chapter 11)

    pip install --require-hashes -r requirements-mcp.txt

## Found a mistake?

Please open an **Issue** in this repository (a free GitHub account is
needed). Include your operating system, `python --version`, the exact
command and the full error text. Run `python -m workforce.secrets .` first
and never paste an API key.

## License

The code in this repository is released under the MIT License (see
`LICENSE`). The MIT License applies to the code only. It does **not**
cover the book's text, the cover image in `docs/`, or any other publisher
material, which remain © 2026 Alai Bek / ALAI BOOKS. Maple & Moss and its
data are fictional.
