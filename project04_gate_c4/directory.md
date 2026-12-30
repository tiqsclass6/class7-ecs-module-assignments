# **Gate C4 directory map**

## Instructor additions

- `common/schemas/contracts.py`: strict Pydantic event/evidence/report contracts.
- `crews/`: inherited bounded C2 specialists; runtime default is deterministic, live CrewAI opt-in. The image includes CrewAI unless `ENABLE_CREWAI=false`.
- `fixtures/incident.json`: synthetic security denial event.
- `infra/c4.yaml`: new private workflow RDS, secrets, runtime/provision task definitions, IAM/SG resources, the incident log group, and the D2 signed-log groups for crewai, langgraph, and aws.
- `scripts/build_push.sh`: build x86_64 Docker image, push to ECR with immutable tag. `ENABLE_CREWAI` defaults to `true`.
- `scripts/deploy.sh`: guarded CloudFormation deployment, refuses to replace existing state.
- `scripts/run_task.sh`: RunTask one-off commands, waits for completion; CloudWatch holds command evidence.
- `tests/`: contract and safety checks; live tests are explicitly separate.
- `workflows/graph.py`: inherited C3 LangGraph state graph, sole lifecycle owner.
- `workflows/pg_cli.py`: PostgreSQL checkpoint CLI (start, inspect, resume, migrate).
- `Dockerfile`, `requirements.txt`, `requirements-live.txt`: runtime packaging.

## Student additions

- `evidence/c4-live-proof.txt`
- `evidence/c4-start.json`
- `evidence/c4-inspect-awaiting.json`
- `evidence/c4-resume-rejected.json`
- `evidence/c4-inspect-rejected.json`

## Evidence types

- Live CrewAI follow-up: `evidence/c4-crewai-proof.txt` and `evidence/c4-crewai-report.json`.
- Live integration run: `evidence/c4-integration-proof.txt` and `evidence/c4-integration-result.json`.
- Verified specialist and closure run: `evidence/c4-verified-proof.txt` and `evidence/c4-verified-result.json`.
