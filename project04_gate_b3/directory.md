# **Project 04 — Gate B3 directory structure**

```text
project04_gate_b3/
  README.md                    Student runbook, deployment + cutover
  architecture.md              Trust boundaries and decisions
  directory.md                 This inventory
  Dockerfile.gateway           JWT proxy + localhost MCP runtime
  Dockerfile.bank              TLS-enabled private read adapter
  Dockerfile.opa               OPA Rego policy sidecar image
  requirements.txt             Python dependencies
  b2/                          From Gate B2: JWT, Pydantic policy, proxy
  b3/                          Service launch, TLS, negative smoke, positive smoke
  issuer/                      Classroom RS256 issuer used for the live B3 checks
  evidence/                    Redacted live proof
  gateway/                     From Gate A4: read-only MCP tools and API client
  bank_read/                   From Gate A4: SQL SELECT-only banking adapter
  contracts/                   Pydantic contracts and audit events
  policies/                    Rego policy and unit tests
  infra/
    b3.yaml                    CloudFormation add-on (26 AWS resources)
    a4.yaml                    Reference-only prior A4 stack template
  deployment/                  Reference-only A4 launch guards for regression tests
  scripts/
    create_lab_tls_secret.sh   Generate 7-day classroom CA and certs
    deploy_classroom_issuer.sh Create the classroom issuer, JWKS, token endpoint, and gateway/reviewer client secrets
    deploy.sh                  Guarded ECR build and CloudFormation deploy
    run_negative_smoke.sh      Private ECS TLS/401 test task
    retire_legacy_a4.sh        Guarded A4 legacy MCP retirement
    verify.sh                  Running count and bypass check
    cleanup.sh                 B3-only stack deletion
  tests/                       Inherited A4/B2 plus B3 security tests
```

Do not treat reference-only A4 files as deployed by the B3 stack.
