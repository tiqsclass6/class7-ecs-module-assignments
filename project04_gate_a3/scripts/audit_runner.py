"""Runner that turns on Gate A3 audit logging (student addition, T.I.Q.S.).

The course code emits audit events with logging.getLogger("seir.security.audit").info(...),
but configures no logging, so Python's default WARNING level silently drops every event.
This runner configures that one logger and starts either component:

    python scripts/audit_runner.py bank      # private bank read adapter on 127.0.0.1:8765
    python scripts/audit_runner.py gateway   # MCP gateway over stdio

Audit events are written as one JSON object per line to stderr (stdout stays reserved for
the MCP stdio protocol) and, if AUDIT_LOG_FILE is set, appended to that file as well.
"""
from __future__ import annotations

import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def configure_audit() -> None:
    log = logging.getLogger("seir.security.audit")
    log.setLevel(logging.INFO)
    log.propagate = False
    fmt = logging.Formatter("%(message)s")  # the message is already a validated JSON event
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if os.getenv("AUDIT_LOG_FILE"):
        handlers.append(logging.FileHandler(os.environ["AUDIT_LOG_FILE"], encoding="utf-8"))
    for h in handlers:
        h.setFormatter(fmt)
        log.addHandler(h)
    # Keep third-party request logging (which can include URLs and query strings) out of stderr.
    for noisy in ("httpx", "httpcore", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in ("bank", "gateway"):
        sys.exit("usage: audit_runner.py bank|gateway")
    configure_audit()
    if sys.argv[1] == "bank":
        import uvicorn
        uvicorn.run("bank_read.app:app", host="127.0.0.1", port=8765, log_level="warning", access_log=False)
    else:
        from gateway.server import mcp
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
