"""FastAPI application entrypoint for ConstructGraph Pro.

Run server:
    python -m uvicorn specmismatch.api.app:app --host 127.0.0.1 --port 8000 --reload
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from ..core.key_vault import hydrate_env
from .auth import require_auth
from .routes import audit, benchmark, building_3d, canvas, graph, project, projects, providers, reviews, rfi

app = FastAPI(
    title="ConstructGraph Pro Engine",
    description="Multi-Document Relational Constraint & Commercial Blueprint Intelligence API",
    version="2.5.0",
    dependencies=[Depends(require_auth)],
)

# CORS configuration for the React frontend (supports dynamic local ports for Vite dev & preview)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(project.router)
app.include_router(projects.router)   # Named project workspaces (Phase 1)
app.include_router(reviews.router)    # Finding review workflow (Phase 1)
app.include_router(graph.router)      # Building intelligence graph & impact (Phase 5)
app.include_router(rfi.router)        # RFI workflow & revision timeline (Phase 6)
app.include_router(building_3d.router) # 2D-to-3D Building Intelligence & Substitution Simulator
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
        "version": "2.5.0",
        "engine": "FastAPI + DuckDB + Vector FastPath",
    }


# Mount modern frontend production UI if dist directory exists
FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend_ui")

