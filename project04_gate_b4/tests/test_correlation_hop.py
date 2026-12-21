"""The loopback MCP hop must keep the proxy correlation id on the bank call."""
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
import uvicorn

pytest.importorskip("mcp")

SEEN = {}
BANK_TOKEN = "bank.payload.signature"
CORRELATION = "12345678-1234-4234-9234-123456789abc"


class BankHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        SEEN["authorization"] = self.headers.get("Authorization")
        SEEN["correlation"] = self.headers.get("X-Correlation-ID")
        body = b'{"account_id":1001,"display_name":"Synthetic","currency":"USD","balance":"10.00"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Correlation-ID", self.headers.get("X-Correlation-ID", ""))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


def test_mcp_forwards_proxy_correlation_and_bank_token(monkeypatch):
    monkeypatch.setenv("BANK_READ_BASE_URL", "http://127.0.0.1:8765")
    bank = ThreadingHTTPServer(("127.0.0.1", 8765), BankHandler)
    bank_thread = threading.Thread(target=bank.serve_forever, daemon=True)
    bank_thread.start()
    from b3.serve_mcp_private import BindHopHeaders
    from gateway.server import mcp
    app = mcp.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True, host="127.0.0.1")
    app.add_middleware(BindHopHeaders)
    config = uvicorn.Config(app, host="127.0.0.1", port=8001, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 8
        while time.time() < deadline and not server.started:
            time.sleep(0.05)
        assert server.started
        response = httpx.post(
            "http://127.0.0.1:8001/mcp",
            headers={
                "content-type": "application/json",
                "accept": "application/json, text/event-stream",
                "mcp-protocol-version": "2025-06-18",
                "x-correlation-id": CORRELATION,
                "authorization": "Bearer " + BANK_TOKEN,
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                  "params": {"name": "get_account_summary", "arguments": {"account_id": 1001}}},
            timeout=8,
        )
        assert response.status_code == 200
        assert SEEN.get("correlation") == CORRELATION
        assert SEEN.get("authorization") == "Bearer " + BANK_TOKEN
    finally:
        server.should_exit = True
        bank.shutdown()
