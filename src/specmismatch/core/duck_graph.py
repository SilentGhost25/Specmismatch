"""In-memory DuckDB relational SQL index over multi-document construction packages.

Enables ultra-fast (<5ms) relational SQL constraint queries across hundreds of drawing sheets,
schedules, and budget takeoffs.
"""

from __future__ import annotations

from typing import Any

from .entities import normalize_beam_id
from .schemas import DocType, Fact, Finding, FindingType, Prop
from .units import to_mm


class DuckGraphEngine:
    """Relational SQL constraint index backed by an in-memory DuckDB database."""

    def __init__(self) -> None:
        try:
            import duckdb
            self.duckdb = duckdb
            self.conn = duckdb.connect(":memory:")
            self._init_schema()
        except ImportError:
            self.duckdb = None
            self.conn = None

    def _init_schema(self) -> None:
        if not self.conn:
            return
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS facts (
                project_id VARCHAR,
                doc_id VARCHAR,
                doc_type VARCHAR,
                page INTEGER,
                prop VARCHAR,
                component_id VARCHAR,
                raw_component_id VARCHAR,
                value DOUBLE,
                unit VARCHAR,
                value_mm DOUBLE,
                raw_text VARCHAR,
                ocr_confidence DOUBLE,
                bbox_x1 DOUBLE,
                bbox_y1 DOUBLE,
                bbox_x2 DOUBLE,
                bbox_y2 DOUBLE,
                extractor VARCHAR
            );

            CREATE TABLE IF NOT EXISTS budget_items (
                item_code VARCHAR,
                description VARCHAR,
                quantity DOUBLE,
                unit VARCHAR,
                unit_price DOUBLE,
                total_amount DOUBLE
            );
        """)

    def load_facts(self, facts: list[Fact]) -> None:
        if not self.conn:
            return

        self.conn.execute("DELETE FROM facts;")

        rows = []
        for f in facts:
            canon = normalize_beam_id(f.component_id) if f.component_id else None
            val_num = float(f.value) if isinstance(f.value, (int, float)) and not isinstance(f.value, bool) else None
            val_mm = None
            if val_num is not None and f.unit:
                try:
                    val_mm = to_mm(val_num, f.unit)
                except Exception:
                    val_mm = None

            box = f.provenance.bbox
            rows.append((
                f.project_id,
                f.provenance.doc_id,
                f.provenance.doc_type.value,
                f.provenance.page,
                f.prop.value,
                canon,
                f.component_id,
                val_num,
                f.unit,
                val_mm,
                f.raw_text,
                f.provenance.ocr_confidence,
                box.x1 if box else None,
                box.y1 if box else None,
                box.x2 if box else None,
                box.y2 if box else None,
                f.provenance.extractor,
            ))

        if rows:
            self.conn.executemany("""
                INSERT INTO facts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, rows)

    def query_conflicts(self, tol_mm: float = 0.5) -> list[dict[str, Any]]:
        """Query dimensional conflicts using relational SQL self-joins."""
        if not self.conn:
            return []

        query = f"""
            SELECT 
                a.component_id,
                a.prop,
                a.doc_id AS doc_a,
                a.value AS val_a,
                a.unit AS unit_a,
                a.value_mm AS mm_a,
                b.doc_id AS doc_b,
                b.value AS val_b,
                b.unit AS unit_b,
                b.value_mm AS mm_b,
                ABS(a.value_mm - b.value_mm) AS delta_mm
            FROM facts a
            JOIN facts b ON a.project_id = b.project_id 
                         AND a.component_id = b.component_id 
                         AND a.prop = b.prop 
                         AND a.doc_id < b.doc_id
            WHERE a.prop IN ('width', 'depth')
              AND a.value_mm IS NOT NULL 
              AND b.value_mm IS NOT NULL
              AND ABS(a.value_mm - b.value_mm) > {tol_mm}
            ORDER BY delta_mm DESC;
        """
        res = self.conn.execute(query).fetchall()
        cols = ["component_id", "prop", "doc_a", "val_a", "unit_a", "mm_a",
                "doc_b", "val_b", "unit_b", "mm_b", "delta_mm"]
        return [dict(zip(cols, row)) for row in res]

    def query_unresolved_references(self) -> list[dict[str, Any]]:
        """Query components appearing on drawings but missing in schedules (or vice versa)."""
        if not self.conn:
            return []

        query = """
            WITH components_by_type AS (
                SELECT DISTINCT component_id, doc_type 
                FROM facts 
                WHERE component_id IS NOT NULL
            ),
            drawings AS (
                SELECT component_id FROM components_by_type WHERE doc_type = 'drawing'
            ),
            schedules AS (
                SELECT component_id FROM components_by_type WHERE doc_type = 'schedule'
            )
            SELECT d.component_id, 'missing_in_schedule' AS reason
            FROM drawings d
            LEFT JOIN schedules s ON d.component_id = s.component_id
            WHERE s.component_id IS NULL
            UNION ALL
            SELECT s.component_id, 'missing_in_drawing' AS reason
            FROM schedules s
            LEFT JOIN drawings d ON s.component_id = d.component_id
            WHERE d.component_id IS NULL;
        """
        res = self.conn.execute(query).fetchall()
        return [{"component_id": r[0], "reason": r[1]} for r in res]

    def get_summary(self) -> dict[str, Any]:
        if not self.conn:
            return {"status": "duckdb_not_installed"}

        row = self.conn.execute("""
            SELECT 
                COUNT(*) AS total_facts,
                COUNT(DISTINCT doc_id) AS total_docs,
                COUNT(DISTINCT component_id) AS total_components
            FROM facts;
        """).fetchone()
        return {
            "total_facts": row[0] if row else 0,
            "total_docs": row[1] if row else 0,
            "total_components": row[2] if row else 0,
            "engine": "DuckDB-In-Memory-v1.0",
        }
