"""Serve the frontend and API together for browser tests.

Mirrors the Caddy setup: everything lives under /elearning. Each start uses a new
temporary database filled with the demo academy, so runs never affect each other.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
data = tempfile.TemporaryDirectory(prefix="step-e2e-", ignore_cleanup_errors=True)
os.environ.update(
    STEP_DB_PATH=str(Path(data.name) / "step.db"),
    STEP_DEV_MODE="true",
    STEP_JWT_SECRET="e2e-test-secret-not-for-production",
)
sys.path.insert(0, str(ROOT / "backend"))

import uvicorn
from fastapi.staticfiles import StaticFiles
from starlette.applications import Starlette
from starlette.routing import Mount

from server import app as api

api.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
site = Starlette(routes=[Mount("/elearning", app=api)])

if __name__ == "__main__":
    uvicorn.run(site, host="127.0.0.1", port=int(os.getenv("E2E_PORT", "8923")), log_level="warning")
