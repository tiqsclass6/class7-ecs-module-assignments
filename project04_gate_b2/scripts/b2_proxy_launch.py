"""Launch the B2 proxy with audit logging enabled for the loopback proof."""
import logging
import uvicorn
from b2.serve import make_app

logging.basicConfig(level=logging.INFO, format="%(message)s")
uvicorn.run(make_app(), host="127.0.0.1", port=8000, access_log=False)
