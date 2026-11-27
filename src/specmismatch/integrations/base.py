"""Abstract base class for CDE (Common Data Environment) integration providers.

All connectors must implement this interface so the core pipeline remains
independent of any specific third-party platform.

Design principles:
  - Connectors are PULL and PUSH only — they never modify ingested documents.
  - All returned data is a plain dict; no Pydantic models cross this boundary.
  - Implementations must handle authentication and rate-limiting internally.
  - Any provider that cannot connect must raise ``CDEConnectionError``.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class CDEConnectionError(RuntimeError):
    """Raised when a CDE provider cannot establish a connection."""


class CDEProvider(ABC):
    """Abstract CDE integration provider."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable name, e.g. 'Autodesk ACC'."""

    @abstractmethod
    def push_finding(self, finding: dict[str, Any]) -> dict[str, Any]:
        """Push a finding to the external system.

        Args:
            finding: Serialised ``Finding`` dict (from ``Finding.model_dump()``).

        Returns:
            Response dict from the external system, including at minimum
            ``{"external_id": str, "status": str}``.

        Raises:
            CDEConnectionError: If the push fails.
        """

    @abstractmethod
    def pull_documents(self, project_ref: str) -> list[dict[str, Any]]:
        """Pull document metadata from the external system.

        Args:
            project_ref: External project identifier (platform-specific).

        Returns:
            List of document dicts, each including at minimum
            ``{"document_id": str, "filename": str, "version": str}``.

        Raises:
            CDEConnectionError: If the pull fails.
        """

    def health_check(self) -> dict[str, Any]:
        """Optional health check — override to verify credentials/connectivity."""
        return {"provider": self.provider_name, "status": "not_implemented"}
