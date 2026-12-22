# **Gate B2 directory**

```text
project04_gate_b2/
├──  b2/
│    ├── contracts.py              Strict principal / tool request / policy models
│    ├── identity.py               RS256 JWT access token verifier with fixed JWKS origin
│    ├── policy.py                 OPA remote policy adapter (fail closed)
│    ├── proxy.py                  Authenticated MCP HTTP proxy (loopback upstream)
│    └── serve.py                  Loopback-only local entrypoint
├──  evidence/
│    └── b2-live-proof.txt         Unit, policy, loopback, and follow-up proof transcript
├──  policies/
│    ├── banking.rego              Policy code (allowlist, scopes, roles, accounts)
│    └── banking_test.rego         OPA unit tests
├──  scripts/
│    ├── b2_bank_spy.py            Records bank path and header presence only
│    ├── b2_live_demo.py           Loopback acceptance checks against proxy, OPA, and bank
│    ├── b2_local_issuer.py        Disposable HTTPS JWKS issuer for the loopback proof
│    ├── b2_proxy_launch.py        Starts the loopback B2 proxy with audit logging
│    └── start_private_mcp.py      Local MCP upstream bound to 127.0.0.1
├──  tests/
│    └── test_b2.py                JWT, account-scope, policy-outage and proxy tests
├──  architecture_b1_reference.md  Previous B1 design
├──  directory.md                  This file itself
├──  README.md                     Student guide and limits
└──  requirements.txt              JWT, Pydantic, HTTP and test dependencies
```
