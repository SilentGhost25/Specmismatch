"""Tests for Phase 7: security limits, path traversal, slug validation, and review notes."""
from __future__ import annotations

import pytest

from specmismatch.core import project_store as PS
from specmismatch.core import review as R
from specmismatch.core.security import MAX_PDF_SIZE_BYTES, resolve_inside, validate_upload_size


def test_validate_upload_size_limits():
    validate_upload_size(1024)
    validate_upload_size(MAX_PDF_SIZE_BYTES)
    with pytest.raises(ValueError):
        validate_upload_size(MAX_PDF_SIZE_BYTES + 1)
    with pytest.raises(ValueError):
        validate_upload_size(-1)


def test_resolve_inside_blocks_traversal(tmp_path):
    with pytest.raises(PermissionError):
        resolve_inside(tmp_path, "../escape.pdf")
    with pytest.raises(PermissionError):
        resolve_inside(tmp_path, "evil.exe")
    ok = resolve_inside(tmp_path, "sub/doc.pdf")
    assert ok.name == "doc.pdf"


def test_project_slug_validation(tmp_path):
    with pytest.raises(ValueError):
        PS.create_project(tmp_path, "Bad Slug", project_id="../bad")
    with pytest.raises(ValueError):
        PS.create_project(tmp_path, "Upper", project_id="UPPER_CASE")


def test_reopen_resolved_requires_note(tmp_path):
    rec = PS.create_project(tmp_path, "Note Guard")
    run_id, rdir = PS.new_run_for_project(tmp_path, rec.project_id)
    R.add_review_decision(
        rdir, "f-1", rec.project_id, run_id,
        reviewer="alice",
        state=R.ReviewState.RESOLVED,
        note="Fixed on Rev B",
    )
    with pytest.raises(ValueError):
        R.add_review_decision(
            rdir, "f-1", rec.project_id, run_id,
            reviewer="alice",
            state=R.ReviewState.UNDER_REVIEW,
            note="",
        )


def test_bearer_auth_when_api_key_set(monkeypatch):
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient
    from specmismatch.api.auth import require_auth

    auth_app = FastAPI(dependencies=[Depends(require_auth)])

    @auth_app.get("/api/health")
    def _health():
        return {"status": "healthy"}

    client = TestClient(auth_app)
    monkeypatch.setenv("SPECMISMATCH_API_KEY", "secret-test-key")

    # Missing header -> 401
    r1 = client.get("/api/health")
    assert r1.status_code == 401

    # Wrong key -> 401
    r2 = client.get("/api/health", headers={"Authorization": "Bearer wrong"})
    assert r2.status_code == 401

    # Valid key -> 200
    r3 = client.get("/api/health", headers={"Authorization": "Bearer secret-test-key"})
    assert r3.status_code == 200
