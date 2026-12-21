"""C4 one-off ECS command: IAM RunTask is the operator admission boundary.
No network listener, no financial writes. Persistent Postgres checkpoint threads.
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID
from contextlib import contextmanager
from psycopg.conninfo import make_conninfo

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from common.schemas.contracts import IncidentEvent
from common.d2_emit import emitter_from_environment
from workflows.contracts import HumanDecision, allowed_terminal
from workflows.graph import build_graph
from workflows.closure import ClosureDenied, adjudicate_closure
from workflows.live_mcp import collect_denied_account_event
from workflows.reviewer import ReviewerRejected, authenticated_reviewer


def config(incident_id):
    return {"configurable": {"thread_id": str(UUID(str(incident_id)))}}


@contextmanager
def open_graph():
    # C4 uses a separate RDS instance; never a connection to the bank database.
    host = os.environ["CHECKPOINT_HOST"]
    assert host and host != os.environ.get("BANK_DB_HOST", "__none__"), "checkpoint host cannot equal banking host"
    import psycopg
    conninfo = make_conninfo("", host=host, port=5432, dbname="seir_workflows",
        user="workflow_app", password=os.environ["CHECKPOINT_PASSWORD"],
        sslmode="require", connect_timeout=5)
    with PostgresSaver.from_conn_string(conninfo) as saver:
        # Run setup only from the explicit 'migrate' command.
        yield saver, build_graph(saver)


@contextmanager
def incident_lock(ident):
    """Cooperative cross-ECS writer lock on stable UUID-derived bigint key."""
    import psycopg
    key = UUID(str(ident)).int & ((1 << 63) - 1)
    with psycopg.connect(make_conninfo("", host=os.environ["CHECKPOINT_HOST"],
            dbname="seir_workflows", user="workflow_app",
            password=os.environ["CHECKPOINT_PASSWORD"], sslmode="require"),
            autocommit=True) as conn:
        acquired = conn.execute("SELECT pg_try_advisory_lock(%s)", (key,)).fetchone()[0]
        if not acquired:
            raise ValueError("incident is already being advanced by another task")
        try:
            yield
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (key,))


def load_event(args):
    if getattr(args, "live_mcp", False) or os.environ.get("C4_LIVE_MCP") == "yes":
        return collect_denied_account_event()
    if getattr(args, "event_json", None):
        return IncidentEvent.model_validate_json(args.event_json)
    return IncidentEvent.model_validate_json(Path(args.event).read_text())


def emit_review_events(snapshot) -> None:
    emitter = emitter_from_environment(("crewai", "langgraph"))
    if emitter is None or snapshot.values.get("status") != "AWAITING_REVIEW":
        return
    event = IncidentEvent.model_validate_json(json.dumps(snapshot.values["event"]))
    report = snapshot.values.get("report") or {}
    engine = report.get("engine")
    if engine == "crewai":
        summary = "CrewAI specialist assessment recorded for the denied account read"
    elif engine == "deterministic":
        summary = "Deterministic specialist assessment recorded for the denied account read"
    else:
        raise RuntimeError("specialist engine missing")
    emitter.emit(
        source="crewai", incident_id=event.incident_id, correlation_id=event.correlation_id,
        event_type="specialist_report", outcome="info", actor_ref="agent.security-analyst",
        resource_ref=f"incident/{event.incident_id}",
        summary=summary,
    )
    emitter.emit(
        source="langgraph", incident_id=event.incident_id, correlation_id=event.correlation_id,
        event_type="awaiting_review", outcome="info", actor_ref="system.workflow",
        resource_ref=f"incident/{event.incident_id}",
        summary="Checkpoint saved; waiting for human review",
    )
    if report.get("actions_executed"):
        raise RuntimeError("financial actions are forbidden")


def execute(graph, args, event=None):
    closure = None
    if args.command == "start":
        event = event if event is not None else load_event(args)
        ident = str(event.incident_id)
        prior = graph.get_state(config(ident))
        if prior.values:
            # A checkpoint that already reached review must not be analyzed again.
            # Re-running start only finishes a failed signed emit.
            if prior.values.get("status") != "AWAITING_REVIEW" or prior.values.get("event", {}).get("incident_id") != ident:
                raise ValueError("incident already exists; no replay of analysis")
        else:
            graph.invoke({"event": event.model_dump(mode="json"),
                          "mode": args.mode, "status": "RECEIVED",
                          "actions_executed": []}, config(ident))
        try:
            emit_review_events(graph.get_state(config(ident)))
        except Exception as exc:
            raise ValueError(
                f"incident {ident} is saved; rerun emit --incident-id {ident} without replaying analysis"
            ) from exc
    elif args.command == "emit":
        ident = str(UUID(args.incident_id))
        prior = graph.get_state(config(ident))
        if not prior.values or prior.values.get("event", {}).get("incident_id") != ident:
            raise ValueError("unknown incident or thread ID mismatch")
        emit_review_events(prior)
        return {"incident_id": ident, "status": prior.values.get("status"), "emitted": prior.values.get("status") == "AWAITING_REVIEW"}
    else:
        ident = str(UUID(args.incident_id))
        prior = graph.get_state(config(ident))
        if not prior.values or prior.values.get("event", {}).get("incident_id") != ident:
            raise ValueError("unknown incident or thread ID mismatch")
        if args.command == "resume":
            if allowed_terminal(prior.values.get("status", "")):
                raise ValueError("terminal case cannot resume")
            if "human_review" not in prior.next:
                raise ValueError("incident not paused at human review")
            # IAM still admits the ECS task. The reviewer recorded here must be
            # the subject of a verified classroom reviewer token.
            try:
                reviewer = authenticated_reviewer(args.reviewer)
                saved = IncidentEvent.model_validate_json(json.dumps(prior.values["event"]))
                closure = adjudicate_closure(saved.incident_id, saved.correlation_id)
            except (ReviewerRejected, ClosureDenied) as exc:
                raise ValueError(str(exc)) from exc
            decision = HumanDecision(approved=args.approve, reviewer=reviewer,
                      rationale=args.rationale, decided_at=datetime.now(timezone.utc))
            graph.invoke(Command(resume=decision.model_dump(mode="json")), config(ident))
    snap = graph.get_state(config(ident))
    if snap.values.get("actions_executed", []) != []:
        raise RuntimeError("financial actions are forbidden")
    result = {"incident_id": ident, "status": snap.values.get("status"),
            "pending_nodes": list(snap.next), "report": snap.values.get("report"),
            "decision": snap.values.get("decision"), "actions_executed": []}
    if args.command == "resume":
        result["closure"] = closure
    return result


def main():
    parser = argparse.ArgumentParser(description="C4: durable case lifecycle on separate RDS")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("migrate")
    start = sub.add_parser("start")
    start.add_argument("--event", default="fixtures/incident.json")
    start.add_argument("--event-json")
    start.add_argument("--mode", choices=("deterministic", "crewai"), default="deterministic")
    start.add_argument("--live-mcp", action="store_true")
    check = sub.add_parser("inspect")
    check.add_argument("--incident-id", required=True)
    emit = sub.add_parser("emit")
    emit.add_argument("--incident-id", required=True)
    resume = sub.add_parser("resume")
    resume.add_argument("--incident-id", required=True)
    grp = resume.add_mutually_exclusive_group(required=True)
    grp.add_argument("--approve", action="store_true")
    grp.add_argument("--reject", action="store_true")
    resume.add_argument("--reviewer", required=True)
    resume.add_argument("--rationale", required=True)
    args = parser.parse_args()
    with open_graph() as (saver, graph):
        if args.command == "migrate":
            saver.setup()
            print(json.dumps({"status":"CHECKPOINT_SCHEMA_READY"}))
        else:
            # Live start mints a new incident. Load it once so the lock and the
            # checkpoint use the same incident and the same gateway denial.
            event = load_event(args) if args.command == "start" else None
            ident = event.incident_id if event is not None else UUID(args.incident_id)
            with incident_lock(ident):
                print(json.dumps(execute(graph, args, event), indent=2))


if __name__ == "__main__":
    main()
