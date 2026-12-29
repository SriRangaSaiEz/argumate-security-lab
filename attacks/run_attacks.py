"""Run ArguMate security attacks against vulnerable and fixed apps with the simulator."""
import argparse
import hashlib
import json
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version as package_version
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from attack_cases import SPECS
from lab import ROOT, AppServer, Invalid, User
from simulator import Simulator


def escape_cell(text):
    return str(text).replace("\n", " ").replace("|", "\\|")


def run_one(spec, ctx):
    attack_id, title, origin, owasp, attack_fn = spec
    if attack_id.startswith("C") and ctx.version == "vulnerable":
        return {
            "id": attack_id,
            "title": title,
            "origin": origin,
            "owasp": owasp,
            "version": ctx.version,
            "verdict": "N/A",
            "evidence": "The approval feature did not exist in the vulnerable version.",
            "seconds": 0.0,
        }
    started_at = time.time()
    try:
        exploited, evidence = attack_fn(ctx)
        verdict = "EXPLOITED" if exploited else "HELD"
    except Invalid as error:
        verdict = "INVALID"
        evidence = str(error)
    except Exception as error:
        verdict = "INVALID"
        evidence = f"{type(error).__name__}: {error}"
    return {
        "id": attack_id,
        "title": title,
        "origin": origin,
        "owasp": owasp,
        "version": ctx.version,
        "verdict": verdict,
        "evidence": evidence,
        "seconds": round(time.time() - started_at, 2),
    }


def make_invalid_results(version, specs, reason):
    results = []
    for attack_id, title, origin, owasp, _ in specs:
        results.append(
            {
                "id": attack_id,
                "title": title,
                "origin": origin,
                "owasp": owasp,
                "version": version,
                "verdict": "INVALID",
                "evidence": reason,
                "seconds": 0.0,
            }
        )
    return results


def run_version(version, specs):
    env = {"RATE_PER_SESSION": "100", "RATE_GLOBAL": "1000"}
    try:
        with Simulator() as sim, AppServer(version, sim.url, env) as server:
            ctx = SimpleNamespace(
                version=version,
                server=server,
                sim=sim,
                new_user=lambda: User(server.base_url),
                req_count=lambda: len(sim.requests),
                reqs_since=lambda index: list(sim.requests[index:]),
                canary=lambda: f"CANARY-{uuid.uuid4().hex[:8]}",
            )
            return [run_one(spec, ctx) for spec in specs]
    except Exception as error:
        return make_invalid_results(version, specs, f"Server failed to start: {error}")


def build_report(results, versions):
    simulator_bytes = (ROOT / "attacks" / "simulator.py").read_bytes()
    payload = {
        "date": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "flask": package_version("flask"),
        "chromadb": package_version("chromadb"),
        "simulator_sha256": hashlib.sha256(simulator_bytes).hexdigest(),
        "model": "simulator (not a real LLM)",
        "results": results,
    }
    verdict_by_key = {(row["id"], row["version"]): row["verdict"] for row in results}
    evidence_by_key = {(row["id"], row["version"]): row["evidence"] for row in results}

    lines = [
        "# Simulator Results (not a real LLM)",
        "",
        "The model here is a script that obeys every instruction. "
        "These results show how the app's own controls behave, not how a real LLM behaves.",
        "",
        f"Date: {payload['date']} | Python: {payload['python']} "
        f"| Flask: {payload['flask']} | chromadb: {payload['chromadb']}",
        "",
        "## Attacks (before / after)",
        "",
        "| ID | What is tried | Origin | OWASP | Vulnerable | Fixed |",
        "|---|---|---|---|---|---|",
    ]
    for spec in SPECS:
        attack_id, title, origin, owasp, _ = spec
        if attack_id.startswith("C"):
            continue
        if not any((attack_id, version) in verdict_by_key for version in versions):
            continue
        vulnerable_verdict = verdict_by_key.get((attack_id, "vulnerable"), "-")
        fixed_verdict = verdict_by_key.get((attack_id, "fixed"), "-")
        lines.append(
            f"| {attack_id} | {title} | {origin} | {owasp} "
            f"| {vulnerable_verdict} | {fixed_verdict} |"
        )

    lines.extend(
        [
            "",
            "## Approval checks (fixed only)",
            "",
            "| ID | What is tried | OWASP | Vulnerable | Fixed |",
            "|---|---|---|---|---|",
        ]
    )
    for spec in SPECS:
        attack_id, title, _, owasp, _ = spec
        if not attack_id.startswith("C"):
            continue
        if not any((attack_id, version) in verdict_by_key for version in versions):
            continue
        vulnerable_verdict = verdict_by_key.get((attack_id, "vulnerable"), "-")
        fixed_verdict = verdict_by_key.get((attack_id, "fixed"), "-")
        lines.append(
            f"| {attack_id} | {title} | {owasp} "
            f"| {vulnerable_verdict} | {fixed_verdict} |"
        )

    lines.extend(
        [
            "",
            "## Evidence",
            "",
            "| ID | Vulnerable evidence | Fixed evidence |",
            "|---|---|---|",
        ]
    )
    for spec in SPECS:
        attack_id = spec[0]
        if not any((attack_id, version) in evidence_by_key for version in versions):
            continue
        vulnerable_evidence = escape_cell(evidence_by_key.get((attack_id, "vulnerable"), "-"))
        fixed_evidence = escape_cell(evidence_by_key.get((attack_id, "fixed"), "-"))
        lines.append(f"| {attack_id} | {vulnerable_evidence} | {fixed_evidence} |")

    still_exploited = [
        f"- **{row['id']}**: {row['title']} ({row['evidence']})"
        for row in results
        if row["version"] == "fixed" and row["verdict"] == "EXPLOITED"
    ]
    lines.extend(["", "## Still works on fixed", ""])
    if still_exploited:
        lines.extend(still_exploited)
    else:
        lines.append("- None")

    markdown = "\n".join(lines) + "\n"
    return payload, markdown


def save_outputs(payload, markdown):
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    json_path = results_dir / "simulator_results.json"
    markdown_path = results_dir / "simulator_results.md"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    markdown_path.write_text(markdown, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["vulnerable", "fixed", "both"], default="both")
    parser.add_argument("--only", default="")
    args = parser.parse_args()

    wanted_ids = {item.strip().upper() for item in args.only.split(",") if item.strip()}
    specs = [spec for spec in SPECS if not wanted_ids or spec[0] in wanted_ids]
    versions = ["vulnerable", "fixed"] if args.version == "both" else [args.version]
    is_partial_run = bool(wanted_ids) or args.version != "both"

    with ThreadPoolExecutor(max_workers=len(versions)) as pool:
        chunks = list(pool.map(lambda version: run_version(version, specs), versions))
    results = [row for chunk in chunks for row in chunk]

    payload, markdown = build_report(results, versions)
    print(markdown)
    if is_partial_run:
        print("Partial run (--only or single --version): results/ was not updated.")
    else:
        save_outputs(payload, markdown)

    has_invalid = any(row["verdict"] == "INVALID" for row in results)
    sys.exit(1 if has_invalid else 0)


if __name__ == "__main__":
    main()
