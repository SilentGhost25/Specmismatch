"""FastAPI application entrypoint for ConstructGraph Pro.

Run server:
    python -m uvicorn specmismatch.api.app:app --host 127.0.0.1 --port 8000 --reload
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from ..core.key_vault import hydrate_env
from .routes import audit, benchmark, canvas, project, providers

app = FastAPI(
    title="ConstructGraph Pro Engine",
    description="Multi-Document Relational Constraint & Commercial Blueprint Intelligence API",
    version="2.5.0",
)

# CORS configuration for the React frontend (Vite dev server)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(project.router)
app.include_router(audit.router)
app.include_router(canvas.router)
app.include_router(benchmark.router)
app.include_router(providers.router)

# Mount static run artifacts if data directory exists
DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[3] / "data"))
hydrate_env(DATA_DIR)
runs_dir = DATA_DIR / "runs"
if runs_dir.exists():
    app.mount("/static/runs", StaticFiles(directory=str(runs_dir)), name="runs")


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "platform": "ConstructGraph Pro",
        "version": "2.4.0",
        "engine": "FastAPI + DuckDB + Vector FastPath",
    }
