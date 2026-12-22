from svgkit import Dia

def a4_traffic():
    d = Dia(1260, 520, "A4 traffic and trust boundaries",
            "A one-off Fargate client reaches the private MCP gateway by Cloud Map DNS. Only the bank adapter can reach the database.",
            legend=[("blue", False, "Private traffic"), ("teal", True, "Secret injection (ECS execution role)"), ("amber", True, "CloudWatch Logs")])
    xs = [40, 300, 560, 820, 1080]
    y, h, w = 220, 88, 140
    d.zone(280, 176, 960, 176, "Private subnets (Lab 03 VPC)", "blue", fill=.035)
    d.node("ST", xs[0], y, w, h, "Student / instructor", "Starts the task with AWS IAM", "actor")
    d.node("SM", xs[1], y, w, h, "One-off Fargate MCP client", "SmokeSG", "svc")
    d.node("MCP", xs[2], y, w, h, "MCP gateway (Fargate)", "McpSG, port 8000", "svc")
    d.node("RD", xs[3], y, w, h, "Private banking FastAPI", "BankSG, port 8765", "svc")
    d.node("DB", xs[4], y, w, h, "Private PostgreSQL RDS", "DB SG, port 5432", "data")
    d.node("SEC", 690, 82, 200, 62, "Secrets Manager", "Injected at task start", "secret")
    d.node("LOGS", 690, 388, 200, 56, "CloudWatch Logs", "Structured audit records", "log")
    d.edge("ST", "SM", "starts via AWS IAM (RunTask)", step=1, lmax=108)
    d.edge("SM", "MCP", "private Cloud Map DNS, MCP HTTP", step=2, lmax=108)
    d.edge("MCP", "RD", "private HTTP, bootstrap token", step=3, lmax=108)
    d.edge("RD", "DB", "TLS to RDS, SELECT-only", kind="allow", step=4, lmax=108)
    d.edge("SEC", "MCP", "", kind="secret", s="b", d="t", sf=.2, df=.5)
    d.edge("SEC", "RD", "", kind="secret", s="b", d="t", sf=.8, df=.5)
    d.edge("MCP", "LOGS", "", kind="log", step=5, s="b", d="t", sf=.5, df=.2)
    d.edge("RD", "LOGS", "", kind="log", step=6, s="b", d="t", sf=.5, df=.8)
    return d

