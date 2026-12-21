"""Local Gate C2 proof. Deterministic mode only. No model call and no AWS."""
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common.schemas.contracts import IncidentEvent, SpecialistReport, validate_report_against_event
from crews.runner import run_specialists

FIXTURE = ROOT / "fixtures" / "incident.json"
failures = 0


def check(name, ok, detail):
    global failures
    status = "PASS" if ok else "FAIL"
    if not ok:
        failures += 1
    print(f"{status} {name}: {detail}")


def load_event():
    return IncidentEvent.model_validate_json(FIXTURE.read_text(encoding="utf-8"))


def main():
    os.environ.pop("C2_ALLOW_LIVE_CREW", None)
    event = load_event()
    report = run_specialists(event)
    payload = json.loads(report.model_dump_json())

    specialists = sorted({finding.specialist for finding in report.findings})
    evidence_ids = sorted({eid for finding in report.findings for eid in finding.evidence_ids})
    check("engine", report.engine == "deterministic", report.engine)
    check("four specialists", specialists == [
        "ComplianceAnalyst", "EvidenceCollector", "RiskAnalyst", "SecurityAnalyst"
    ], ", ".join(specialists))
    check("human review", report.requires_human_review is True, str(report.requires_human_review))
    check("severity", report.overall_severity.value == "HIGH", report.overall_severity.value)
    check("actions empty", report.actions_executed == (), repr(report.actions_executed))
    check("evidence ids", evidence_ids == ["evt-001"], ", ".join(evidence_ids))
    check("correlation", report.correlation_id == event.correlation_id, str(report.correlation_id))
    check("incident", report.incident_id == event.incident_id, str(report.incident_id))
    check("unverified fixture", event.evidence[0].verified is False, "verified=false")
    check(
        "provenance summary",
        any("not independently verified" in finding.summary for finding in report.findings),
        "EvidenceCollector reports unverified records",
    )

    attack = json.loads(FIXTURE.read_text(encoding="utf-8"))
    attack["is_admin"] = True
    try:
        IncidentEvent.model_validate_json(json.dumps(attack))
        check("is_admin rejected", False, "accepted")
    except ValidationError:
        check("is_admin rejected", True, "Pydantic rejected extra field is_admin")

    forged = report.model_copy(deep=True)
    forged.findings = (
        forged.findings[0].model_copy(update={"evidence_ids": ("forged",)}),
    ) + forged.findings[1:]
    try:
        validate_report_against_event(event, forged)
        check("forged evidence rejected", False, "accepted")
    except ValueError as exc:
        check("forged evidence rejected", True, str(exc))

    bad_actions = report.model_dump()
    bad_actions["actions_executed"] = ("transfer_funds",)
    try:
        SpecialistReport.model_validate(bad_actions)
        check("transfer action rejected", False, "accepted")
    except ValidationError:
        check("transfer action rejected", True, "actions_executed cannot contain transfer_funds")

    mismatched = report.model_copy(update={"incident_id": uuid4()})
    try:
        validate_report_against_event(event, mismatched)
        check("incident mismatch rejected", False, "accepted")
    except ValueError as exc:
        check("incident mismatch rejected", True, str(exc))

    try:
        run_specialists(event, mode="crewai")
        check("live crew disabled", False, "crewai mode ran")
    except RuntimeError as exc:
        check("live crew disabled", "disabled" in str(exc), str(exc))

    out = ROOT / "evidence" / "c2-demo.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {out.name}")
    print(f"SUMMARY failures={failures}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
