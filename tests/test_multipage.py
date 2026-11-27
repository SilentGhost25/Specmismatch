"""Tests for Phase 2: multi-page PDF metadata, deterministic SHA-256, and duplicate detection."""
from __future__ import annotations

from pathlib import Path

from specmismatch.core import doc_meta as DM
from specmismatch.core import project_store as PS


def _make_blank_pdf(path: Path, pages: int = 1) -> None:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument.new()
    for _ in range(pages):
        doc.new_page(595, 842)
    doc.save(str(path))
    doc.close()


def test_multipage_count_and_sha256_deterministic(tmp_path):
    pdf_path = tmp_path / "multi.pdf"
    _make_blank_pdf(pdf_path, pages=3)

    h1 = DM.sha256_file(pdf_path)
    h2 = DM.sha256_file(pdf_path)
    assert h1 == h2
    assert len(h1) == 64

    meta = DM.build_doc_meta(
        doc_id="multi.pdf",
        project_id="proj-1",
        run_id="run-1",
        file_path="projects/proj-1/runs/run-1/docs/multi.pdf",
        pdf_path=pdf_path,
    )
    assert meta.page_count == 3
    assert meta.file_hash == h1
    assert meta.is_duplicate_of is None


def test_duplicate_detection_across_runs(tmp_path):
    proj = PS.create_project(tmp_path, "Dup Test")
    run1, rdir1 = PS.new_run_for_project(tmp_path, proj.project_id, label="Run 1")
    pdf1 = rdir1 / "Drawing.pdf"
    _make_blank_pdf(pdf1, pages=2)
    meta1 = DM.build_doc_meta("Drawing.pdf", proj.project_id, run1, "Drawing.pdf", pdf1)

    PS.update_run(
        tmp_path,
        proj.project_id,
        run1,
        documents=[
            PS.DocumentVersionRecord(
                doc_id="Drawing.pdf",
                run_id=run1,
                upload_ts=1.0,
                file_hash=meta1.file_hash,
                file_size_bytes=meta1.file_size_bytes,
                page_count=meta1.page_count,
            )
        ],
    )

    known = DM.collect_project_hashes(proj.project_id, tmp_path)
    assert meta1.file_hash in known

    run2, rdir2 = PS.new_run_for_project(tmp_path, proj.project_id, label="Run 2")
    pdf2 = rdir2 / "Drawing_v2.pdf"
    pdf2.write_bytes(pdf1.read_bytes())
    meta2 = DM.build_doc_meta(
        "Drawing_v2.pdf", proj.project_id, run2, "Drawing_v2.pdf", pdf2, known_hashes=known
    )
    assert meta2.is_duplicate_of == meta1.file_hash
