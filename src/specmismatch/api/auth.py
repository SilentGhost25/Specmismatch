"""Optional Bearer-token authentication for the SpecMismatch API.

Behaviour:
  - If the environment variable ``SPECMISMATCH_API_KEY`` is **not set**, auth is
    disabled and all endpoints are open (development mode).
  - If the variable **is set**, every request to ``/api/`` must carry a valid
    ``Authorization: Bearer <key>`` header.  Requests without the header or
    with a wrong key receive HTTP 401.

Usage (in route files)::

    from ..auth import require_auth
    @router.get("/protected")
    def protected_endpoint(auth: None = Depends(require_auth)):
        ...

Wiring in ``app.py`` (global dependency)::

    from .auth import require_auth
    app = FastAPI(dependencies=[Depends(require_auth)])
"""
from __future__ import annotations

import os
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer_scheme = HTTPBearer(auto_error=False)


def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> None:
    """FastAPI dependency — enforces Bearer token if SPECMISMATCH_API_KEY is set."""
    api_key = os.environ.get("SPECMISMATCH_API_KEY", "")
    if not api_key:
        # Auth disabled in dev mode — pass through
        return

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header. Use: Authorization: Bearer <key>",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Constant-time comparison to avoid timing attacks
    if not secrets.compare_digest(credentials.credentials, api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "Bearer"},
        )
