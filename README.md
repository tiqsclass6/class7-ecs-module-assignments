# **SEIR Foundations — Module 3 / Project 04: Secure Banking MCP Gateway**

> Let an AI agent read the Lab 03 synthetic banking ledger through a private MCP gateway, and stop it from moving money, running SQL, or reaching the database directly. Identity, OPA policy, incident review, and signed evidence are added gate by gate.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Project%2004-1F6FEB?style=for-the-badge)**
**![AWS ECS Fargate](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![CloudFormation](https://img.shields.io/badge/IaC-CloudFormation-FF4F8B?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![Docker](https://img.shields.io/badge/Docker-linux%2Famd64-2496ED?style=for-the-badge&logo=docker&logoColor=white)**
**![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)**
**![MCP](https://img.shields.io/badge/MCP-read--only%20tools-5B4B8A?style=for-the-badge)**
**![OPA](https://img.shields.io/badge/OPA-default%20deny-7D9199?style=for-the-badge)**
**![Gates](https://img.shields.io/badge/gates-16%2F16%20recorded-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** An agent may call two read-only MCP tools, `get_account_summary` and `get_transaction_history`. The gateway validates the request, the B3 proxy checks a classroom JWT and an OPA decision, and a private bank adapter reads the Lab 03 ledger with a SELECT-only role. CrewAI specialists produce a report. The original gate runs used deterministic mode, and a later C4 follow-up ran live CrewAI. LangGraph owns the incident checkpoint. Gates D1 through D4 bind the trace into a hash chain and a capstone assessment.

```text
Agent / MCP client
  -> MCP gateway (read-only tools, Pydantic-validated)         Track A
  -> JWT identity + OPA policy, fail closed                    Track B
  -> private banking read adapter (SELECT-only DB role)        Track A
  -> RDS PostgreSQL ledger from Lab 03

CrewAI specialists + LangGraph incident lifecycle              Track C
Correlated, hash-chained security evidence + capstone report   Track D
```

**What it builds on.** The Lab 03 stack `seir-m3-lab03-gate02` supplies the VPC, private subnets, ECS cluster, NAT gateway, and ledger RDS on PostgreSQL 16.16. Project 04 does not replace that ledger. The C4 workflow database is a separate private RDS instance and is not the banking ledger.

**Why it matters.** Once a whole project is done, an AI agent can read banking data only through a private, audited gateway. The agent cannot move money, run SQL, or reach the database, and every decision leaves tamper-evident evidence.

**Course source.** [**SEIR-Foundations `module3/project04`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/project04). Gate A1 was checked against commit `c2628d9`. Later gates were checked against commit `0d8ada2`. Region `us-east-1`. Synthetic accounts only.

**Project guide.** [**RECRUITER.md**](RECRUITER.md) explains this project in plain language for executives, hiring managers, and recruiters.

**Status.** All 16 student gates have completion or review records. The live trace checker passed. A later C4 run verified signed denial events before specialist analysis, recorded the closure boundary, and closed as `REJECTED` after the classroom reviewer subject was verified. The D4 builder verdict is `EXTERNAL_REVIEW_REQUIRED`. That is not `LIVE_VERIFIED`, and it is not a compliance certification. Instructor signoff is still pending.

| **Gate** | Topic                                                 | Runs on        | Status                   | Record                                                                                         |
| -------- | ----------------------------------------------------- | -------------- | ------------------------ | ---------------------------------------------------------------------------------------------- |
| **A1**   | Architecture and trust boundaries                     | Design         | Reviewed                 | [**review record**](project04_gate_a1/architecture.md#15-gate-a1-review-record)                |
| **A2**   | Two read-only MCP tools and private bank read adapter | Local          | Done                     | [**completion record**](project04_gate_a2/README.md#gate-a2-completion-record-tiqs-2026-12-20) |
| **A3**   | Correlated audit telemetry and safe denials           | Local          | Done                     | [**completion record**](project04_gate_a3/README.md#gate-a3-completion-record-tiqs-2026-12-20) |
| **A4**   | Private ECS Fargate deployment                        | AWS            | Done                     | [**completion record**](project04_gate_a4/README.md#gate-a4-completion-record-tiqs-2026-12-20) |
| **B1**   | Zero-trust identity architecture                      | Design         | Reviewed                 | [**review record**](project04_gate_b1/architecture.md#10-gate-b1-review-record)                |
| **B2**   | OAuth JWT validation and OPA/Rego                     | Local          | Done                     | [**completion record**](project04_gate_b2/README.md#gate-b2-completion-record-tiqs-2026-12-20) |
| **B3**   | Private ECS identity enforcement, OPA, and TLS        | AWS            | Done                     | [**completion record**](project04_gate_b3/README.md#gate-b3-completion-record-tiqs-2026-12-20) |
| **B4**   | Adversarial zero-trust validation                     | AWS            | Done                     | [**completion record**](project04_gate_b4/README.md#gate-b4-completion-record-tiqs-2026-12-20) |
| **C1**   | Multi-agent investigation design                      | Design         | Reviewed                 | [**review record**](project04_gate_c1/architecture.md#14-gate-c1-review-record)                |
| **C2**   | CrewAI specialists and Pydantic contracts             | Local          | Done                     | [**completion record**](project04_gate_c2/README.md#gate-c2-completion-record-tiqs-2026-12-20) |
| **C3**   | LangGraph durable lifecycle and human review          | Local          | Done                     | [**completion record**](project04_gate_c3/README.md#gate-c3-completion-record-tiqs-2026-12-20) |
| **C4**   | ECS and LangGraph PostgreSQL checkpoints              | AWS            | Done                     | [**completion record**](project04_gate_c4/README.md#gate-c4-completion-record-tiqs-2026-12-20) |
| **D1**   | Correlated evidence contracts                         | Local          | Done                     | [**completion record**](project04_gate_d1/README.md#gate-d1-completion-record-tiqs-2026-12-20) |
| **D2**   | Authenticated source collection                       | Local          | Done                     | [**completion record**](project04_gate_d2/README.md#gate-d2-completion-record-tiqs-2026-12-20) |
| **D3**   | Controlled adversarial investigation                  | Local and live | Done                     | [**completion record**](project04_gate_d3/README.md#gate-d3-completion-record-tiqs-2026-12-20) |
| **D4**   | Capstone assessment                                   | Local          | External review required | [**completion record**](project04_gate_d4/README.md#gate-d4-completion-record-tiqs-2026-12-20) |

### **Module 3 branch index**

Each Module 3 lab is a separate branch of this repository. This branch is the default, so the repository page opens on Project 04.

| **Branch**                                                                                                              | Lab              | Topic                                                                | Runs on       |
| ----------------------------------------------------------------------------------------------------------------------- | ---------------- | -------------------------------------------------------------------- | ------------- |
| **[**`seir-cobol-ecs-lab`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir-cobol-ecs-lab)**     | Lab 01           | Run COBOL once as an ECS Fargate task                                | AWS           |
| **[**`seir_lab02_cobol_ecs`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab02_cobol_ecs)** | Lab 02           | COBOL as an always-on service behind an ALB, all gates in one record | AWS           |
| **[**`seir_lab02_gate01`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab02_gate01)**       | Lab 02 / Gate 01 | Local COBOL + FastAPI service in Docker                              | Local         |
| **[**`seir_lab02_gate02`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab02_gate02)**       | Lab 02 / Gate 02 | COBOL + FastAPI on ECS Fargate                                       | AWS           |
| **[**`seir_lab02_gate03`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab02_gate03)**       | Lab 02 / Gate 03 | ECS desired-state recovery and incident response                     | AWS           |
| **[**`seir_lab03_gate01`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab03_gate01)**       | Lab 03 / Gate 01 | Persistent synthetic ledger with local PostgreSQL                    | Local         |
| **[**`seir_lab03_gate02`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab03_gate02)**       | Lab 03 / Gate 02 | Private RDS PostgreSQL + ECS Fargate ledger                          | AWS           |
| **[**`seir_lab03_gate03`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab03_gate03)**       | Lab 03 / Gate 03 | Concurrent transactions, failure injection, and recovery             | Local and AWS |
| **[**`seir_lab03_gate04`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab03_gate04)**       | Lab 03 / Gate 04 | Read-only agentic AI monitoring with LangGraph                       | Local         |
| **[**`seir_lab04_full`**](https://github.com/tiqsclass6/class7-ecs-module-assignments/tree/seir_lab04_full)**           | Project 04       | Secure banking MCP gateway, 16 gates (this branch)                   | Local and AWS |

### **Architecture and Workflows**

The network diagram shows where each component runs and which hop each security group allows. The workflow chart follows one read request from token to ledger, then follows the evidence to the assessment. Both are animated: a bright pulse follows the numbered steps in order, and the allow and deny branches are drawn separately. A GIF copy of the network diagram, [**network-diagram.gif**](diagrams/network-diagram.gif), is available for slides and posts.

![Project 04 network diagram. The operator reaches the Lab 03 load balancer and starts one-off ECS tasks with IAM. Client tasks call the private MCP gateway with a JWT, the gateway calls the bank adapter, and the adapter reads the private ledger RDS. C4 tasks use a separate workflow RDS. Egress to the issuer Lambda, ECR, Secrets Manager and CloudWatch goes through the NAT gateway.](diagrams/network-diagram.svg)

![Project 04 request and decision workflow. A client gets a classroom JWT and calls a tool. The gateway checks the JWT, then OPA checks the account. A no at either check fails closed and a denial opens a C4 review case. A yes reads the ledger through the bank adapter. Every outcome becomes a signed event that D2, D1, D3 and D4 verify and assess.](diagrams/workflow-chart.svg)

---

## **Requirements**

| **Tool**                 | Used for                                                                                                                         |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| **Lab 03 Gate 02 stack** | Existing VPC, private subnets, ECS cluster, NAT gateway, and migrated ledger RDS                                                 |
| **AWS CLI v2**           | Deploy, describe, scale, collect logs, and confirm stack state. Tested with 2.44.2                                               |
| **CloudFormation**       | A4, B3, and C4 stacks. This project has no Terraform files                                                                       |
| **Docker Desktop**       | linux/amd64 image builds and `python:3.12-slim-bookworm` test runs. Engine 29.10.1                                               |
| **Python**               | Gate tests and evidence tools. Host Python is 3.15.3. Gate tests ran in the 3.12 container because host pytest was not installed |
| **Git and Git Bash**     | Repo history and the lab shell scripts. Git Bash is required on this Windows host                                                |
| **OPA**                  | Local Rego tests and the B3 policy sidecar                                                                                       |
| **OpenSSL**              | Seven-day classroom TLS material for B3                                                                                          |

Each AWS deploy was confirmed with its cost before it ran. The original gate runs used deterministic CrewAI mode. A later C4 follow-up used a model API key for one live CrewAI task. That key is not stored in this repository.

---

## **Project Structure**

```text
seir_lab04_full/
├── project04_gate_a1/          # architecture review and baseline check
├── project04_gate_a2/          # local MCP tools and bank read adapter
├── project04_gate_a3/          # audit telemetry
├── project04_gate_a4/          # private ECS deployment
├── project04_gate_b1/          # identity architecture review
├── project04_gate_b2/          # local JWT proxy and OPA policy
├── project04_gate_b3/          # private ECS identity, TLS, and OPA
├── project04_gate_b4/          # adversarial checks on the B3 stack
├── project04_gate_c1/          # incident investigation design
├── project04_gate_c2/          # deterministic specialist report
├── project04_gate_c3/          # local LangGraph checkpoint lifecycle
├── project04_gate_c4/          # ECS tasks and workflow RDS checkpoints
├── project04_gate_d1/          # evidence contracts and hash chain
├── project04_gate_d2/          # signed source collection
├── project04_gate_d3/          # adversarial scenario and live trace checker
├── project04_gate_d4/          # capstone assessment and live acceptance
├── diagrams/                   # animated SVG diagrams and a GIF copy of the network diagram
├── tools/diagrams/             # generator for every animated SVG diagram
├── RECRUITER.md                # plain-language project guide
├── docs/RUNBOOK.md             # ordered path for a new run
├── .gitattributes
├── .gitignore
└── README.md
```

Each gate folder keeps the course name, so the course `cd project04_gate_xx` commands still work. Student evidence lives under that gate's `evidence/` folder. Redacted screenshots live under its `images/` folder. Generated `evidence_output/`, local keys, and run state are gitignored. `project04_gate_d4/external_evidence/` holds the sanitized D4 submission. The course package excludes that folder from the ZIP.

---

## **Steps Used to Complete This Lab**

Work stayed in gate order. A gate was recorded with evidence before the next gate started. Commands and expected output are in each gate README. For a new run, follow [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

1. **A1 — Architecture review.** Reviewed the Lab 03 trust boundaries against the live `seir-m3-lab03-gate02` stack and the Lab 03 application routes. The ledger routes had no application authentication, RDS was private, and the only public entry was the Lab 03 HTTP ALB.
2. **A2 — Read-only MCP tools.** Built the two read-only MCP tools and the private bank read adapter locally. All 7 definition-of-done items passed. No AWS change was made.
3. **A3 — Audit telemetry.** Added correlated audit telemetry and safe denials. All 8 definition-of-done items passed locally.
4. **A4 — Private ECS deployment.** The Lab 03 stack required by this gate had been deleted after the A1 check. It was redeployed and migrated, then the A4 stack was deployed into that VPC. Reader provisioning printed `READ_ROLE_LEAST_PRIVILEGE_OK`. The private smoke printed `A4_PRIVATE_MCP_SMOKE_OK`. All 10 acceptance criteria were recorded.
5. **B1 — Identity architecture.** Selected the identity design for later gates: RS256 access tokens, a dedicated MCP audience, and no identity provider compiled into the gateway. No AWS change was made.
6. **B2 — JWT and OPA, local.** Added local JWT validation and OPA default deny in front of the MCP tools. Unit tests, OPA tests, and the loopback proof passed.
7. **B3 — Identity on ECS.** Deployed the classroom issuer, TLS, OPA sidecar, and private gateway. Negative smoke, positive smoke, and the OPA outage check passed. The legacy A4 MCP service was scaled to 0.
8. **B4 — Adversarial validation.** Repeated the adversarial checks on the running B3 stack, including the OPA outage and the post-restore positive smoke. This gate did not deploy a new stack.
9. **C1 — Investigation design.** Completed the incident design review. LangGraph is the only component allowed to advance incident status. CrewAI returns a report and does not write the ledger.
10. **C2 — Specialist report.** Ran the deterministic specialist path. The demo report required human review and executed no actions. Live CrewAI was not run.
11. **C3 — LangGraph lifecycle.** Ran the local LangGraph lifecycle. A HIGH incident paused for review, a fresh process read the checkpoint, and reject closed the case with `actions_executed=[]`.
12. **C4 — Checkpoints on ECS.** Deployed `seir-m3-project04-c4` with a separate private workflow RDS. Start, inspect, and resume used distinct ECS tasks. The incident task could not open TCP 5432 to the ledger. A later run on incident `a54b4241-b815-4c32-8fa0-e36d9d9547ee` verified signed denial events, stored specialist evidence with `verified=true`, recorded the closure boundary, and closed as `REJECTED` with reviewer `classroom-reviewer`.
13. **D1 — Evidence contracts.** Built and verified the synthetic correlated manifest. The chain verified, and `all_sources_verified` stayed false because the fixture is not authenticated provenance.
14. **D2 — Signed collection.** Verified signed envelopes locally. A tampered JWT event was quarantined and the collector exited 2. The original D2 record did not claim live CloudWatch collection.
15. **D3 — Adversarial investigation.** Passed the offline adversarial scenario, then ran the live end-to-end path. Signed emitters were deployed, account 9999 returned 403, account 1001 returned 200, and the HIGH incident paused across ECS tasks. `scripts/check_live_evidence.py` returned PASS for incident `e5fffa6f-c71e-4803-ae63-79fb33fd5577`.
16. **D4 — Capstone.** Generated the synthetic assessment, then submitted sanitized observations for D4-01 through D4-08. The builder recomputed each SHA-256. The new verdict is `EXTERNAL_REVIEW_REQUIRED`.

The live deny correlation was `faa91112-25f5-412b-bd8d-3ffbaef9140a`. The allow correlation was `555eb78a-a324-4e81-a556-6803f872e3dd`. Before and after ledger digests matched. Reader privileges stayed SELECT. Balances were not printed.

---

## **Artifacts**

Two kinds of proof are saved. The redacted text and JSON evidence from the 2026-12-20 run is listed in the first table. The redacted screenshots from a second, disposable deployment on 2026-12-21 are indexed under **Screenshots** below. Account IDs, IAM identity, public IPs, account-bearing ARNs, Windows user paths, tokens, and secrets were omitted from both.

| **Gate** | Evidence                                                                                                                                                                                                                                                                                 |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A1**   | [**baseline check**](project04_gate_a1/evidence/a1-baseline-verification.txt)                                                                                                                                                                                                            |
| **A2**   | [**live proof**](project04_gate_a2/evidence/a2-live-proof.txt)                                                                                                                                                                                                                           |
| **A3**   | [**live proof**](project04_gate_a3/evidence/a3-live-proof.txt)                                                                                                                                                                                                                           |
| **A4**   | [**live deployment**](project04_gate_a4/evidence/a4-live-deployment.txt)                                                                                                                                                                                                                 |
| **B1**   | [**review evidence**](project04_gate_b1/evidence/b1-architecture-review.txt)                                                                                                                                                                                                             |
| **B2**   | [**live proof**](project04_gate_b2/evidence/b2-live-proof.txt)                                                                                                                                                                                                                           |
| **B3**   | [**live proof**](project04_gate_b3/evidence/b3-live-proof.txt), [**open-item retest**](project04_gate_b3/evidence/b3-open-items-retest.txt)                                                                                                                                              |
| **B4**   | [**live proof**](project04_gate_b4/evidence/b4-live-proof.txt), [**incident report**](project04_gate_b4/INCIDENT_REPORT_B4.md)                                                                                                                                                           |
| **C1**   | [**review evidence**](project04_gate_c1/evidence/c1-architecture-review.txt)                                                                                                                                                                                                             |
| **C2**   | [**local proof**](project04_gate_c2/evidence/c2-local-proof.txt), [**demo JSON**](project04_gate_c2/evidence/c2-demo.json)                                                                                                                                                               |
| **C3**   | [**local proof**](project04_gate_c3/evidence/c3-local-proof.txt)                                                                                                                                                                                                                         |
| **C4**   | [**live proof**](project04_gate_c4/evidence/c4-live-proof.txt), [**CrewAI proof**](project04_gate_c4/evidence/c4-crewai-proof.txt), [**integration proof**](project04_gate_c4/evidence/c4-integration-proof.txt), [**verified proof**](project04_gate_c4/evidence/c4-verified-proof.txt) |
| **D1**   | [**local proof**](project04_gate_d1/evidence/d1-local-proof.txt), [**manifest**](project04_gate_d1/evidence/d1-manifest.json)                                                                                                                                                            |
| **D2**   | [**local proof**](project04_gate_d2/evidence/d2-local-proof.txt)                                                                                                                                                                                                                         |
| **D3**   | [**offline proof**](project04_gate_d3/evidence/d3-local-proof.txt), [**live proof**](project04_gate_d3/evidence/d3-live-proof.txt), [**live assessment**](project04_gate_d3/evidence/d3-live-assessment.json)                                                                            |
| **D4**   | [**synthetic assessment**](project04_gate_d4/evidence/d4-assessment.json), [**external assessment**](project04_gate_d4/evidence/d4-with-artifacts.json), [**live acceptance**](project04_gate_d4/LIVE_ACCEPTANCE.md), [**capstone report**](project04_gate_d4/CAPSTONE_REPORT.md)        |

The signed deny manifest digest is `ab05b5c20bea6b572012d065cce81b02616118e291e5085e60f5a093511116d4`. The matching ledger digest is `3667b2889cdecc643b13f7ca6527172d2b6d3202dc2deab6d8ee35b7b9aa65c5`.

### **Screenshots**

The screenshots are in each gate's `images/` folder and embedded in that gate's README (A1 and B1 use `architecture.md`). The 2026-12-21 deployment rebuilt the Lab 03, A4, B3 and C4 stacks to capture the live images, and the same night all of it was torn down again.

- **Terminal images** are rendered from the real command output by a script that removes account IDs, email addresses and local paths. They are not raw window captures.
- **AWS console images** are raw browser screenshots. The account header, ARNs and security group IDs are blacked out.
- **Design gates** (A1, B1, C1) show checklist views of each gate's document, not runtime output.
- **D3 live** includes one operator-signed `aws` event. It records a `DescribeTasks` observation of two stopped ECS tasks and was not emitted by ECS. The checker still treats cloud origin and complete log delivery as unproven.
- **2026-12-31 recaptures** replace the unit-test images for A3, B3, B4 and C4 with the current pass counts (20, 68, 91 and 44). They also add C4 console and live-start images, a B4 security group console image, and a D3 image of the expected `FAIL` from the automated runbook run. Two D4 images show the leftovers listed after the stacks were deleted (2027-01-01) and the account empty after the Step 18 teardown.

| **Gate** | Screenshots                                | What they show                                                                                                                                     |
| -------- | ------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A1**   | [**3 images**](project04_gate_a1/images/)  | Definition of done, live private database, load balancer as the only public entry                                                                  |
| **A2**   | [**6 images**](project04_gate_a2/images/)  | Unit tests and local proof against the PostgreSQL ledger                                                                                           |
| **A3**   | [**4 images**](project04_gate_a3/images/)  | Unit tests and local proof: correlation, safe denials, audit schema                                                                                |
| **A4**   | [**7 images**](project04_gate_a4/images/)  | Unit tests, live deploy, reader provisioning, ECS services, CloudWatch evidence                                                                    |
| **B1**   | [**1 image**](project04_gate_b1/images/)   | Definition of done and review record                                                                                                               |
| **B2**   | [**3 images**](project04_gate_b2/images/)  | Unit tests, OPA policy tests, loopback proof                                                                                                       |
| **B3**   | [**9 images**](project04_gate_b3/images/)  | Live issuer, deploy, negative and positive smoke, console and CloudWatch                                                                           |
| **B4**   | [**5 images**](project04_gate_b4/images/)  | Local validation, OPA tests, legacy A4 retired, security group review and console                                                                  |
| **C1**   | [**1 image**](project04_gate_c1/images/)   | Acceptance criteria                                                                                                                                |
| **C2**   | [**3 images**](project04_gate_c2/images/)  | Unit tests, deterministic specialist report, guardrails                                                                                            |
| **C3**   | [**4 images**](project04_gate_c3/images/)  | Unit tests, pause for human review, reject closes the case                                                                                         |
| **C4**   | [**12 images**](project04_gate_c4/images/) | Live deploy, checkpoint recovery across ECS tasks, rejection and closure, stack and stopped-task console, live CrewAI start and the saved live log |
| **D1**   | [**2 images**](project04_gate_d1/images/)  | Unit tests, manifest build and verify                                                                                                              |
| **D2**   | [**3 images**](project04_gate_d2/images/)  | Unit tests, signed collection, tampered event quarantined                                                                                          |
| **D3**   | [**6 images**](project04_gate_d3/images/)  | Unit tests, offline scenario, live signed trace, checker PASS with one manually signed event, checker FAIL in the automated run                    |
| **D4**   | [**5 images**](project04_gate_d4/images/)  | Unit tests, synthetic assessment, external artifacts review required, teardown verified empty and the leftovers it cleans up                       |

---

## **Teardown**

Teardown ran on 2026-12-20. All four stacks were deleted with `aws cloudformation delete-stack` in dependency order, and each `wait stack-delete-complete` returned success. A read-only check afterward found no SEIR stacks, RDS instances, load balancers, NAT gateways, Elastic IPs, or ECS clusters.

The stacks were rebuilt on 2026-12-21 to capture the screenshots and deleted again the same night with the same steps. The first teardown had scheduled the 12 `seir/m3/project04/*` secrets for deletion with a 7-day recovery window, which kept their names reserved and blocked the rebuild until they were force-deleted. The issuer IAM role left over from the first run also blocked the issuer script until it was removed. This time the secrets were deleted with `--force-delete-without-recovery`. A read-only check found no SEIR stacks, RDS instances or snapshots, NAT gateways, load balancers, ECS clusters, ECR repositories, secrets, Lambda functions, log groups or VPCs, and `aws iam get-role` returned `NoSuchEntity` for the issuer role.

1. **Delete the C4 stack.** The workflow database uses `DeletionPolicy: Snapshot`, so deletion created the final snapshot `seir-m3-project04-c4-snapshot-workflowdb-vqgmnlzittpt`.

   ```bash
   aws cloudformation delete-stack --region us-east-1 --stack-name seir-m3-project04-c4
   aws cloudformation wait stack-delete-complete --region us-east-1 --stack-name seir-m3-project04-c4
   ```

2. **Delete the B3 and A4 stacks.** Neither stack depends on the other. Plain stack deletion was used instead of the gate cleanup scripts, so the A4 ECR repositories remain with the B3 and C4 images.

   ```bash
   aws cloudformation delete-stack --region us-east-1 --stack-name seir-m3-project04-b3
   aws cloudformation delete-stack --region us-east-1 --stack-name seir-m3-project04-a4
   aws cloudformation wait stack-delete-complete --region us-east-1 --stack-name seir-m3-project04-b3
   aws cloudformation wait stack-delete-complete --region us-east-1 --stack-name seir-m3-project04-a4
   ```

3. **Delete the Lab 03 stack last.** A4, B3, and C4 ran inside its network. Its database uses `DeletionPolicy: Delete`, so no final snapshot was kept, and the `seir_bank_reader` role went with the database. This removed the HTTP ALB, the NAT gateway, and the Elastic IP.

   ```bash
   aws cloudformation delete-stack --region us-east-1 --stack-name seir-m3-lab03-gate02
   aws cloudformation wait stack-delete-complete --region us-east-1 --stack-name seir-m3-lab03-gate02
   ```

The stacks were built and deleted once more on 2026-12-31 to test [**`docs/RUNBOOK.md`**](docs/RUNBOOK.md). Deleting the stacks left 12 secrets, 6 ECR repositories, the issuer Lambda with its log group and IAM role, and the C4 snapshot in the account. None of these bills by the hour, but all of them block the next run. Step 18 of the runbook now lists them with a leftovers check and removes them. The Windows AWS CLI adds a carriage return to text output, so the delete loops strip it with `tr -d '\r'`. Without that, one secret failed with `Invalid name`. A final read-only check found the account empty apart from one unrelated ECR repository.

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **Agreement across layers.** A read tool is safe only when identity, account scope, and the database role all agree. A valid token for account 1001 still has to be denied for account 9999.
- **Authentication is not authorization.** The gateway can accept a JWT and still block the tool call.
- **No ledger credentials for the agent.** The bank adapter is the only component that reads RDS, and its role is SELECT-only.
- **Durable checkpoints.** A checkpoint has to survive the process that created it. C4 proved that by reading the same incident from a later ECS task.
- **Evidence is not certification.** A passing hash chain is not a compliance certificate. The D4 builder stops at `EXTERNAL_REVIEW_REQUIRED` even after artifacts are submitted.

**b. Struggles.**

- **Missing baseline.** The Lab 03 stack was gone when A4 started, so the baseline had to be redeployed and migrated before the gateway could be proven.
- **Git Bash path rewriting.** Git Bash rewrites container paths and AWS `file://` paths. Docker mounts and AWS CLI file arguments needed Windows paths or `MSYS_NO_PATHCONV=1`.
- **UTF-16 files.** Files written by the editor sometimes landed as UTF-16. Bash and Python rejected those files until they were converted to UTF-8 with LF endings.
- **Host Python.** Host Python 3.15 did not have the gate packages. Tests and the capstone builder ran in `python:3.12-slim-bookworm`.
- **Skipped review.** The first live incident completed without review because the handoff event type was not in the deterministic specialist control map. A second real deny and allow was run. No replacement events were written for the first incident.
- **Live CrewAI follow-up.** The earlier model report returned severity `MEDIUM` and completed without review. A later integration run paused a `LOW` CrewAI report because the live denial evidence requires review, then wrote a signed specialist event.
- **CrewAI stop words.** The first live model call failed because the default CrewAI client sends `stop`, and the selected model rejects that parameter. The live adapter disables stop-word support.
- **Checker limits.** The D3 checker PASS does not prove cloud origin, complete log delivery, or instructor signoff. Those checker flags stayed false. A later C4 run verified signed denial events and recorded the closure receipt. The B3 OPA sidecar was still not queried directly. C4 resume verified the classroom reviewer subject `classroom-reviewer`. That subject is not an instructor principal.

**c. Teardown and savings.** Teardown ran on 2026-12-20 after all 16 gates were recorded. Deleting the four stacks stopped the Lab 03 NAT gateway, the HTTP ALB, both RDS instances, and the B3 Fargate tasks. Before teardown, the combined estimate was about $0.25 per hour plus the C4 workflow database. Removing the snapshot, secrets, images, issuer Lambda, and log groups cleared about $7 per month of remaining storage and secret charges. The project now has no running AWS cost.

---

## **References**

### **AWS and protocol documentation**

- [**Amazon ECS services**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs_services.html)
- [**Amazon ECS task networking**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html)
- [**Amazon ECS Service Connect TLS**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-connect-tls.html)
- [**Amazon RDS PostgreSQL**](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html)
- [**AWS CloudFormation**](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/Welcome.html)
- [**Amazon CloudWatch Logs**](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/WhatIsCloudWatchLogs.html)
- [**MCP authorization specification**](https://modelcontextprotocol.org/specification/2026-07-28/basic/authorization)
- [**Open Policy Agent on Docker**](https://www.openpolicyagent.org/docs/deploy/docker)

### **Framework references**

- [**NIST Cybersecurity Framework 2.0**](https://www.nist.gov/cyberframework)
- [**NIST SP 800-53 Rev. 5**](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [**CIS Controls v8.1**](https://www.cisecurity.org/controls/v8-1)
- [**OWASP Top 10 for LLM Applications 2025**](https://genai.owasp.org/llm-top-10/)

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                                     | Cause and fix                                                                                                                                                              |
| --------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Bash refused a helper script**                                | The file was UTF-16. Convert it to UTF-8 with LF, then rerun                                                                                                               |
| **`SyntaxError: source code string cannot contain null bytes`** | A Python source file was UTF-16. Convert it before import or collection                                                                                                    |
| **Docker could not see a bind mount**                           | Git Bash `/tmp` is not bind-mountable. Mount a Windows path and set `MSYS_NO_PATHCONV=1`                                                                                   |
| **AWS CLI could not read `file:///tmp/...`**                    | The Windows CLI cannot read Git Bash temp paths. Pass a Windows path                                                                                                       |
| **`describe-log-streams` rejected the request**                 | `--log-stream-name-prefix` cannot be combined with `--order-by LastEventTime`. List streams, then sort locally                                                             |
| **Host `emit_aws.py` failed with `No module named pydantic`**   | Rerun the signer in the Python 3.12 container with the gate requirements                                                                                                   |
| **D4 tests failed with `FileNotFoundError`**                    | Tests read `evidence/d3-offline-report.json`. Generate the offline report only for capstone runs                                                                           |
| **Capstone refused to write the assessment**                    | The generator will not overwrite an existing output file. Use a new output path                                                                                            |
| **Positive smoke exited 0, then the runner failed**             | The task ENI was already released. Read the task logs afterward. This run printed `B3_POSITIVE_SMOKE_OK`                                                                   |
| **First live incident skipped human review**                    | The handoff event type was not in the specialist control map. The assessed run used the classroom type `mcp_tool_denied`. The signed MCP event remains `tool_call_blocked` |
| **CrewAI rejected parameter `stop`**                            | The selected model rejects the default CrewAI stop words. The live adapter disables stop-word support                                                                      |
| **CrewAI follow-up completed without review**                   | The live report severity was `MEDIUM`. The workflow pauses only for `HIGH` or `CRITICAL`. No signed specialist event is written unless the case pauses                     |

### **b. Misconfiguration and version differences**

- **IaC tool.** The parent folder is named `Terraform`, but Project 04 deploys with CloudFormation.
- **Cloud Map records.** Course B3 and B4 templates still set `ContainerName` and `ContainerPort` on Cloud Map A records. The student B3 template registers those records with `RegistryArn` only.
- **OPA 1.10.1.** OPA rejects `--log-level=warn`. The B3 sidecar uses `--log-level=error`.
- **C4 engine version.** Course C4 does not pin `EngineVersion`. The workflow database came up as PostgreSQL 18.3. The Lab 03 ledger remains PostgreSQL 16.16.
- **`ClusterArn` outputs.** Lab 03, A4, and B3 stack outputs named `ClusterArn` contain the cluster name, not a full ARN. `aws ecs run-task` accepts that name.
- **D2 log group prefix.** The D2 collector accepts only log groups that start with `/aws/ecs/`. The original B3 and C4 log groups did not use that prefix, which is why the first D2 record stayed local. The current B3 stack creates `/aws/ecs/seir-m3-project04-live/{jwt,opa,mcp}`. The current C4 stack creates `/aws/ecs/seir-m3-project04-live/{crewai,langgraph,aws}`. Stack create fails if those fixed names already exist.
- **`python3` on PowerShell.** PowerShell has no `python3`. Gate commands on this host use the container interpreter or Windows `python`.

### **c. Commands used to troubleshoot**

| **Purpose**                                                | Command                                                                                                                                                       |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Confirm AWS identity without printing it into evidence** | `aws sts get-caller-identity`                                                                                                                                 |
| **Stack state**                                            | `aws cloudformation describe-stacks --stack-name <stack> --region us-east-1`                                                                                  |
| **Service counts**                                         | `aws ecs describe-services --cluster <cluster> --services <service> --region us-east-1`                                                                       |
| **Why a task stopped**                                     | `aws ecs describe-tasks --cluster <cluster> --tasks <task> --region us-east-1`                                                                                |
| **Recent task logs**                                       | `aws logs tail <log-group> --region us-east-1 --since 30m`                                                                                                    |
| **Gate tests**                                             | `docker run --rm python:3.12-slim-bookworm` with the gate folder mounted                                                                                      |
| **OPA policy tests**                                       | `MSYS_NO_PATHCONV=1 docker run --rm seir-b4-opa test /policies -v`                                                                                            |
| **Live trace check**                                       | `python scripts/check_live_evidence.py` from the D3 or D4 gate folder                                                                                         |
| **Capstone with artifacts**                                | `python -m capstone --external-artifact-index external_evidence/index.json --external-root external_evidence --output evidence_output/d4-with-artifacts.json` |

---

## **Author and Contributors**

| **Role**           | **Name**                                 |
| ------------------ | ---------------------------------------- |
| **Author**         | T.I.Q.S.                                 |
| **Group Leader**   | John Sweeney                             |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack |
| **Cloud Platform** | AWS                                      |
| **Lab**            | Module 3 / Project 04                    |
| **Project**        | Secure Banking MCP Gateway               |
| **Version**        | 1.0                                      |
| **Last Updated**   | December 21, 2026                        |
