"""Persistent AI Provider Key Vault & Live Connection Testing Routes."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ...core.key_vault import get_effective_key, public_vault_status, save_vault
from ...llm.arbitrator import test_provider_connection

router = APIRouter(prefix="/api/providers", tags=["providers"])

DATA_DIR = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[4] / "data"))


class SaveProvidersRequest(BaseModel):
    provider: str | None = None
    air_gapped: bool | None = None
    api_keys: dict[str, str] | None = None
    models: dict[str, str] | None = None


class TestProviderRequest(BaseModel):
    provider: str
    api_key: str | None = None
    model: str | None = None


@router.get("/status")
async def get_providers_status() -> dict[str, Any]:
    """Return active provider, air-gapped state, models, and masked saved keys."""
    return public_vault_status(DATA_DIR)


@router.post("/save")
async def save_providers_config(req: SaveProvidersRequest) -> dict[str, Any]:
    """Persist provider keys, selected model, and air-gapped flag to local vault."""
    save_vault(
        DATA_DIR,
        provider=req.provider,
        air_gapped=req.air_gapped,
        api_keys=req.api_keys,
        models=req.models,
    )
    return public_vault_status(DATA_DIR)


@router.post("/test")
async def test_provider(req: TestProviderRequest) -> dict[str, Any]:
    """Send a live 10-token ping and discover active models for the chosen provider."""
    effective_key = get_effective_key(req.provider, req.api_key, DATA_DIR)
    return test_provider_connection(
        provider=req.provider,
        api_key=effective_key,
        model=req.model,
    )
