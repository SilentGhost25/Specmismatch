"""SpecMismatch integration connectors.

Third-party CDE (Common Data Environment) and project management integrations.
All connectors implement the ``CDEProvider`` interface from ``base.py``.

Available providers (Phase 6 stubs):
  - base.CDEProvider  — abstract base class
  - local.LocalExportProvider  — writes findings to local disk in IFC-compatible JSON

Production connectors (not included — require external credentials):
  - Autodesk Construction Cloud (ACC)
  - Procore
  - Aconex
  - BIM 360
"""
