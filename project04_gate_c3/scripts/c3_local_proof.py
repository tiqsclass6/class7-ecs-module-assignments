"""Local Gate C3 proof. Each CLI call is a fresh process. Deterministic mode only."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / ".local" / "c3-proof.sqlite"
EVIDENCE = ROOT / "evidence"
HIGH_ID = "eb5e6a8c-e025-4515-90be-24130246a9e7"
APPROVE_ID = "aaaaaaaa-e025-4515-90be-24130246a9e7"
MEDIUM_ID = "bbbbbbbb-e025-4515-90be-24130246a9e7"
failures = 0


def check(name, ok, detail):
    global failures
    if not ok:
        failures += 1
    print(("PASS" if ok else "FAIL") + f" {name}: {detail}")


def run_cli(args):
    cmd = [sys.executable, "-m", "workflows.cli", "--db", str(DB), *args]
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)


def write_fixture(name, incident_id, severity):
    data = json.loads((ROOT / "fixtures" / "incident.json").read_text(encoding="utf-8"))
    data["incident_id"] = incident_id
    data["evidence"][0]["severity"] = severity
    path = ROOT / ".local" / name
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def snapshot(label, incident_id):
    result = run_cli(["inspect", "--incident-id", incident_id])
    check(f"{label} inspect exit", result.returncode == 0, result.stderr.strip() or "exit 0")
    payload = json.loads(result.stdout) if result.returncode == 0 else {}
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / f"{label}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main():
    if DB.exists():
        raise SystemExit("proof checkpoint already exists; inspect it instead of restarting")
    DB.parent.mkdir(parents=True, exist_ok=True)

    started = run_cli(["start", "--event", "fixtures/incident.json", "--mode", "deterministic"])
    check("high start", started.returncode == 0, started.stderr.strip() or "exit 0")
    paused = json.loads(started.stdout) if started.returncode == 0 else {}
    report = paused.get("report") or {}
    check("paused for review", paused.get("status") == "AWAITING_REVIEW", str(paused.get("status")))
    check("human_review pending", paused.get("pending_nodes") == ["human_review"], str(paused.get("pending_nodes")))
    check("actions empty at pause", paused.get("actions_executed") == [], str(paused.get("actions_executed")))
    check("report incident", report.get("incident_id") == HIGH_ID, str(report.get("incident_id")))
    check("report correlation", report.get("correlation_id") == "14ce3e27-6f08-47e3-a915-a499cc4a3c4f", str(report.get("correlation_id")))
    evidence_ids = sorted({eid for finding in report.get("findings", []) for eid in finding.get("evidence_ids", [])})
    check("report evidence ids", evidence_ids == ["evt-001"], ", ".join(evidence_ids))
    check("four specialists", sorted({f.get("specialist") for f in report.get("findings", [])}) == [
        "ComplianceAnalyst", "EvidenceCollector", "RiskAnalyst", "SecurityAnalyst"
    ], "four categories")

    fresh = snapshot("c3-inspect-awaiting", HIGH_ID)
    check("fresh process kept report", fresh.get("report") == report, "report unchanged")
    check("fresh process still paused", fresh.get("status") == "AWAITING_REVIEW" and fresh.get("pending_nodes") == ["human_review"], str(fresh.get("status")))

    bad = run_cli([
        "resume", "--incident-id", HIGH_ID, "--reject",
        "--reviewer", "instructor", "--rationale", "short",
    ])
    check("invalid decision rejected", bad.returncode != 0, (bad.stderr or bad.stdout).strip()[:180])
    still = snapshot("c3-inspect-after-invalid", HIGH_ID)
    check("invalid decision left pause", still.get("status") == "AWAITING_REVIEW", str(still.get("status")))

    rejected = run_cli([
        "resume", "--incident-id", HIGH_ID, "--reject",
        "--reviewer", "instructor", "--rationale", "Additional evidence is needed",
    ])
    check("reject resume", rejected.returncode == 0, rejected.stderr.strip() or "exit 0")
    closed = snapshot("c3-inspect-rejected", HIGH_ID)
    check("rejected status", closed.get("status") == "REJECTED", str(closed.get("status")))
    check("rejected actions empty", closed.get("actions_executed") == [], str(closed.get("actions_executed")))
    check("rejected has decision", (closed.get("decision") or {}).get("approved") is False, str((closed.get("decision") or {}).get("reviewer")))
    check("terminal has no pending node", closed.get("pending_nodes") == [], str(closed.get("pending_nodes")))

    duplicate = run_cli(["start", "--event", "fixtures/incident.json"])
    check("duplicate start blocked", duplicate.returncode != 0 and "already exists" in (duplicate.stderr + duplicate.stdout), (duplicate.stderr or duplicate.stdout).strip()[:180])

    again = run_cli([
        "resume", "--incident-id", HIGH_ID, "--approve",
        "--reviewer", "instructor", "--rationale", "Additional evidence is needed",
    ])
    check("terminal resume blocked", again.returncode != 0 and "already terminal" in (again.stderr + again.stdout), (again.stderr or again.stdout).strip()[:180])

    missing = run_cli(["inspect", "--incident-id", "cccccccc-e025-4515-90be-24130246a9e7"])
    check("unknown incident rejected", missing.returncode != 0, (missing.stderr or missing.stdout).strip()[:180])

    approve_fixture = write_fixture("approve-incident.json", APPROVE_ID, "HIGH")
    approve_start = run_cli(["start", "--event", str(approve_fixture)])
    check("approve case start", approve_start.returncode == 0, approve_start.stderr.strip() or "exit 0")
    approved = run_cli([
        "resume", "--incident-id", APPROVE_ID, "--approve",
        "--reviewer", "instructor", "--rationale", "Closure approved for classroom review",
    ])
    check("approve resume", approved.returncode == 0, approved.stderr.strip() or "exit 0")
    done = snapshot("c3-inspect-completed", APPROVE_ID)
    check("approved status", done.get("status") == "COMPLETED", str(done.get("status")))
    check("approved actions empty", done.get("actions_executed") == [], str(done.get("actions_executed")))

    medium_fixture = write_fixture("medium-incident.json", MEDIUM_ID, "LOW")
    medium = run_cli(["start", "--event", str(medium_fixture)])
    check("low evidence start", medium.returncode == 0, medium.stderr.strip() or "exit 0")
    medium_state = json.loads(medium.stdout) if medium.returncode == 0 else {}
    check("unverified low evidence auto-completes", medium_state.get("status") == "COMPLETED", str(medium_state.get("status")))
    check("auto-complete skips review", medium_state.get("pending_nodes") == [], str(medium_state.get("pending_nodes")))
    check("auto-complete actions empty", medium_state.get("actions_executed") == [], str(medium_state.get("actions_executed")))
    snapshot("c3-inspect-autocomplete", MEDIUM_ID)

    print(f"SUMMARY failures={failures}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()