def b2_trust():
    d = Dia(1160, 800, "B2 logical trust-boundary view",
            "The gateway validates the token, asks OPA, and calls the bank with a new service identity. The client token never goes downstream.",
            legend=[("blue", False, "Request path"), ("green", False, "Allowed"), ("red", False, "Denied or error"), ("purple", False, "Policy decision"), ("amber", True, "Audit")])
    S, R, L = 360, 780, 40
    row = lambda r: 100 + 124 * (r - 1)
    d.zone(340, row(3) - 34, 340, 2 * 124 + 90 + 18, "Resource-server boundary", "blue", fill=.035)
    d.node("C", S, row(1), 300, 70, "Authorized MCP client", "Presents an access token", "actor")
    d.node("AS", R, row(1), 300, 70, "OIDC / OAuth authorization server", "Issues the access token", "policy")
    d.node("EDGE", S, row(2), 300, 70, "HTTPS MCP entry / private ingress", "Terminates the request", "svc")
    d.node("GW", S, row(3), 300, 90, "MCP gateway (OAuth resource server)", "Validates the token before any policy call", "svc")
    d.node("PDP", R, row(3), 300, 70, "OPA policy decision point (B2)", "Typed authorization input, default deny", "policy")
    d.node("BANK", S, row(4) + 16, 300, 70, "Banking read adapter", "Authenticates the workload, not the user token", "svc")
    d.node("RDS", S, row(5) + 16, 300, 70, "RDS PostgreSQL", "SELECT-only identity", "data")
    d.node("DENY", L, row(4) + 16, 230, 70, "Deny or error", "Sanitized result, no bank call", "deny")
    d.node("AUD", R, row(5) + 16, 300, 70, "CloudWatch / audit sink", "Gateway and adapter both write here", "log")
    d.edge("C", "AS", "Authorization Code + PKCE or service grant", step=1, s="r", d="l", lmax=100)
    d.edge("C", "EDGE", "Bearer token with MCP audience", step=2, s="b", d="t", lxy=(S + 150 + 100, row(1) + 70 + 27), lmax=170)
    d.edge("EDGE", "GW", "validate signature, issuer, audience, expiry, scopes", step=3, s="b", d="t", lxy=(S + 150 + 175, row(2) + 70 + 27), lmax=210)
    d.edge("GW", "PDP", "typed authorization input", step=4, s="r", d="l", sf=.3, df=27 / 70, lmax=100)
    d.edge("PDP", "GW", "allow or deny", kind="ctrl", step=5, s="l", d="r", sf=65 / 70, df=.72, lmax=100)
    d.edge("GW", "BANK", "ALLOW: new service identity, never the client token", kind="allow", step=6, s="b", d="t", lmax=190)
    d.edge("GW", "DENY", "DENY or error", kind="deny", step=7, s="l", d="t", sf=.5, df=.5, lmax=100)
    d.edge("BANK", "RDS", "SELECT only", kind="allow", step=8, s="b", d="t", lmax=100)
    d.edge("GW", "AUD", "", kind="log", step=9, s="r", d="t", sf=.95, df=.5, via=[(R + 150, row(3) + 85.5)])
    d.edge("BANK", "AUD", "", kind="log", step=10, s="r", d="l", sf=.5, df=.5, via=[(S + 300 + 60, row(4) + 51), (S + 300 + 60, row(5) + 51)])
    return d





