from svgkit import Dia

def c1_deploy():
    d = Dia(1200, 760, "C1 logical deployment and communication",
            "Events enter a private ingress, a LangGraph worker owns the case, CrewAI only analyzes, and every read goes through MCP and OPA.",
            legend=[("blue", False, "Workflow"), ("green", False, "Approved read"), ("purple", False, "Specialist output (validated)"), ("amber", True, "Audit and evidence")])
    d.node("REV", 40, 110, 170, 72, "Authorized investigator", "Instructor or reviewer", "actor")
    d.node("EV", 40, 290, 170, 72, "Event source", "CloudWatch, findings, EventBridge", "actor")
    d.node("ENT", 280, 195, 170, 70, "Private incident ingress API", "Pydantic IncidentEvent", "svc")
    d.node("LG", 520, 170, 190, 120, "LangGraph workflow worker", "Owns the case state machine", "svc")
    d.node("CS", 525, 395, 150, 78, "Checkpoint DB", "Workflow only", "data")
    d.node("EVD", 300, 395, 150, 78, "S3 evidence archive", "Evidence references", "data")
    d.node("CREW", 930, 110, 220, 74, "CrewAI specialist crew", "Bounded analysis, no checkpoint writes", "policy")
    d.node("MCP", 930, 235, 220, 74, "Authenticated MCP gateway + OPA", "Scoped tools only", "policy")
    d.node("BANK", 930, 360, 220, 74, "Protected banking read API", "Read-only adapter", "svc")
    d.node("LED", 930, 480, 220, 78, "RDS financial ledger", "Never written by C1", "data")
    d.node("AUD", 40, 620, 1110, 62, "Structured audit logs (CloudWatch)", "Workflow and MCP decisions with trace and incident IDs", "log")
    d.edge("REV", "ENT", "", step=1, s="r", d="l", sf=.5, df=.2)
    d.edge("EV", "ENT", "", step=1, s="r", d="l", sf=.5, df=.8)
    d.edge("ENT", "LG", "", step=2, s="r", d="l", sf=.5, df=(230 - 170) / 120)
    d.edge("LG", "CREW", "bounded analysis input", step=3, pts=[(710, 194), (780, 194), (780, 136), (930, 136)], lxy=(855, 136), lmax=150)
    d.edge("CREW", "LG", "SpecialistReport (Pydantic)", kind="ctrl", step=7, pts=[(930, 173), (880, 173), (880, 262), (710, 262)], lxy=(795, 262), lmax=130)
    d.edge("CREW", "MCP", "scoped tools", step=4, s="b", d="t")
    d.edge("MCP", "BANK", "OPA-approved reads", kind="allow", step=5, s="b", d="t")
    d.edge("BANK", "LED", "", kind="allow", step=6, s="b", d="t")
    d.edge("LG", "CS", "thread_id = incident_id", step=8, s="b", d="t", sf=(600 - 520) / 190, df=.5, lmax=110)
    d.edge("LG", "EVD", "evidence references", step=9, s="l", d="t", sf=.93, df=.5, via=[(375, 282)], lxy=(450, 282), lmax=120)
    d.edge("LG", "REV", "human approval task", kind="ctrl", step=10, s="t", d="t", sf=.3, df=.5, via=[(577, 80), (125, 80)], lxy=(350, 80), lmax=150)
    d.edge("LG", "AUD", "", kind="log", step=11, s="b", d="t", sf=.93, df=(697 - 40) / 1110)
    d.edge("MCP", "AUD", "", kind="log", step=12, s="r", d="r", via=[(1180, 272), (1180, 651)])
    return d

