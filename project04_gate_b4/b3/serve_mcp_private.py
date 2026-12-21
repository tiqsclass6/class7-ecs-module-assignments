"""The underlying MCP server can only bind localhost in the proxy task."""
import logging
import os

import uvicorn
from starlette.middleware.base import BaseHTTPMiddleware

from gateway.request_context import bind_request, reset_request
from gateway.server import mcp

logging.basicConfig(level=logging.INFO, format="%(message)s")


class BindHopHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        tokens = bind_request(request.headers.get("x-correlation-id"), request.headers.get("authorization"))
        try:
            return await call_next(request)
        finally:
            reset_request(tokens)


if __name__ == "__main__":
    if os.getenv("B3_PRIVATE_ONLY") != "yes":
        raise SystemExit("B3_PRIVATE_ONLY=yes required")
    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        host="127.0.0.1",
    )
    app.add_middleware(BindHopHeaders)
    uvicorn.run(app, host="127.0.0.1", port=8001, access_log=False, log_config=None)
