# **Gate D2 directory map**

```text
project04_gate_d2/
├── collectors/
│   ├── cli.py                         D2 offline/CloudWatch read-only CLI
│   ├── cloudwatch.py                  Bounded IAM-authenticated read
│   └── ingest.py                      Strict signed-event intake/quarantine
├── evidence/
│   ├── contracts.py                   D1 strict events and chain manifest
│   ├── pipeline.py                    D1 correlation, redaction and chain
│   ├── cli.py                         D1 verifier/build CLI
│   └── provenance.py                  D2 Ed25519 envelope/trust receipts
├── evidence_output/
│   └── d2-synthetic-collection.json   Generated explicitly synthetic sample
├── fixtures/
│   └── synthetic_trace.jsonl          Synthetic unsigned D1 fixture
├── scripts/
│   ├── build_synthetic_evidence.py    Six-layer signed synthetic example
│   └── make_demo.py                   Ephemeral public-key/demo signer
└── tests/
│   ├── test_d1_pipeline.py            D1 regression tests
│   └── test_d2.py                     Source authentication/adversarial tests
├── architecture.md                   Trust boundaries and threat model
├── directory.md                      This file
├── README.md                         Student runbook and acceptance criteria
└── requirements.txt                  Python dependencies

```

No private signing keys are packaged. No AWS resources are modified by these files unless you explicitly run the AWS read-only collector with valid configured credentials.

Student additions: `evidence/d2-local-proof.txt`, `evidence/d2-synthetic-collection.json`, `evidence/d2-demo-jwt.json`, and `evidence/d2-demo-tampered.json`.
