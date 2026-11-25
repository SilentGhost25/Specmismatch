"""ConstructGraph Pro Compatibility ASGI Entrypoint.

Exposes the canonical FastAPI application instance for Uvicorn or ASGI runners
expecting specmismatch.api.main:app.
"""

from .app import app

__all__ = ["app"]
