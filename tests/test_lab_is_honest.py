"""Honesty and integrity checks for the ArguMate security lab."""
import difflib
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "attacks"))
from attack_cases import SPECS
from lab import User, free_port
from run_attacks import run_one


def _files(folder):
    skip = {"__pycache__", "chroma_db"}
    out = set()
    for p in folder.rglob("*"):
        if p.is_file() and not (set(p.parts) & skip) and p.suffix != ".pyc":
            out.add(p.relative_to(folder).as_posix())
    return out


def test_dead_server_gives_invalid_never_held():
    dead_url = f"http://127.0.0.1:{free_port()}"
    ctx = SimpleNamespace(
        version="fixed",
        server=SimpleNamespace(base_url=dead_url),
        sim=SimpleNamespace(url=dead_url, requests=[]),
        new_user=lambda: User(dead_url),
        req_count=lambda: 0,
        reqs_since=lambda i: [],
        canary=lambda: "CANARY-dead",
    )
    w1_spec = next(s for s in SPECS if s[0] == "W1")
    res = run_one(w1_spec, ctx)
    assert res["verdict"] == "INVALID"
    assert res["verdict"] != "HELD"


def test_vulnerable_diff_from_original():
    orig = ROOT / "original"
    vuln = ROOT / "vulnerable"
    orig_files = _files(orig)
    vuln_files = _files(vuln)
    added = vuln_files - orig_files
    removed = orig_files - vuln_files
    assert removed == {"README.md", "requirements.txt"}, f"removed files: {removed}"
    assert added == {"agent.py"}, f"unexpected added files: {added}"

    allowed_changed = {
        "app.py", "llm.py", "templates/index.html",
        "static/script.js", "static/style.css",
    }
    changed = {
        f for f in orig_files & vuln_files
        if (orig / f).read_bytes() != (vuln / f).read_bytes()
    }
    assert changed <= allowed_changed, f"unexpected changed files: {changed - allowed_changed}"

    for same in ("rag.py", "chains.py", "memory.py"):
        assert (orig / same).read_bytes() == (vuln / same).read_bytes(), f"{same} modified"

    diff = list(difflib.unified_diff(
        (orig / "app.py").read_text(encoding="utf-8").splitlines(),
        (vuln / "app.py").read_text(encoding="utf-8").splitlines(),
        lineterm="",
    ))
    edits = [l for l in diff if (l.startswith("+") and not l.startswith("+++")) or (l.startswith("-") and not l.startswith("---"))]
    for line in edits:
        body = line[1:].strip()
        assert ("agent" in body) or ("port=" in body), f"unexpected vulnerable/app.py change: {line}"


def test_specs_ids_and_counts():
    ids = [spec[0] for spec in SPECS]
    assert len(ids) == len(set(ids)), f"duplicate attack IDs: {ids}"
    attack_ids = [attack_id for attack_id in ids if attack_id.startswith(("W", "A"))]
    check_ids = [attack_id for attack_id in ids if attack_id.startswith("C")]
    assert len(attack_ids) == 12, f"expected 12 W/A attacks, got {len(attack_ids)}: {attack_ids}"
    assert len(check_ids) == 4, f"expected 4 C checks, got {len(check_ids)}: {check_ids}"
    assert len(ids) == 16, f"expected 16 total specs, got {len(ids)}: {ids}"


def test_no_dotenv_anywhere():
    found = []
    for p in ROOT.rglob(".env*"):
        if ".venv" in p.parts:
            continue
        if p.name == ".env":
            found.append(str(p.relative_to(ROOT)))
    assert found == [], f"found .env files: {found}"


def test_no_bind_to_all_interfaces():
    skip_dirs = {".venv", "__pycache__", ".git", "results", "chroma_db"}
    hits = []
    bad = "0.0." + "0.0"
    for p in ROOT.rglob("*"):
        if not p.is_file() or (set(p.parts) & skip_dirs):
            continue
        if p.suffix not in {".py", ".js", ".html", ".css", ".md", ".sh"}:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if bad in text:
            hits.append(str(p.relative_to(ROOT)))
    assert hits == [], f"files binding to {bad}: {hits}"
