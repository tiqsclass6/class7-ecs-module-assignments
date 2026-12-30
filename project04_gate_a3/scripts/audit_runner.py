"""Runner that starts Gate A3 components with audit logging (student addition, T.I.Q.S.).

`contracts.audit.configure()` enables the `seir.security.audit` logger. This runner
also quiets noisy third-party loggers and starts either component:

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
    from contracts.audit import configure
    configure()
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
