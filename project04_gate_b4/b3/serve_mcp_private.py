"""The underlying MCP server can only bind localhost in the proxy task."""
import logging
import os
from gateway.server import mcp

logging.basicConfig(level=logging.INFO, format="%(message)s")
if __name__ == "__main__":
    if os.getenv("B3_PRIVATE_ONLY") != "yes":
        raise SystemExit("B3_PRIVATE_ONLY=yes required")
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8001,
            stateless_http=True, json_response=True)
