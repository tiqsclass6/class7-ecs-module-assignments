# **Gate D4 directory**

```text
project04_gate_d4/
├── adversarial/                                   # inherited D3 deterministic scenario
│   ├── __init__.py
│   ├── acceptance.py
│   ├── cli.py
│   └── scenario.py
├── architecture.md
├── capstone/                                      # D4 assessment generator
│   ├── __init__.py
│   ├── __main__.py                                # report CLI
│   └── assessment.py                              # strict Pydantic report and artifact ingestion
├── CAPSTONE_REPORT.md
├── collectors/                                    # inherited bounded D2 CloudWatch collectors
│   ├── __init__.py
│   ├── cli.py
│   ├── cloudwatch.py
│   └── ingest.py
├── CONTROL_MATRIX.md
├── diagrams/                                      # animated dark-mode infographics
│   └── d4-claims-boundary.svg
├── directory.md
├── evidence/                                      # inherited D1 pipeline and D2 signing verification, plus the student proof files
│   ├── __init__.py
│   ├── cli.py
│   ├── contracts.py
│   ├── d3-offline-report.json                     # student: signed SYNTHETIC example
│   ├── d4-assessment.json                         # student: synthetic-only assessment
│   ├── d4-external-proof.txt                      # student: external artifact run
│   ├── d4-local-proof.txt                         # student: local proof run
│   ├── d4-with-artifacts.json                     # student: assessment with the external artifacts
│   ├── pipeline.py
│   └── provenance.py
├── evidence_output/                               # generated, gitignored outputs
│   ├── d3-offline-report.json                     # signed SYNTHETIC example
│   ├── d4-assessment.json                         # GENERATED SYNTHETIC-ONLY assessment
│   └── d4-with-artifacts.json                     # generated assessment with artifacts
├── external_evidence/                             # sanitized submission used for EXTERNAL_REVIEW_REQUIRED
│   ├── d4-01-identity.txt
│   ├── d4-02-account-scope.txt
│   ├── d4-03-tool-scope.txt
│   ├── d4-04-signed-trace.txt
│   ├── d4-05-specialist.txt
│   ├── d4-06-checkpoint.txt
│   ├── d4-07-isolation.txt
│   ├── d4-08-ledger.txt
│   └── index.json
├── fixtures/                                      # synthetic request, no customer data
│   ├── d3-request.json
│   └── synthetic_trace.jsonl
├── frameworks/                                    # versioned reference matrix
│   └── control_matrix.json                        # eight illustrative control-to-evidence mappings
├── images/                                        # redacted screenshots
│   ├── 01-unit-tests.png
│   ├── 02-synthetic-assessment.png
│   └── 03-external-artifacts-review-required.png
├── INTERVIEW_DEMO.md
├── LIVE_ACCEPTANCE.md
├── README.md
├── requirements.txt
├── scripts/                                       # D1-D3 helper scripts
│   └── check_live_evidence.py
└── tests/                                         # inherited D1-D3 and D4 assessment tests
    ├── test_acceptance.py
    ├── test_d1_pipeline.py
    ├── test_d2.py
    ├── test_d3.py
    └── test_d4_assessment.py
```