def d3_design():
    d = Dia(1200, 820, "D3 controlled adversarial investigation",
            "One denied request travels the whole stack. Every stage emits a signed event, and D2 and D1 turn the events into a verified manifest.",
            legend=[("blue", False, "Request flow"), ("red", False, "Denied"), ("amber", True, "Signed evidence"), ("purple", False, "Specialist loop")])
    row = lambda r: 124 + 88 * (r - 1)
    h = 60
    A, Bx, Cx, Dx = 40, 490, 780, 1005
    d.node("T", A, row(1), 290, h, "Denied request (synthetic)", "ledger-observer asks for account 9999, entitled to 1001", "actor")
    d.node("B3", A, row(2), 290, h, "B3 JWT validation", "Token is valid", "svc")
    d.node("OPA", A, row(3), 290, h, "B3 OPA Rego account scope", "Account 9999 is outside the entitlement", "policy")
    d.node("MCP", A, row(4), 290, h, "MCP call blocked", "No downstream bank read", "deny")
    d.node("C4", A, row(5), 290, 2 * 88 + h, "C4 LangGraph case", "Checkpoints the denial and pauses for human review", "svc")
    d.node("CREW", Bx, row(5), 230, h, "C2 CrewAI specialists", "Or the deterministic option", "policy")
    d.node("PG", Bx, row(6), 230, h, "Separate C4 checkpoint RDS", "PostgresSaver", "data")
    d.node("REV", Bx, row(7), 230, h, "Authenticated reviewer", "Required in the target live integration", "warn")
    d.node("AWS", Cx, row(1), 170, h, "AWS ECS observation", "DescribeTasks", "svc")
    d.node("SIG", Cx, row(2), 170, row(5) + h - row(2), "Signed evidence emitters", "One Ed25519 key per source", "secret")
    d.node("CW", Dx, row(2), 165, h, "CloudWatch Logs", "Signed envelopes", "log")
    d.node("D2", Dx, row(4), 165, h + 20, "D2 collector", "IAM read + Ed25519 verification", "svc")
    d.node("D1", Dx, row(6), 165, h + 20, "D1 manifest", "Correlated SHA-256 chain", "policy")
    d.edge("T", "B3", "", step=1, s="b", d="t")
    d.edge("B3", "OPA", "", step=2, s="b", d="t")
    d.edge("OPA", "MCP", "deny", kind="deny", step=3, s="b", d="t")
    d.edge("MCP", "C4", "", kind="deny", step=4, s="b", d="t")
    fc = lambda dy: dy / (2 * 88 + h)
    d.edge("C4", "CREW", "bounded input", step=5, s="r", d="l", sf=fc(18), df=.3, lmax=70)
    d.edge("CREW", "C4", "report", kind="ctrl", step=6, s="l", d="r", sf=.7, df=fc(42), lmax=70)
    d.edge("C4", "PG", "checkpoints", step=7, s="r", d="l", sf=fc(88 + 30), df=.5, lmax=70)
    d.edge("C4", "REV", "review required", kind="deny", step=8, s="r", d="l", sf=fc(176 + 30), df=.5, lmax=90)
    sh = row(5) + h - row(2)
    d.edge("B3", "SIG", "", kind="log", step=9, s="r", d="l", sf=.5, df=(30) / sh)
    d.edge("OPA", "SIG", "", kind="log", step=9, s="r", d="l", sf=.5, df=(88 + 30) / sh)
    d.edge("MCP", "SIG", "", kind="log", step=9, s="r", d="l", sf=.5, df=(176 + 30) / sh)
    d.edge("CREW", "SIG", "", kind="log", step=9, s="r", d="l", sf=.5, df=(264 + 30) / sh)
    d.edge("C4", "SIG", "", kind="log", step=9, s="r", d="b", sf=fc(74), df=.5)
    d.edge("AWS", "SIG", "", kind="log", step=9, s="b", d="t")
    d.edge("SIG", "CW", "", kind="log", step=10, s="r", d="l", sf=30 / sh, df=.5)
    d.edge("CW", "D2", "IAM-authorized read", step=11, s="b", d="t", lmax=90)
    d.edge("D2", "D1", "verified, correlated", step=12, s="b", d="t", lmax=90)
    d.zone(24, row(1) - 34, 322, row(7) + h - row(1) + 52, "Request and decision path", "blue", fill=.03)
    d.zone(764, row(1) - 34, 426, row(7) + h - row(1) + 52, "Evidence path", "amber", fill=.03)
    return d

def d3_failure():
    d = Dia(1180, 760, "D3 failure behavior workflow",
            "Each fault is handled by failing closed or by recording what is missing. Nothing is invented to fill a gap.",
            slot=1.1, legend=[("amber", False, "Condition"), ("blue", False, "System response"), ("red", False, "Denied or failed"), ("green", False, "Contained")])
    rows = [("OPA unavailable", "The policy service cannot answer", "Fail closed", "No banking call is made", "DENIED", "deny"),
            ("Malformed event", "Fails strict validation", "Quarantine it", "No fabricated receipt", "QUARANTINED", "warn"),
            ("Missing signed emitter", "A source sends nothing", "Mark coverage incomplete", "Gap stays visible", "INCOMPLETE", "warn"),
            ("Restart checkpoint missing", "A new task finds no state", "Resume check fails", "Case cannot continue", "TEST FAIL", "deny"),
            ("Valid identity, no entitlement", "Token is fine, account is not", "OPA denies the account", "MCP refuses to forward", "DENIED", "deny"),
            ("Unauthenticated human reviewer", "Reviewer string is just text", "No approval binding", "Cannot assert production approval", "NOT BOUND", "warn"),
            ("Evidence contains secrets", "Raw value reached the emitter", "Redact before signing", "Regex is not standalone DLP", "REDACTED", "ok")]
    top, pitch, h = 124, 88, 66
    ht = 6 * pitch + h
    d.text(300, 104, "CONDITION", 11, "#d29922", weight="700")
    d.text(650, 104, "SYSTEM RESPONSE", 11, "#58a6ff", weight="700")
    d.text(980, 104, "RESULT", 11, "#8b949e", weight="700")
    d.node("RUN", 40, top, 190, ht, "Controlled investigation run", "Synthetic data in the approved instructor-owned VPC", "svc", icon="flask")
    for i, (c, cs, r, rs, o, ok) in enumerate(rows):
        y = top + i * pitch
        d.node("C%d" % i, 300, y, 280, h, c, cs, "warn", icon=['power', 'docx', 'signal', 'db', 'badge', 'person', 'key'][i])
        d.node("R%d" % i, 650, y, 250, h, r, rs, "svc", icon=['shield', 'package', 'alert', 'refresh', 'scale', 'link', 'eyeoff'][i])
        d.node("O%d" % i, 970, y, 180, h, o, "", ok, shape="pill", tfs=13, icon=['ban', 'lock', 'alert', 'xcircle', 'ban', 'alert', 'checkcircle'][i])
        d.edge("RUN", "C%d" % i, "", step=i + 1, s="r", d="l", sf=(i * pitch + h / 2) / ht, df=.5)
        d.edge("C%d" % i, "R%d" % i, "", step=i + 1, s="r", d="l")
        d.edge("R%d" % i, "O%d" % i, "", step=i + 1, s="r", d="l", kind={"deny": "deny", "warn": "log", "ok": "allow"}[ok])
    d.h = top + ht + 70
    return d