def c1_state():
    d = Dia(1180, 830, "C1 incident state machine",
            "Happy path first, then each decision branch. Rejected, completed and failed are terminal. A retry always resumes through a controlled step.",
            slot=1.0,
            legend=[("blue", False, "Progress"), ("green", False, "Success"), ("red", False, "Rejected or failed"), ("amber", True, "Retry (transient failure)")])
    c = [80, 350, 620, 890]
    A, B, C, D = 120, 300, 480, 660
    w, h = 170, 58
    d.node("S", 24, A + 22, 14, 14, "", "", "gray", shape="dot")
    d.node("RECEIVED", c[0], A, w, h, "RECEIVED", "", "state", shape="pill")
    d.node("VALIDATED", c[1], A, w, h, "VALIDATED", "", "state", shape="pill")
    d.node("EVID", c[2], A, w, h, "EVIDENCE_COLLECTION", "", "state", shape="pill", tfs=11.5)
    d.node("ANALYSIS", c[3], A, w, h, "ANALYSIS", "", "state", shape="pill")
    d.node("RETRY", c[2], B, w, h, "RETRY_WAIT", "", "warn", shape="pill")
    d.node("POLICY", c[3], B, w, h, "POLICY_REVIEW", "", "policy", shape="pill")
    d.node("HUMAN", c[3], C, w, h, "HUMAN_REVIEW", "", "policy", shape="pill")
    d.node("FAILED", c[2], D, w, h, "FAILED", "terminal", "deny", shape="pill")
    d.node("REJECTED", c[1], D, w, h, "REJECTED", "terminal", "deny", shape="pill")
    d.node("DONE", c[3], D, w, h, "COMPLETED", "terminal", "ok", shape="pill")
    d.edge("S", "RECEIVED", "", step=1)
    d.edge("RECEIVED", "VALIDATED", "schema + identity OK", kind="allow", step=2, lmax=70)
    d.edge("VALIDATED", "EVID", "", step=3)
    d.edge("EVID", "ANALYSIS", "evidence gathered", step=4, lmax=70)
    d.edge("ANALYSIS", "POLICY", "specialist report validated", step=5, s="b", d="t", lmax=120)
    d.edge("POLICY", "HUMAN", "action requires approval", step=6, s="b", d="t", lmax=120)
    d.edge("HUMAN", "DONE", "approved report / closed", kind="allow", step=7, s="b", d="t", lmax=120)
    d.edge("POLICY", "DONE", "report-only case", kind="allow", step=8, s="r", d="r", via=[(1100, B + 29), (1100, D + 29)], lxy=(1100, B + 120), lmax=70)
    trunk = 860
    d.edge("POLICY", "REJECTED", "denied by policy", kind="deny", step=9, s="l", d="b",
           pts=[(c[3], B + 29), (trunk, B + 29), (trunk, D + 92), (c[1] + 85, D + 92), (c[1] + 85, D + h)], lxy=(trunk, B + 105), lmax=70)
    d.edge("HUMAN", "REJECTED", "denied / expired", kind="deny", step=10, s="l", d="b",
           pts=[(c[3], C + 29), (trunk, C + 29), (trunk, D + 92), (c[1] + 85, D + 92), (c[1] + 85, D + h)], lxy=(trunk, C + 105), lmax=70)
    d.edge("RECEIVED", "REJECTED", "invalid / unauthorized", kind="deny", step=11, s="b", d="l",
           pts=[(c[0] + 85, A + h), (c[0] + 85, D + 29), (c[1], D + 29)], lxy=(c[0] + 85, B + 100), lmax=100)
    d.edge("EVID", "RETRY", "transient failure", kind="log", step=12, s="b", d="t", sf=.15, df=.15, lmax=70)
    d.edge("RETRY", "EVID", "controlled resume", kind="log", step=13, s="t", d="b", sf=.85, df=.85, lmax=70)
    d.edge("ANALYSIS", "RETRY", "transient error", kind="log", step=14,
           pts=[(c[3], A + 49), (815, A + 49), (815, B + 15), (c[2] + w, B + 15)], lxy=(862, A + 80), lmax=84)
    d.edge("RETRY", "FAILED", "retry budget exhausted", kind="deny", step=15, s="b", d="t", lmax=84)
    return d

