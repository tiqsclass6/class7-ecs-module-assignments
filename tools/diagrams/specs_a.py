from svgkit import Dia

def a1_components():
    d = Dia(1120, 760, "A1 logical component diagram",
            "How one read request flows from an MCP client to the private ledger. Identity and policy sit before the bank adapter.",
            legend=[("blue", False, "Request path"), ("green", False, "Allowed read"), ("amber", True, "Audit logs"), ("teal", True, "Credentials (scoped)")])
    A, B, C = 40, 440, 800
    row = lambda r: 108 + 112 * (r - 1)
    h = 66
    d.zone(24, row(3) - 30, 296, row(5) + 82 - row(3) + 44, "MCP gateway task", "blue", fill=.04)
    d.zone(424, row(4) - 30, 676, row(5) + 82 - row(4) + 44, "Private banking zone", "teal", fill=.04)
    d.node("USER", A, row(1), 260, h, "Authorized MCP client", "Classroom test harness", "actor")
    d.node("EDGE", A, row(2), 260, h, "Private access or HTTPS edge", "Authenticated entry point", "svc")
    d.node("MCP", A, row(3), 260, h + 14, "MCP Gateway (ECS)", "Streamable HTTP + FastMCP", "svc")
    d.node("VALID", A, row(4), 260, h, "Pydantic contracts", "Input and output validation", "policy")
    d.node("AUTH", A, row(5), 260, h + 8, "Identity and policy enforcement", "Gate A bootstrap, then Gate B OIDC + OPA", "policy")
    d.node("LOG", B, row(3), 260, h, "CloudWatch audit logs", "Structured, with trace IDs", "log")
    d.node("API", B, row(5), 260, h + 8, "Banking FastAPI (ECS)", "Protected read-only adapter", "svc")
    d.node("SM", C, row(2), 260, h, "Secrets Manager + task roles", "Scoped credentials", "secret")
    d.node("COBOL", C, row(4), 260, h, "GnuCOBOL calculation", "Binary called by the adapter", "svc")
    d.node("RDS", C, row(5), 260, h + 8, "Private RDS PostgreSQL", "Authoritative ledger", "data")
    d.edge("USER", "EDGE", "", step=1, s="b", d="t")
    d.edge("EDGE", "MCP", "", step=2, s="b", d="t")
    d.edge("MCP", "VALID", "", step=3, s="b", d="t")
    d.edge("VALID", "AUTH", "", step=4, s="b", d="t")
    d.edge("AUTH", "API", "allowed private read", kind="allow", step=5, s="r", d="l", lmax=120)
    d.edge("API", "RDS", "SELECT only", step=6, s="r", d="l", lmax=90)
    d.edge("API", "COBOL", "", step=7, s="t", d="l", sf=.85, via=None)
    d.edge("MCP", "LOG", "audit", kind="log", step=8, s="r", d="l", sf=.7, df=.7, lmax=70)
    d.edge("API", "LOG", "audit", kind="log", step=9, s="t", d="b", sf=.3, df=.3, lmax=70)
    d.edge("SM", "MCP", "scoped credentials", kind="secret", s="l", d="r", sf=.5, df=.2,
           via=[(370, row(2) + 33), (370, row(3) + 14)], lxy=(580, row(2) + 33), lmax=130)
    d.edge("SM", "API", "DB credentials only", kind="secret", s="r", d="b", sf=.5, df=.7,
           pts=[(C + 260, row(2) + 33), (1080, row(2) + 33), (1080, row(5) + 112), (B + 182, row(5) + 112), (B + 182, row(5) + h + 8)],
           lxy=(900, row(5) + 112), lmax=130)
    return d

def a1_sequence():
    W = 1100
    xs = [110, 290, 470, 650, 830, 1010]
    d = Dia(W, 1010, "A1 request sequence and enforcement",
            "Every call is validated and policy-checked before any bank read. A denial or error stops at the gateway with a sanitized result.",
            legend=[("blue", False, "Request / response"), ("red", False, "Deny path"), ("green", False, "Allow path"), ("amber", True, "Audit")])
    names = [("C", "Authenticated MCP client", "", "actor"), ("G", "MCP gateway", "", "svc"), ("P", "Auth / policy adapter", "", "policy"),
             ("B", "Private banking read API", "", "svc"), ("D", "RDS", "", "data"), ("L", "Audit log", "", "log")]
    for (id, t, s, k), x in zip(names, xs):
        d.node(id, x - 75, 84, 150, 52, t, s, k, tfs=12)
        d.lifeline(x, 136, 960)
    X = dict(zip("CGPBDL", xs))
    y = [168]
    def msg(a, b, label, kind="flow", step=None, dash=False, self_=False, lmax=150):
        yy = y[0]
        if self_:
            x = X[a]
            pts = [(x, yy), (x + 52, yy), (x + 52, yy + 24), (x, yy + 24)]
            d.edge(a, b, label, kind, step, pts=pts, lxy=(x + 62 + (len(label) * 5.7 + 36) / 2, yy + 12), dash=dash, lmax=400)
            y[0] += 54
        else:
            d.edge(a, b, label, kind, step, pts=[(X[a], yy), (X[b], yy)], lxy=((X[a] + X[b]) / 2, yy - 15), dash=dash, lmax=400)
            y[0] += 46
    msg("C", "G", "tools/call + structured arguments", step=1)
    msg("G", "G", "Validate Pydantic, bounds, tool allowlist", step=2, self_=True)
    msg("G", "P", "evaluate(actor, tool, resource, context)", step=3)
    y[0] += 14
    deny_top = y[0] - 22
    msg("P", "G", "DENY", "deny", 4, dash=True)
    msg("G", "C", "Sanitized unauthorized / denied result", "deny", 5, dash=True, lmax=200)
    msg("G", "L", "Audit denial + trace ID", "log", 6)
    deny_bot = y[0] - 14
    y[0] += 34
    allow_top = y[0] - 22
    msg("P", "G", "ALLOW + decision ID", "allow", 7, dash=True)
    msg("G", "B", "authenticated private GET + trace ID", "allow", 8)
    msg("B", "B", "Independently verify service + user entitlement", "allow", 9, self_=True)
    msg("B", "D", "Parameterized SELECT", "allow", 10)
    msg("D", "B", "Row(s)", "allow", 11, dash=True)
    msg("B", "G", "Validated JSON response", "allow", 12, dash=True)
    msg("G", "C", "MCP structured tool output", "allow", 13, dash=True)
    msg("G", "L", "Audit result + trace ID", "log", 14)
    allow_bot = y[0] - 14
    d.zone(34, deny_top, W - 68, deny_bot - deny_top, "alt: DENY or ERROR", "red", fill=.06)
    d.zone(34, allow_top, W - 68, allow_bot - allow_top, "else: ALLOW", "green", fill=.05)
    d.h = int(allow_bot + 64)
    for (x, y1, y2) in d.lines:
        pass
    d.lines = [(x, y1, allow_bot + 10) for (x, y1, y2) in d.lines]
    return d