def d4_claims():
    d = Dia(1200, 560, "D4 architecture and claims boundary",
            "Evidence from D1 to D3 feeds a strict assessment. D4 never promotes evidence to a compliance pass, and the last step belongs to a human.",
            legend=[("blue", False, "Evidence flow"), ("purple", False, "Reference input"), ("amber", True, "External, independent step")])
    d.zone(290, 176, 886, 214, "Offline path: D1, D2 and D3 code plus the D4 generator", "green", fill=.03)
    d.node("B3", 40, 150, 200, 72, "B3 JWT / OPA / MCP", "Source signing is not instrumented in this gate", "svc")
    d.node("C4", 40, 290, 200, 72, "C4 CrewAI + LangGraph", "Live source wiring is not part of this gate", "svc")
    d.node("D2", 320, 200, 190, 140, "D2 collector", "IAM read and signed envelopes", "svc")
    d.node("D1", 570, 230, 170, 80, "D1 correlation", "SHA-256 chain", "svc")
    d.node("D3", 800, 230, 170, 80, "D3 adversarial evidence", "Deterministic scenario", "svc")
    d.node("D4", 1020, 230, 140, 80, "D4 Pydantic assessment", "", "policy")
    d.node("MAT", 960, 92, 200, 56, "Versioned reference matrix", "Eight illustrative controls", "policy")
    d.node("HUM", 940, 440, 220, 66, "Independent instructor review", "Sign-off is external", "warn")
    d.edge("B3", "D2", "", step=1, s="r", d="l", sf=.5, df=.25)
    d.edge("C4", "D2", "", step=1, s="r", d="l", sf=.5, df=.75)
    d.edge("D2", "D1", "", step=2)
    d.edge("D1", "D3", "", step=3)
    d.edge("D3", "D4", "", step=4)
    d.edge("MAT", "D4", "", kind="ctrl", step=5, s="b", d="t", sf=.85, df=.7)
    d.edge("HUM", "D4", "EXTERNAL_REVIEW_REQUIRED", kind="log", step=6, s="t", d="b", sf=.5, df=.5, lmax=200)
    d.text(40, 470, "Not implemented or deployed through this gate: real source signing instrumentation, a real IdP/OPA/MCP-to-incident connection,", 11.5, "#8b949e")
    d.text(40, 490, "a production immutable evidence archive, authenticated reviewer approvals, and live checkpoint restart.", 11.5, "#8b949e")
    return d