def c1_trust():
    d = Dia(1300, 700, "C1 trust boundaries",
            "The worker holds the workload identity. The specialist never writes checkpoints or the ledger, and MCP is the only road to the bank.",
            legend=[("blue", False, "Workflow"), ("green", False, "Authorized read"), ("purple", False, "Untrusted until validated")])
    xs = [40, 300, 560, 820, 1110]
    y1, y2, y3, w, h = 120, 330, 540, 150, 88
    d.node("CALL", xs[0], y1, w, h, "Authorized operator or event source", "", "actor")
    d.node("API", xs[1], y1, w, h, "Incident API", "", "svc")
    d.node("Q", xs[2], y1, w, h, "SQS queue", "Opaque incident reference", "svc")
    d.node("WRK", xs[3], y1, w, h, "Workflow worker", "Holds the workload identity", "svc")
    d.node("GR", xs[3], y2, w, h, "LangGraph transitions", "Sole checkpoint writer", "svc")
    d.node("CREW", xs[4], y2, w, h, "CrewAI specialists", "Output untrusted until validated", "policy")
    d.node("CKP", xs[3], y3, w, h, "Workflow PostgreSQL", "Checkpoints", "data")
    d.node("MCP", xs[2], y2, w, h, "B3 MCP gateway", "JWT and OPA", "policy")
    d.node("BANK", xs[1], y2, w, h, "Banking read adapter", "Separate credential", "svc")
    d.node("LED", xs[0], y2, w, h, "Lab 03 ledger", "PostgreSQL", "data")
    d.node("NOTE", xs[4], y1 - 10, 170, 118, "Boundary rules", "Specialists get no MCP, shell, database or cloud tools. A later live path may let the worker call MCP, never the specialist.", "gray", sfs=10.5)
    d.edge("CALL", "API", "authenticated IncidentEvent", step=1, lmax=96)
    d.edge("API", "Q", "tenant_id and incident_id inbox", step=2, lmax=96)
    d.edge("Q", "WRK", "", step=3)
    d.edge("WRK", "GR", "", step=4, s="b", d="t", sf=.6, df=.6)
    d.edge("GR", "CREW", "bounded analysis input", step=5, s="r", d="l", sf=.28, df=.28, lxy=(xs[3] + w + 50, y2 + 8), lmax=96)
    d.edge("CREW", "GR", "SpecialistReport only", kind="ctrl", step=6, s="l", d="r", sf=.75, df=.75, lxy=(xs[3] + w + 50, y2 + h - 6), lmax=96)
    d.edge("GR", "CKP", "thread_id equals incident_id", step=7, s="b", d="t", lmax=130)
    d.edge("WRK", "MCP", "workload identity, banking:read", step=8, s="b", d="t", sf=.15, df=.5, lmax=130)
    d.edge("MCP", "BANK", "OPA allow, separate bank credential", kind="allow", step=9, s="l", d="r", lmax=96)
    d.edge("BANK", "LED", "SELECT only", kind="allow", step=10, s="l", d="r", lmax=96)
    return d

def d1_pipeline():
    d = Dia(1180, 580, "D1 evidence pipeline",
            "Six simulated source types are validated, correlated, sanitized and hash-chained. D1 is offline and deterministic.",
            legend=[("blue", False, "Evidence flow"), ("purple", False, "Integrity step")])
    srcs = [("JWT decision", "Token validation"), ("OPA decision", "Policy allow or deny"), ("MCP tool result", "Gateway outcome"),
            ("CrewAI specialist report", "Validated analysis"), ("LangGraph transition", "Workflow state"), ("AWS platform event", "Control-plane signal")]
    y0, pitch, sh = 110, 58, 48
    top, ht = y0, 5 * pitch + sh
    for i, (t, s) in enumerate(srcs):
        d.node("S%d" % i, 40, y0 + i * pitch, 200, sh, t, s, "actor", tfs=12, sfs=10.5)
    d.node("IN", 300, top, 150, ht, "Pydantic strict intake", "Contract authority: no source can attest itself", "svc")
    for i in range(6):
        d.edge("S%d" % i, "IN", "", step=1, s="r", d="l", df=(i * pitch + sh / 2) / ht)
    my = top + ht / 2
    st = [("COR", "Correlate", "One incident and one correlation ID", "svc"), ("RED", "Sanitize", "Canonical JSON, sorted keys", "svc"),
          ("CH", "Hash chain", "SHA-256, linked by previous_sha256", "policy"), ("MAN", "Manifest", "Verify against an anchored digest", "policy")]
    xs = [510, 690, 870, 1040]
    prev = "IN"
    for i, ((id, t, s, k), x) in enumerate(zip(st, xs)):
        d.node(id, x, my - 52, 140, 104, t, s, k)
        d.edge(prev, id, "", step=2 + i, s="r", d="l")
        prev = id
    d.text(40, top + ht + 38, "Hash domain: sha256(canonical({sequence, event, previous_sha256}))", 12, "#8b949e", mono=True)
    d.text(40, top + ht + 60, "Local hashing cannot stop a full bundle replacement. Production needs an externally anchored digest.", 12, "#8b949e")
    d.h = top + ht + 118
    return d
