# **Gate D4 architecture and claims boundary**

![D4 architecture and claims boundary. B3 and C4 evidence feeds D2, D1 and D3, then the D4 assessment. A reference matrix and an independent instructor review sit beside it.](diagrams/d4-claims-boundary.svg)

**Current working path:** D1, D2 and D3 offline synthetic code + D4 assessment generator. **Not implemented or deployed through this gate:** real B3/C4 source signing instrumentation, real IdP/OPA/MCP to incident connection, production immutable evidence archive, authenticated reviewer approvals, live checkpoint restart. Evidence categories are deliberately not promoted to compliance PASS. For full trust, bind source keys to deployed workloads, restrict key export, rotate and revoke, store log evidence in a controlled archive, anchor manifests independently, and have reviewers authenticate through an approved IAM/OIDC flow.
