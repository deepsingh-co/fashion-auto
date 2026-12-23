"""RePlace local server entrypoint.

Run from the repo root (the start scripts do this for you):
    python -m uvicorn main:app --app-dir apps/server --host 127.0.0.1 --port 8000

Binds to 127.0.0.1 only — never expose this server to the public internet.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from server.api import create_app  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(name)s  %(message)s",
)

app = create_app()


if __name__ == "__main__":
    import uvicorn
    from server import config

    uvicorn.run("main:app", host=config.HOST, port=int(os.environ.get("REPLACE_PORT", "8000")), reload=False)
