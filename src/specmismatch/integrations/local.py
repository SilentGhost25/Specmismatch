"""Local disk export provider — writes findings to a CDE-compatible JSON file.

This is the default "integration" used in zero-cost, local deployments.
It mimics the push/pull contract of real CDE providers so application code
doesn't need to know which backend is active.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .base import CDEProvider


class LocalExportProvider(CDEProvider):
    """Writes findings to a local directory as IFC-style JSON records."""

    def __init__(self, export_dir: str | Path) -> None:
        self._export_dir = Path(export_dir)
        self._export_dir.mkdir(parents=True, exist_ok=True)

    @property
    def provider_name(self) -> str:
        return "LocalExportProvider"

    def push_finding(self, finding: dict[str, Any]) -> dict[str, Any]:
        """Write a finding JSON record to the export directory.

        Returns a minimal response with the local file path as external_id.
        """
        finding_id = finding.get("id") or finding.get("finding_id", "unknown")
        filename = f"finding_{finding_id}.json"
        out_path = self._export_dir / filename

        envelope = {
            "schema_version": "1.0",
            "exported_at": datetime.now(tz=timezone.utc).isoformat(),
            "source": "SpecMismatch",
            "finding": finding,
        }
        with out_path.open("w", encoding="utf-8") as fh:
            json.dump(envelope, fh, indent=2)

        return {
            "external_id": str(out_path),
            "status": "exported",
            "provider": self.provider_name,
        }

    def pull_documents(self, project_ref: str) -> list[dict[str, Any]]:
        """Scan the export directory for previously exported finding records.

        ``project_ref`` is interpreted as a path glob prefix.
        """
        results: list[dict[str, Any]] = []
        for p in sorted(self._export_dir.glob(f"{project_ref}*.json")):
            try:
                with p.open(encoding="utf-8") as fh:
                    data = json.load(fh)
                results.append(
                    {
                        "document_id": p.stem,
                        "filename": p.name,
                        "version": data.get("schema_version", "1.0"),
                        "exported_at": data.get("exported_at"),
                    }
                )
            except (json.JSONDecodeError, OSError):
                continue
        return results

    def health_check(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "status": "ok",
            "export_dir": str(self._export_dir),
            "writable": self._export_dir.exists() and self._export_dir.is_dir(),
        }
