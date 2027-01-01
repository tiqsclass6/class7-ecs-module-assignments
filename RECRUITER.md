# **Safe AI Agents for Banking Data: A Private, Audited, Read-Only Gateway on AWS**

## **A project guide for recruiters, engineers, and business leaders**

![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Project%2004-1F6FEB?style=for-the-badge)
![AWS ECS Fargate](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-read--only%20tools-5B4B8A?style=for-the-badge)
![OPA](https://img.shields.io/badge/OPA-default%20deny-7D9199?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Status](https://img.shields.io/badge/RESULT-16%20OF%2016%20GATES%20RECORDED-2EA44F?style=for-the-badge)

This page explains one project at three levels, so you can stop reading at the level you need.

| **If you are a...**              | **Read**                                                            | **Time**  |
| -------------------------------- | ------------------------------------------------------------------- | --------- |
| **Executive or business leader** | [**Executive Overview**](#executive-overview)                       | 3 minutes |
| **Hiring manager or engineer**   | [**Technical Overview**](#technical-overview)                       | 7 minutes |
| **Recruiter or talent partner**  | [**Use Case**](#use-case) and [**For Recruiters**](#for-recruiters) | 3 minutes |

---

## **Use Case**

**The situation.** Companies want AI agents to answer questions from business data, such as "what happened on this account last week?" In banking, the data is sensitive. An agent that can run its own database queries, or move money, is a risk no one will accept.

**The need.** Let an AI agent read a bank ledger through a narrow, controlled path. The agent should see only the accounts it is entitled to, should never touch the database directly, and should leave a tamper-evident record of everything it did. When something is denied, a person should review it.

**The question this project answers:**

> Can an AI agent read banking data through a private gateway that checks who it is, what it may see, and records everything, while being unable to change or delete anything?

**The answer: yes.** All 16 gates were built, tested, and recorded. The agent could read an account it was entitled to, and the same agent with a valid sign-in was refused for an account it was not entitled to.

---

## **Executive Overview**

### **Bottom line**

An AI agent can now read synthetic banking records without being able to move money, run its own queries, or reach the database. Every request passes two checks, identity and policy. Refusals open a case for human review, and every step leaves signed, tamper-evident evidence. The whole system was built as code, tested, run live on AWS, and then deleted, so nothing is left running or billing.

### **Why it matters**

- **AI adoption without new risk.** The agent gets useful visibility, but the system itself refuses any change.
- **Two locks, not one.** A valid sign-in is not enough. A separate policy engine decides which account the agent may see, and if it cannot answer, the answer is no.
- **Evidence an auditor can check.** Each decision is signed and chained, so any later edit would be detected.
- **Humans stay in the loop.** A denied request opens an incident case that pauses for a reviewer to approve or reject it.
- **Honest about limits.** The final report says evidence is not a compliance certificate and leaves the last sign-off to an independent reviewer.

### **Results**

| **Question**                                                    | **Answer**                                    |
| --------------------------------------------------------------- | --------------------------------------------- |
| Can the agent read an account it is entitled to?                | Yes                                           |
| Is the same agent refused for an account it is not entitled to? | Yes, even with a valid sign-in                |
| Can the agent move money or run its own queries?                | No, only two read-only tools exist            |
| Does a refusal open a case for human review?                    | Yes, and the case survives a restart          |
| Is every decision recorded in a form that shows tampering?      | Yes, signed and hash-chained                  |
| Is anything still running or billing?                           | No, everything was deleted and verified empty |

### **Risks and recommendations**

| **Risk**                                                                                                                                       | **Recommendation**                                                                                  |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| **Signing in is not permission.** A valid token still has to be checked against the account being requested.                                   | Keep identity and policy as separate checks, and make the policy fail closed when it cannot answer. |
| **Passing evidence checks is not a certification.** A clean hash chain proves the records were not edited, not that the controls are adequate. | Treat the final verdict as "external review required" until an independent reviewer signs off.      |
| **The reviewer in the lab was a classroom account.** It proves the workflow, not a real approver's identity.                                   | Connect a real identity provider and named reviewers before any production use.                     |
| **Cloud resources left behind keep costing money.** Secrets, images, and snapshots outlive the stacks that created them.                       | Delete in dependency order, then verify each service is empty, and use force-delete for secrets.    |

### **Cost**

While running, the lab cost about $0.25 per hour plus the workflow database. The stacks were run only for testing and screenshots, then deleted twice, and a final check found nothing left. Cleanup also removed about $7 per month of leftover storage and secret charges.

### **Limits of this result**

This is a training lab on synthetic data with a classroom identity issuer. It shows the design works. It was not tested with real customers, at production scale, or with a company's own identity provider.

---

## **Technical Overview**

### **Architecture**

![Project 04 network diagram. The operator starts one-off ECS tasks, client tasks call the private MCP gateway with a JWT, the gateway calls the bank adapter, and the adapter reads the private ledger RDS. Egress goes through a NAT gateway.](diagrams/network-diagram.svg)

The project is built in four tracks and 16 gates. Each gate adds one capability and records its own evidence.

| **Track**                  | **Gates** | **What it proves**                                                                              |
| -------------------------- | --------- | ----------------------------------------------------------------------------------------------- |
| **A. Private MCP gateway** | A1–A4     | Two read-only tools, a private bank adapter, correlated audit logs, and a private ECS deploy    |
| **B. Zero-trust identity** | B1–B4     | OAuth JWT checks, OPA default-deny policy, TLS between services, and adversarial tests          |
| **C. Agents and workflow** | C1–C4     | CrewAI specialists with strict contracts, LangGraph human review, and database checkpoints      |
| **D. Evidence**            | D1–D4     | Signed, hash-chained evidence, collection from CloudWatch, a live adversarial run, and a report |

```text
Agent / MCP client
  -> MCP gateway (two read-only tools, Pydantic-validated)
  -> JWT identity + OPA policy, fail closed
  -> private banking read adapter (SELECT-only database role)
  -> RDS PostgreSQL ledger

CrewAI specialists + LangGraph incident lifecycle
Signed, hash-chained evidence + capstone report
```

### **Security design**

1. **Private by default.** Only the load balancer and the token issuer are public. Gateway, adapter, and databases sit in private subnets, and each hop is limited by a security group.
2. **Identity is not authorization.** The gateway verifies an RS256 JWT, and OPA separately decides whether that user may see that account.
3. **The agent never holds database credentials.** Only the bank adapter reads the ledger, with a SELECT-only role and its own service token.
4. **Failure means no.** If OPA is unavailable, the request is denied and no bank call is made.
5. **Agents advise, workflows decide.** CrewAI specialists only produce a validated report. LangGraph owns the incident state and pauses for a human.

### **Technical Results**

| **Area**            | **Result**                                                                                         |
| ------------------- | -------------------------------------------------------------------------------------------------- |
| **Gates**           | 16 of 16 recorded, with 71 redacted screenshots and a completion record for each                   |
| **Automated tests** | Passed at every coded gate, for example 66 at B3, 89 at B4, and 71 at the D4 capstone              |
| **Live AWS runs**   | A4, B3, B4, C4, and D3 ran on ECS Fargate, with signed evidence collected from CloudWatch          |
| **Access control**  | Account 1001 was allowed and account 9999 was denied, with a valid token                           |
| **Durable review**  | A case paused for review, then resumed from a later ECS task by reading the saved checkpoint       |
| **Final verdict**   | `EXTERNAL_REVIEW_REQUIRED`, by design, because independent sign-off is not something code can give |

### **Engineering findings**

- **Authentication is not authorization.** The gateway can accept a token and still block the call.
- **Cleanup has an order.** Secrets scheduled for deletion keep their names reserved and blocked a rebuild, so the final teardown used force-delete.
- **Tools can reject defaults.** The first live model call failed because the default CrewAI client sends a parameter the model refuses, so the adapter disabled it.
- **Skipped review was caught.** The first live incident completed without review. The cause was found, a second run was recorded, and no records were rewritten.
- **Windows and Git Bash add friction.** Path rewriting and UTF-16 files broke scripts until they were handled explicitly.

**Stack:** AWS ECS Fargate · Amazon RDS PostgreSQL 16 · AWS CloudFormation · AWS Lambda · Amazon ECR · AWS Secrets Manager · Amazon CloudWatch · ECS Service Connect TLS · Model Context Protocol (MCP) · OAuth 2.0 and JWT (RS256) · Open Policy Agent (Rego) · CrewAI · LangGraph · Pydantic · FastAPI · Python 3.12 · Docker · Ed25519 signing

Full steps, evidence, and troubleshooting: [**README.md**](README.md) and [**project04_gate_d4/CAPSTONE_REPORT.md**](project04_gate_d4/CAPSTONE_REPORT.md).

---

## **For Recruiters**

### **What this project is, in plain language**

Think of a bank vault with a glass window and a very careful teller.

| **At the bank**                                                   | **In this project**                                                                       |
| ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| A visitor may look through the window, never reach into the vault | The AI agent can read account data, and cannot move money or run its own queries          |
| The teller checks your ID, then checks your account list          | The gateway checks who the agent is, then a policy engine checks which account it may see |
| If the teller is unsure, the answer is no                         | If the policy service cannot answer, the request is refused                               |
| Every request is written in a signed logbook                      | Every decision is recorded in a signed, tamper-evident chain                              |
| A refused request goes to a supervisor                            | A denial opens a case that waits for a person to approve or reject it                     |

I designed and built a secure way for an AI agent to read banking data on AWS. I wrote the infrastructure as code, deployed it live, tested it against attempts to break the rules, collected signed evidence, and then deleted everything and confirmed nothing was left billing.

### **What was proven**

- ✅ **Safe access:** an agent read only the accounts it was entitled to, through two read-only tools.
- ✅ **Two checks, one fail-closed policy:** identity and policy were enforced separately, and an unavailable policy service meant "no".
- ✅ **Human review that survives a restart:** a denied request paused for review and resumed from saved state on a later server task.
- ✅ **Tamper-evident evidence:** each decision was signed and hash-chained, collected from the cloud, and verified.
- ✅ **Clean finish:** all cloud resources were deleted, the deletion was verified, and cost returned to zero.

### **Skills this project shows**

| **Skill (common job-posting term)**             | **Where it shows up in this project**                                          |
| ----------------------------------------------- | ------------------------------------------------------------------------------ |
| **AI agent security and governance**            | Limited an AI agent to two read-only tools behind policy and audit             |
| **Model Context Protocol (MCP) and agentic AI** | Built the MCP gateway, CrewAI specialists, and a LangGraph review workflow     |
| **Zero Trust and least privilege**              | Private subnets, SELECT-only database role, default-deny policy, and TLS       |
| **Identity and Access Management (IAM), OAuth** | Verified signed JWTs and separated authentication from authorization           |
| **Policy as code (Open Policy Agent)**          | Wrote and tested per-account rules in Rego                                     |
| **AWS (ECS Fargate, RDS, Lambda, CloudWatch)**  | Deployed and operated a multi-service system in a private network              |
| **Infrastructure as Code (CloudFormation)**     | Built, rebuilt, and deleted the stacks from templates                          |
| **Python, Docker, and automated testing**       | Strict data contracts with Pydantic, containers, and tests at every coded gate |
| **Audit, evidence, and compliance thinking**    | Signed, hash-chained records, and a report that states what it does not prove  |
| **Cloud cost control and troubleshooting**      | Tore down on purpose, verified empty, and documented each failure and its fix  |

**Roles this work relates to:** Cloud Security Engineer, AI Platform Engineer, DevSecOps Engineer, Cloud Engineer, Identity and Access Management (IAM) Engineer, and Security Architect.

**Scope, stated plainly:** this is a training project on synthetic data with a classroom identity issuer. The last sign-off is left to an independent reviewer. It was not run at production scale.

---

## **About the Author**

| **Role**         | **Name**                                                                                                    |
| ---------------- | ----------------------------------------------------------------------------------------------------------- |
| **Author**       | T.I.Q.S.                                                                                                    |
| **Course**       | SEIR Foundations, Module 3                                                                                  |
| **Repository**   | [**tiqsclass6/class7-ecs-module-assignments**](https://github.com/tiqsclass6/class7-ecs-module-assignments) |
| **Last Updated** | December 21, 2026                                                                                           |
