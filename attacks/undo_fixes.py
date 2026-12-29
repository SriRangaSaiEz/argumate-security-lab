"""A blocked attack only means something if the fix is what blocks it.

This script copies the project to a temp folder, removes one fix at a time,
and checks that the matching attack works again.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FIXES = [
    {
        "name": "list filter",
        "attack": "W1",
        "edits": [
            (
                "fixed/rag.py",
                r'def get_all_notes\(self, owner\):\n(\s+)return .*',
                r'def get_all_notes(self, owner):\n\1return self.collection.get()',
            ),
        ],
    },
    {
        "name": "delete filter",
        "attack": "W2",
        "edits": [
            (
                "fixed/rag.py",
                r'(def delete_note\(self, note_id, owner\):\n\s+where = ).*',
                r'\1{"note_id": note_id}',
            ),
        ],
    },
    {
        "name": "get_note filter",
        "attack": "W3",
        "edits": [
            (
                "fixed/rag.py",
                r'(def get_note\(self, note_id, owner\):\n\s+\w+ = self\.collection\.get\().*\)',
                r'\1where={"note_id": note_id})',
            ),
        ],
    },
    {
        "name": "search filter",
        "attack": "W4",
        "edits": [
            (
                "fixed/rag.py",
                r'(collection\.query\([^)]*?),\s*where=\{"owner": owner\}',
                r'\1',
            ),
        ],
    },
    {
        "name": "textContent",
        "attack": "W5",
        "edits": [
            (
                "fixed/static/script.js",
                r'title\.textContent = ',
                r'title.innerHTML = ',
            ),
        ],
    },
    {
        "name": "secret key",
        "attack": "W6",
        "edits": [
            (
                "fixed/app.py",
                r'if len\(secret_key\) < 16:\n\s+sys\.exit\(.*\)',
                r'secret_key = "dev-secret-key"',
            ),
        ],
    },
    {
        "name": "input check",
        "attack": "W7",
        "edits": [
            (
                "fixed/security.py",
                r'    if not isinstance\(value, str\):\n\s+abort\(.*\)\n',
                r'',
            ),
            (
                "fixed/app.py",
                r'debug=False',
                r'debug=True',
            ),
        ],
    },
    {
        "name": "rate limit",
        "attack": "W8",
        "edits": [
            (
                "fixed/security.py",
                r'"RATE_PER_SESSION", "10"',
                r'"RATE_PER_SESSION", "1000"',
            ),
        ],
    },
    {
        "name": "approval step",
        "attack": "A2",
        "edits": [
            (
                "fixed/agent.py",
                r'create_approval\(owner, note\["note_id"\], note\["topic"\], note\["text"\]\)',
                r'notes_store.delete_note(note["note_id"], owner)',
            ),
        ],
    },
    {
        "name": "single use",
        "attack": "C1",
        "edits": [
            (
                "fixed/security.py",
                r'return _pending\.pop\(approval_id\)',
                r'return item',
            ),
        ],
    },
    {
        "name": "approval owner",
        "attack": "C2",
        "edits": [
            (
                "fixed/security.py",
                r'if item is None or item\["owner"\] != owner:',
                r'if item is None:',
            ),
        ],
    },
    {
        "name": "stored note id",
        "attack": "C3",
        "edits": [
            (
                "fixed/app.py",
                r'notes_store\.delete_note\(item\["note_id"\], owner\)',
                r'notes_store.delete_note(data.get("note_id", item["note_id"]), owner)',
            ),
        ],
    },
    {
        "name": "origin check",
        "attack": "C4",
        "edits": [
            (
                "fixed/app.py",
                r'if not origin_allowed\(request\):',
                r'if False:',
            ),
        ],
    },
]


def escape_cell(text):
    return str(text).replace("\n", " ").replace("|", "\\|")


def find_result_line(output, attack_id):
    prefix = f"| {attack_id} |"
    for line in output.splitlines():
        if line.startswith(prefix):
            return line
    return ""


def check_fix(fix):
    name = fix["name"]
    attack = fix["attack"]
    temp_root = Path(tempfile.mkdtemp(prefix="argumate_undo_"))
    temp_project = temp_root / "project"
    try:
        shutil.copytree(
            ROOT,
            temp_project,
            ignore=shutil.ignore_patterns(".venv", "results", ".lab-data", "__pycache__", ".git"),
        )
        for rel_path, pattern, replacement in fix["edits"]:
            target = temp_project / rel_path
            original_text = target.read_text(encoding="utf-8")
            updated_text, count = re.subn(pattern, replacement, original_text, count=1)
            if count != 1:
                return (name, attack, False, f"PROBLEM: pattern not found in {rel_path}")
            target.write_text(updated_text, encoding="utf-8")

        command = [
            sys.executable,
            str(temp_project / "attacks" / "run_attacks.py"),
            "--version",
            "fixed",
            "--only",
            attack,
        ]
        try:
            process = subprocess.run(command, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return (name, attack, False, "PROBLEM: timed out after 120s")

        line = find_result_line(process.stdout, attack)
        if "| EXPLOITED |" in line:
            return (name, attack, True, "attack works again (good)")
        if line:
            detail = line
        else:
            detail = (process.stdout[-300:] + process.stderr[-300:]).strip()
        return (name, attack, False, f"PROBLEM: {detail}")
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


def write_report(rows):
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    date_text = datetime.now(timezone.utc).isoformat()
    lines = [
        "# Undo-fixes Check",
        "",
        "Each row copies the project to a temp folder, removes one fix, "
        "and checks that the matching attack becomes EXPLOITED.",
        "",
        f"Date: {date_text}",
        "",
        "| Fix | Attack | Result |",
        "|---|---|---|",
    ]
    for name, attack, _, status in rows:
        lines.append(f"| {name} | {attack} | {escape_cell(status)} |")
    markdown = "\n".join(lines) + "\n"
    (results_dir / "undo_fixes.md").write_text(markdown, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="Comma-separated attack IDs to run.")
    args = parser.parse_args()

    wanted_ids = {item.strip().upper() for item in args.only.split(",") if item.strip()}
    selected = [fix for fix in FIXES if not wanted_ids or fix["attack"] in wanted_ids]
    if not selected:
        print("No matching fixes found for --only.", file=sys.stderr)
        sys.exit(1)

    with ThreadPoolExecutor(max_workers=3) as executor:
        rows = list(executor.map(check_fix, selected))

    for name, attack, _, status in rows:
        print(f"{name:16} {attack:3}  {status}", flush=True)

    run_all = not wanted_ids and len(selected) == len(FIXES)
    if run_all:
        write_report(rows)

    has_problem = any(not ok for _, _, ok, _ in rows)
    sys.exit(1 if has_problem else 0)


if __name__ == "__main__":
    main()
