"""Persistent local API key vault for ConstructGraph Pro.

Stores user-configured provider keys and active provider selection in
`data/.provider_vault.json` (git-ignored) so keys persist across browser
reloads, port changes, and backend restarts until explicitly changed.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

SUPPORTED_PROVIDERS = ("local", "groq", "nvidia", "gemini")

ENV_VAR_MAP = {
    "groq": "GROQ_API_KEY",
    "nvidia": "NVIDIA_API_KEY",
    "gemini": "GEMINI_API_KEY",
}

DEFAULT_MODELS = {
    "groq": "qwen/qwen3.8-27b",
    "nvidia": "meta/llama-3.2-11b-vision-instruct",
    "gemini": "gemini-2.5-flash",
}


def vault_path(data_dir: Path) -> Path:
    return data_dir / ".provider_vault.json"


def mask_key(key: str | None) -> str:
    if not key or len(key.strip()) < 8:
        return ""
    k = key.strip()
    return f"{k[:4]}••••{k[-4:]}"


def load_vault(data_dir: Path) -> dict[str, Any]:
    p = vault_path(data_dir)
    base: dict[str, Any] = {
        "provider": "local",
        "air_gapped": True,
        "models": dict(DEFAULT_MODELS),
        "api_keys": {},
    }
    if p.is_file():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if raw.get("provider") in SUPPORTED_PROVIDERS:
                    base["provider"] = raw["provider"]
                if isinstance(raw.get("air_gapped"), bool):
                    base["air_gapped"] = raw["air_gapped"]
                if isinstance(raw.get("models"), dict):
                    base["models"].update({k: str(v) for k, v in raw["models"].items() if v})
                if isinstance(raw.get("api_keys"), dict):
                    base["api_keys"] = {
                        k: str(v).strip()
                        for k, v in raw["api_keys"].items()
                        if k in ENV_VAR_MAP and isinstance(v, str) and v.strip()
                    }
        except Exception:
            pass

    # Merge any environment-provided keys if not overridden in vault
    for prov, env_name in ENV_VAR_MAP.items():
        if not base["api_keys"].get(prov) and os.environ.get(env_name):
            base["api_keys"][prov] = os.environ[env_name].strip()

    return base


def hydrate_env(data_dir: Path) -> dict[str, Any]:
    vault = load_vault(data_dir)
    for prov, env_name in ENV_VAR_MAP.items():
        val = vault["api_keys"].get(prov)
        if val:
            os.environ[env_name] = val
    return vault


def save_vault(
    data_dir: Path,
    provider: str | None = None,
    air_gapped: bool | None = None,
    api_keys: dict[str, str] | None = None,
    models: dict[str, str] | None = None,
) -> dict[str, Any]:
    vault = load_vault(data_dir)
    if provider in SUPPORTED_PROVIDERS:
        vault["provider"] = provider
    if air_gapped is not None:
        vault["air_gapped"] = bool(air_gapped)
    if isinstance(models, dict):
        for k, v in models.items():
            if k in DEFAULT_MODELS and isinstance(v, str) and v.strip():
                vault["models"][k] = v.strip()
    if isinstance(api_keys, dict):
        for k, v in api_keys.items():
            if k not in ENV_VAR_MAP:
                continue
            cleaned = (v or "").strip()
            # Ignore masked placeholders returned by UI if untouched
            if "••••" in cleaned:
                continue
            if cleaned:
                vault["api_keys"][k] = cleaned
                os.environ[ENV_VAR_MAP[k]] = cleaned
            elif k in vault["api_keys"] and v == "":
                del vault["api_keys"][k]
                os.environ.pop(ENV_VAR_MAP[k], None)

    p = vault_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(vault, indent=2), encoding="utf-8")
    return vault


def get_effective_key(provider: str, req_key: str | None, data_dir: Path) -> str | None:
    if req_key and req_key.strip() and "••••" not in req_key:
        return req_key.strip()
    vault = load_vault(data_dir)
    if vault["api_keys"].get(provider):
        return vault["api_keys"][provider]
    env_name = ENV_VAR_MAP.get(provider)
    return os.environ.get(env_name) if env_name else None


def public_vault_status(data_dir: Path) -> dict[str, Any]:
    vault = load_vault(data_dir)
    return {
        "provider": vault["provider"],
        "air_gapped": vault["air_gapped"],
        "models": vault["models"],
        "has_key": {k: bool(vault["api_keys"].get(k)) for k in ENV_VAR_MAP},
        "masked_keys": {k: mask_key(vault["api_keys"].get(k)) for k in ENV_VAR_MAP},
    }
