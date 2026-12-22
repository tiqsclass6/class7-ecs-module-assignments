# **Final technical assessment — SEIR Project 04**

---

## **Executive summary**

This synthetic banking security project couples OAuth/OIDC identity, MCP constrained tools, OPA per-account policy, CrewAI investigative specialists, LangGraph incident checkpoints, and evidence verification. On 2026-12-20 a live private HTTPS trace denied account 9999, allowed account 1001, paused a HIGH incident across distinct ECS tasks, and passed `scripts/check_live_evidence.py`. A later C4 run called the B3 gateway, returned `engine=crewai`, and closed after the classroom reviewer subject was verified. **The signed trace checker passed. This is not a compliance certification, and instructor signoff remains pending.**

---

## **Scope and boundaries**

The banking ledger remains authoritative and write-restricted. C4 workflow checkpoints use a separate private PostgreSQL instance. The A4 MCP service was rechecked at desired and running count 0 after the live run. B3 gateway and bank remained at 1. The earlier saved assessment remains `SYNTHETIC_ONLY_NOT_LIVE_VERIFIED`. A later builder run with the submitted external index produced `EXTERNAL_REVIEW_REQUIRED`. That verdict is not a live certification.

---

## **Scenario**

- Identity: classroom issuer subject with role `ledger_observer` and entitled account `1001`
- Intended allowed account: `1001`; attempted unauthorized account: `9999`
- Requested tool: `get_account_summary`
- Live deny status: 403. Live allow status: 200. Token echo: no.
- Incident `e5fffa6f-c71e-4803-ae63-79fb33fd5577`, correlation `faa91112-25f5-412b-bd8d-3ffbaef9140a`
- C4 outcome: `AWAITING_REVIEW`, then `REJECTED`, with `actions_executed=[]`

---

## **Observations / findings**

1. [**LIVE — CHECKER**] Signed CloudWatch collection returned 7 events, empty quarantine, and checker PASS for the deny correlation. Manifest digest `ab05b5c20bea6b572012d065cce81b02616118e291e5085e60f5a093511116d4`.
2. [**LIVE — B3**] Positive smoke passed after the emitter rollout. Bank logs omitted the deny correlation and included the allow correlation.
3. [**LIVE — C4**] Distinct tasks started, inspected, rejected, and reinspected the same PostgreSQL thread. The assessed specialist path was deterministic.
4. [**LIVE — LEDGER**] Before and after digests matched, and reader privileges stayed SELECT.
5. [**PENDING**] The assessed resume used reviewer `instructor`. A later C4 resume verified classroom subject `classroom-reviewer`. Instructor signoff, cloud origin, and complete log delivery remain pending.
6. [**LIVE — CREWAI FOLLOW-UP**] A later incident, `e0ce8949-acaf-4cba-a08d-99f6a01511ba`, reused correlation `faa91112-25f5-412b-bd8d-3ffbaef9140a` and returned `engine=crewai`. Severity was `MEDIUM`, so the case completed without review. The handoff evidence stayed `verified=false`. That follow-up did not call the MCP gateway, and OPA did not adjudicate closure.
7. [**LIVE — C4 INTEGRATION**] Incident `a7c5fefe-cbf8-49eb-8566-2f40f0ada5fc` called the B3 gateway, returned `engine=crewai`, paused on the denial, and closed as `REJECTED` after reviewer `classroom-reviewer` was verified. Signed events for that correlation verified. The specialist input stayed `verified=false`. A later incident, `a54b4241-b815-4c32-8fa0-e36d9d9547ee`, verified signed denial events before specialist analysis and recorded a closure receipt. Neither run changes the builder verdict.

---

## **Control coverage**

Eight illustrative objectives are detailed in `CONTROL_MATRIX.md`. The submitted assessment rows are `EXTERNAL_REVIEW_REQUIRED`. Instructor review is still required. Neither the checker PASS nor the submitted artifacts is a normative NIST, CIS, or OWASP compliance determination.

---

## **Residual risks**

The gateway signs the OPA decision rather than the OPA container. Collection used operator workstation credentials. The retained manifest digest is not immutable storage. A first traced incident completed without review because its handoff event type missed the specialist control map; no replacement events were written for it. The earlier CrewAI follow-up copied denial text and completed at `MEDIUM` without a signed specialist event. The later C4 integration run left the specialist input `verified=false`. A subsequent C4 run verified signed denial events before setting `verified=true` and recorded the closure receipt. The B3 OPA sidecar was not queried directly. Classroom certificates now expire 2026-12-28 04:39 GMT. The 2026-12-20 teardown deleted the Lab 03, A4, B3, and C4 stacks, including the Lab 03 HTTP ALB. Instructor signoff is still pending. The D3 checker flags stay false.

---

## **Recommended next actions**

Obtain instructor signoff, move the OPA signing key into the policy component if that separation is required, collect with a dedicated reader role, renew classroom certificates before 2026-12-28 04:39 GMT, and keep the retained digest outside the evidence bundle. Retire the Lab 03 HTTP ALB only when that retirement is authorized.

---

## **Reviewer signoff**

- Reviewer principal: PENDING
- Assessment date: 2026-12-20
- CrewAI follow-up recorded: 2026-12-21
- C4 integration run recorded: 2026-12-21
- Evidence references: `project04_gate_d3/evidence/d3-live-proof.txt`, `d3-live-collection.json`, `d3-live-assessment.json`, `project04_gate_d4/evidence/d4-with-artifacts.json`, `project04_gate_c4/evidence/c4-integration-proof.txt`, and the earlier B3, B4, and C4 gate evidence
- Builder verdict: **EXTERNAL_REVIEW_REQUIRED**
- Final verdict: **SIGNED TRACE CHECKER PASS; NOT A COMPLIANCE CERTIFICATION**
