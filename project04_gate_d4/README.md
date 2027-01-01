# **SEIR Foundations — Project 04 / Gate D4**

---

## **Final capstone: evidence-based security assessment**

**Environment:** Synthetic banking lab only. **D4 is an educational assessment, not a certification or production security attestation.** This package includes the runnable D1–D3 evidence engine and adds a D4 matrix, report builder, instructor review rubric, interview talk track and final acceptance checklist.

### **Outcome**

Students deliver (1) a traceable incident report, (2) strict control-to-evidence matrix, (3) SHA-256 verified D3 synthetic chain, (4) evidence-quality and deployment-gap register, (5) final demo presentation script. Do **not** claim successful live AWS integration without independent operator observations and signer enrollment.

### **Run locally**

```bash
cd project04_gate_d4
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
# Tests read the tracked fixture evidence/d3-offline-report.json.
python -m capstone --report evidence_output/d3-offline-report.json \
  --matrix frameworks/control_matrix.json --output evidence_output/d4-my-assessment.json
```

The generator refuses to overwrite a previous file. `evidence_output/d4-assessment.json` is an included generated sample. The resulting assessment MUST say `SYNTHETIC_ONLY_NOT_LIVE_VERIFIED` absent externally submitted evidence. Inherited D3 offline test code does not invoke production services. Do not label modeled HTTP 403 or modeled ECS restart as live observations.

### **Optional independently collected evidence submission**

Collect approved and sanitized instructor-generated artifacts in `external_evidence/` (excluded from the ZIP). Build a JSON list `external_evidence/index.json` with objects such as:

```json
[{
  "control_id": "D4-02",
  "filename": "opa-deny-redacted.txt",
  "description": "Real CloudWatch OPA denial and gateway correlation record",
  "reviewer": "instructor",
  "reviewed_at": "2026-12-20T12:00:00Z",
  "verified_observation": true
}]
```

The tool recomputes the local artifact SHA-256; never supply a guessed hash. It refuses absolute paths and traversal. Run:

```bash
python -m capstone --external-artifact-index external_evidence/index.json \
  --external-root external_evidence --output evidence_output/d4-with-artifacts.json
```

Even when artifacts are present, the verdict remains `EXTERNAL_REVIEW_REQUIRED`. No JSON assertion can prove that reviewer identity was authenticated or cloud evidence was complete. Instructor checks are specified in `LIVE_ACCEPTANCE.md`.

### **Framework mapping**

See `frameworks/control_matrix.json` and `CONTROL_MATRIX.md`. Mappings are educational interpretations, **not** proof of conformity with an entire security framework. Explicit version: NIST CSF 2.0, NIST SP 800-53 Rev. 5, CIS Controls v8.1, and OWASP Top 10 for LLM Applications **2025**. OWASP's later revisions may renumber entries; preserve version alongside identifier.

Official references:

- [**NIST CSF 2.0**](https://www.nist.gov/cyberframework)
- [**NIST SP 800-53 Rev. 5**](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [**CIS Controls v8.1**](https://www.cisecurity.org/controls/v8-1)
- [**OWASP LLM Top 10 (2025)**](https://genai.owasp.org/llm-top-10/)

### **Submission**

Submit `d4-assessment.json`, relevant D3 manifest, test output, sanitized screenshots/logs if live, architecture diagram, `CAPSTONE_REPORT.md` completed, `LIVE_ACCEPTANCE.md` evidence checklist, a 5-minute demo with no credentials, and a clear written list of unverifiable claims.

### **Safety**

No transfers, production customer records, open Internet scanners, forged compliance assertions or identity-provider brute force. IAM logs and artifact hashes do not by themselves authenticate application sources. Do not put secrets in the ZIP.

---

## **Gate D4 completion record (T.I.Q.S., 2026-12-20)**

**Result: the synthetic capstone assessment was generated.** The copied package did not include `evidence_output/d3-offline-report.json`, which the D4 tests read. That offline report was generated first. Unit tests: 71 passed, 0 skipped. The assessment verdict is `SYNTHETIC_ONLY_NOT_LIVE_VERIFIED`. All 8 control rows remain `LIVE_EVIDENCE_MISSING`, and no row asserts compliance.

A later live run on 2026-12-20 passed the signed CloudWatch trace checker. [**`LIVE_ACCEPTANCE.md`**](LIVE_ACCEPTANCE.md) records the independent observations, and human review identity stays PENDING.

The saved [**`evidence/d4-assessment.json`**](evidence/d4-assessment.json) remains the earlier synthetic sample, verdict `SYNTHETIC_ONLY_NOT_LIVE_VERIFIED`. Sanitized student observations were then submitted under `external_evidence/`, and the capstone builder recomputed each SHA-256. The new assessment is [**`evidence/d4-with-artifacts.json`**](evidence/d4-with-artifacts.json). Its verdict is `EXTERNAL_REVIEW_REQUIRED`. All 8 control rows are `EXTERNAL_REVIEW_REQUIRED`, and every `compliance_assertion` stayed false. The reviewer field is the student record `T.I.Q.S.`, not an authenticated instructor principal. D4-06 keeps `verified_observation` false because authenticated reviewer proof is absent. This is not `LIVE_VERIFIED` and not a compliance certification. A later C4 integration run called the B3 gateway, verified the classroom reviewer subject, and did not regenerate that hashed assessment. The submitted D4-05 artifact still describes the assessed deterministic incident. D4-06 `verified_observation` stays false because instructor reviewer proof is absent. See [**`CAPSTONE_REPORT.md`**](CAPSTONE_REPORT.md), [**`LIVE_ACCEPTANCE.md`**](LIVE_ACCEPTANCE.md), [**`evidence/d4-external-proof.txt`**](evidence/d4-external-proof.txt), and [**`../project04_gate_c4/evidence/c4-integration-proof.txt`**](../project04_gate_c4/evidence/c4-integration-proof.txt).

Evidence: [**`evidence/d4-local-proof.txt`**](evidence/d4-local-proof.txt), [**`evidence/d3-offline-report.json`**](evidence/d3-offline-report.json), [**`evidence/d4-assessment.json`**](evidence/d4-assessment.json), [**`evidence/d4-with-artifacts.json`**](evidence/d4-with-artifacts.json), [**`evidence/d4-external-proof.txt`**](evidence/d4-external-proof.txt), and [**`../project04_gate_d3/evidence/d3-live-proof.txt`**](../project04_gate_d3/evidence/d3-live-proof.txt).

---

## **Screenshots**

These images come from local runs on the workstation. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. Unit tests: 71 passed**

![Unit tests: 71 passed](images/01-unit-tests.png)

### **2. Synthetic assessment**

![Synthetic assessment](images/02-synthetic-assessment.png)

### **3. External artifacts: review required**

![External artifacts: review required](images/03-external-artifacts-review-required.png)

### **4. Teardown verified: all four stacks deleted, no NAT gateway, and no secrets, ECR repositories, issuer Lambda or snapshot left (2026-12-31)**

![Teardown verified: all four stacks deleted, no NAT gateway, and no secrets, ECR repositories, issuer Lambda or snapshot left (2026-12-31)](images/04-teardown-verified-empty.png)

### **5. What the teardown left behind: 12 secrets, 6 ECR repositories, the issuer Lambda with its log group and IAM role, and the C4 snapshot, listed before the cleanup (2027-01-01)**

![What the teardown left behind: 12 secrets, 6 ECR repositories, the issuer Lambda with its log group and IAM role, and the C4 snapshot, listed before the cleanup (2027-01-01)](images/05-teardown-leftovers-listed.png)

The 2027-01-01 teardown ended with the same empty result as image 4: all four stacks deleted, no NAT gateway, and nothing under the four leftover headings.
