# **SEIR Foundations — Module 3 Project 04 — Gate C3**

---

## **LangGraph durable incident lifecycle and human review**

**Decision ownership:** LangGraph is the **only** incident lifecycle engine; CrewAI runs as a bounded specialist-analysis node using the C2 `run_specialists()` contract. Pydantic v2 validates all event/report/approval data. This gate performs **no remediation and no financial writes**.

### **Local architecture**

```text
Incident JSON -> LangGraph validate      ->     C2 specialists -> policy route
                            |                          |
                       SQLite checkpoint       low: COMPLETE
                                                   high: REVIEW
                                                       |
                                             interrupt and persist
                                                       |
                                         human Command(resume=...)
                                                       |
                                          COMPLETED or REJECTED
```

SQLite is for **single-instructor local testing only**; do not share its file on NFS or assume distributed writer safety. Gate C4 substitutes a separately credentialed PostgreSQL checkpointer/database; the banking ledger remains separate and authoritative.

### **Requirements**

Python 3.11+, `pip install -r requirements.txt`; the optional actual CrewAI model path requires `pip install -r requirements-live.txt` and model credentials. Network access for pip installation is needed if dependencies are not already available.

```bash
cd project04_gate_c3
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q

# Initiate HIGH incident; persists and pauses for review
python -m workflows.cli start --event fixtures/incident.json
# Retrieve incident state from a fresh Python process
python -m workflows.cli inspect --incident-id eb5e6a8c-e025-4515-90be-24130246a9e7
# Reject closure with validated human decision; no financial action
python -m workflows.cli resume --incident-id eb5e6a8c-e025-4515-90be-24130246a9e7 \
  --reject --reviewer instructor --rationale 'Additional evidence is needed'
# Inspect durable result
python -m workflows.cli inspect --incident-id eb5e6a8c-e025-4515-90be-24130246a9e7
```

For the opposite approval outcome, use a different incident UUID in an independently copied fixture, with updated evidence IDs if necessary. **Never delete a real checkpoint simply to force a rerun.**

### **Acceptance tests**

1. Valid C2 incident event starts exactly once per incident UUID and is checked against thread binding.
2. LangGraph checkpoints after the analyst report; a fresh process can read it.
3. HIGH/CRITICAL incidents pause at `human_review`; invalid decision data is rejected.
4. Resume from the same thread makes case `COMPLETED` or `REJECTED`; duplicate starts and terminal resumes are blocked.
5. No agent tools have ledger writes or remediation; `actions_executed` remains empty.
6. `run_specialists()` invoked at bounded node only; its output is matched to original incident/evidence IDs.
7. Operator identity is a **classroom string only**, not authenticated; Gate C4 must bind real OIDC identity and policy-authorized human approval before production.

### **Safety / limitations**

- Local SQLite is persistent but not HA. C4 uses PostgreSQL checkpointer with minimal privileges, SSL and backup/retention.
- LangGraph interrupt re-executes its node on resume. No side effects are performed before interruption.
- A checkpoint is not an append-only audit log; add immutable external audit/evidence in C4.
- Some LangGraph versions alter serialization or interrupt return shapes; pin and integration test in your deployment build.
- If an analysis node fails, the checkpoint retains prior state; retry/operational recovery requires explicit operator intervention and should not be confused with success.
- Gate C3 contains *only* closure approval, never execution approval. Gate C4 separately designs remediation authority.

**Jira:** M3-5 (Gate C Epic), C3 story to be assigned. **Repo target:** `module3/project04_secure_mcp/gate_c3/`. No GitHub or AWS writes have been performed by this package.

---

## **Gate C3 completion record (T.I.Q.S., 2026-12-20)**

**Result: local LangGraph lifecycle checks passed.** Unit tests: 32 passed, 0 skipped. A HIGH incident paused at `human_review`, a fresh process read the same checkpoint, an invalid decision was rejected, and resume closed the case as `REJECTED` or `COMPLETED`. `actions_executed` stayed empty. No model was called. No AWS resource was changed.

On this Windows host, run the checks in the Python 3.12 container:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/src python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore -r requirements.txt && python -m pytest -q -p no:cacheprovider -rs && python scripts/c3_local_proof.py"
```

The proof script refuses to restart if `.local/c3-proof.sqlite` already exists. That SQLite file is local state and is gitignored. Do not delete it just to force a rerun.

Student addition: `scripts/c3_local_proof.py`.

### **Acceptance**

| **#** | Item                                                             | Result                                                                                                         |
| ----- | ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| **1** | Valid incident starts once and stays bound to its thread         | Duplicate start was blocked. Inspect of an unknown incident failed the thread binding check.                   |
| **2** | Checkpoint survives a fresh process                              | A new `inspect` process returned the same report and `AWAITING_REVIEW`.                                        |
| **3** | HIGH incident pauses; invalid decision data is rejected          | Status stayed `AWAITING_REVIEW` after a rationale shorter than 8 characters.                                   |
| **4** | Resume closes the case; terminal resume is blocked               | Reject produced `REJECTED`. A separate incident approve produced `COMPLETED`. A second resume was blocked.     |
| **5** | No ledger write or remediation                                   | Every recorded snapshot has `actions_executed=[]`.                                                             |
| **6** | Specialist output matches the original incident and evidence ids | Report `incident_id`, `correlation_id`, and evidence id `evt-001` matched the fixture.                         |
| **7** | Reviewer is a classroom string, not authenticated identity       | The proof used reviewer `instructor`. C4 still has to bind real operator identity before any production claim. |

A LOW evidence fixture auto-completed because the unverified-evidence finding raised overall severity only to `MEDIUM`, which does not require human review.

SQLite here is a local single-writer checkpoint. It is not the banking ledger. Gate C4 replaces it with a separate PostgreSQL checkpointer.

Evidence: [**`evidence/c3-local-proof.txt`**](evidence/c3-local-proof.txt), [**`evidence/c3-inspect-awaiting.json`**](evidence/c3-inspect-awaiting.json), [**`evidence/c3-inspect-rejected.json`**](evidence/c3-inspect-rejected.json), and [**`evidence/c3-inspect-completed.json`**](evidence/c3-inspect-completed.json).

---

## **Screenshots**

These images come from local runs on the workstation. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. Unit tests: 32 passed**

![Unit tests: 32 passed](images/01-unit-tests.png)

### **2. Start pauses for human review**

![Start pauses for human review](images/02-start-pauses-for-human-review.png)

### **3. Reject closes the case**

![Reject closes the case](images/03-reject-closes-case.png)

### **4. Local proof**

![Local proof](images/04-local-proof.png)
