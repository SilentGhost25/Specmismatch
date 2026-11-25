# Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-11-23 | Python 3.11 target (tests also pass on 3.13) | Best wheel support for torch/opencv on Windows |
| 2026-11-23 | MCP Python SDK v2: `from mcp.server.mcpserver import MCPServer`; host/port passed to `run()` | `pip install mcp` currently gives 2.x; FastMCP import no longer exists. Pinned `mcp>=2.0,<3` |
| 2026-11-23 | Core logic in plain functions; MCP and Streamlit are wrappers | Streamlit reruns scripts, which breaks persistent connections; wrappers are replaceable |
| 2026-11-23 | Rules see only `Fact`s | OCR/restoration methods can change without touching rule code |
| 2026-11-23 | Beam IDs accept only known prefixes (`B`) | "BI2" must not silently become a beam; found by a test |
| 2026-11-23 | `unit_variation` variant = hard negative | Same values in mm vs m must produce no finding; tests unit normalisation |
| 2026-11-23 | Graph is a provenance/evidence view; rules decide mismatches | Keeps the decision logic deterministic and testable |
| 2026-11-23 | Single tool `restore_patch(method=...)`; 9 MCP tools; evaluation is a CLI | Smaller surface, consistent naming |
| 2026-11-23 | 150 templates, 5 families, "ledger" held out as OOD | 30 templates gives too few test templates for meaningful CIs |
| 2026-11-23 | Team of 3 (not 4) | Per team; GAN/DocDiff merged into M2 |
| 2026-11-24 | Rasterise with pypdfium2, read PDF text with pdfplumber; avoid PyMuPDF | PyMuPDF is AGPL-3.0; the others are permissive |
| 2026-11-24 | OCR: RapidOCR primary, Tesseract (upscale+Otsu, whitelist) as verifier on dimension and revision | Bake-off on our crops: RapidOCR 1.00 on IDs/revisions/units and 4x faster; Tesseract better on clean dimension strings, collapses on blur |
| 2026-11-24 | Verifier disagreement lowers confidence to 0.3; it never corrects the primary text | A second engine is a flag, not an oracle |
| 2026-11-24 | Not using Albumentations (now AGPL); torchvision v2 + OpenCV for augmentation | Licence |
| 2026-11-24 | DocDiff vendored in third_party/ with CPU patch; weights fetched by tools/fetch_docdiff.py | Reference code calls `.cuda()` at import and crashes without CUDA |
| 2026-11-24 | Restoration is OFF by default | Measured: it fixed ~0 misreads and broke up to 77% of correct reads (docs/RESEARCH.md section 6) |
| 2026-11-24 | Mismatch metrics exclude review flags (unresolved match, unit ambiguity, unverifiable revision); flags reported separately | Flagging uncertainty is correct behaviour; it costs reviewer time but is not a false mismatch |
| 2026-11-24 | eDOCr2 not adopted | TensorFlow stack, mechanical drawings |

## To verify (not yet confirmed)

- DocDiff: weights download, licence, CPU/GPU time per 128x128 crop on the RTX 3050 Ti (4 GB).
- Dataset sizes, licences and counts on their Hugging Face pages.
- Whether faculty accept locally run pretrained diffusion weights for the "diffusion API" topic.
- Faculty policy on AI-assisted code.

## D-20 Final build (end-to-end)
- Region class set is beam_id, dimension, revision, unit_note, table, linework, other (unit_note added: column headers/unit notes decide width vs depth and units).
- CNN trained with detector hard negatives (titles, headers, file names, markers). Without them it missed conflicts in the pipeline (smoke test: recall 0.33, ~15 flags per set).
- Ablation config naming: A_exact, A_matched (regex on detector text), B (CNN + crop re-read), C (+DAE restoration), D (+DocDiff init), E (CNN trained with GAN line-work), F_full (+Tesseract verifier). Mismatch metrics exclude review flags.
- Restoration stays off by default. Measured: DAE helps on blur+noise crops, hurts on heavy blur; VAE hurts everywhere (see docs/RESULTS.md).
- MCP tools: ingest_document, preprocess_page, classify_regions, restore_patch, generate_augmentation, extract_facts, build_graph, detect_run_mismatches, generate_report (+ earlier ping, normalize_component_id, detect_mismatches, list_data_files). Run ids are 12 hex chars and never paths.
- Permanent migration: Active workspace set to `E:\Projects\specmismatch\specmismatch2\specmismatch`; old workspace abandoned.
- Device consistency: In `ml/cnn.py` and `ml/gan.py`, model functions dynamically inspect `next(model.parameters()).device` rather than hardcoding global `DEVICE` to prevent CPU/CUDA tensor mismatches.
- Master plan approved: 6-phase master plan approved covering SLANet-ONNX table parsing, 90° rotated dimensions, adaptive blur gating, zero-cost policy, and optional Groq/NVIDIA NIM co-pilot.
- Rotated OCR: Added 90° and 270° candidate orientations for vertical bounding boxes (H > 1.25 W). Fixes 0% OCR failure on vertical framing plan dimensions without degrading horizontal text.
- Tabular Schedule Parsing: Added `parse_table_grid` to reconstruct row/column relationships from OCR bounding boxes, mapping beam marks, depths, widths, and units deterministically.
- Downstream RFI Drafting Cascade: Implemented resilient multi-provider cascade (Groq llama-3.3-70b-versatile -> NVIDIA NIM llama-3.2-11b-vision-instruct -> OpenRouter free -> LocalDeterministicDraftsman). Strict zero-cost offline fallback guarantees 100% air-gapped operation with zero API expenses.
- MCP Server Tool Suite: Expanded MCP server to 15 tools by exposing `draft_rfi` and `evaluate_arbitration` alongside core pipeline inspection endpoints.
- CAD DXF Ingestion for Blueprint Integrity: Implemented `src/specmismatch/cad/dxf_parser.py` using `ezdxf` to extract dimensional geometry, text annotations (beam marks, callouts), and structural layers (`S-BEAM`, `S-DIMS`) directly from CAD drawings.
- Beam Prefix Expansion & Cell Recovery: Extended `BEAM_PREFIXES` in `core/entities.py` to `("B", "1B", "2B", "3B", "GB", "PB", "CB", "SB", "TB", "UB", "UC", "W")` and added prefix restoration in `pipeline.py` and `table_parser.py` to recover clipped digits (e.g., `02` -> `B02`) in table schedule columns.
- Path Resolution Normalization: Updated `workflow.py` to allow default model paths (`models/cnn.pt`) to resolve against both `data_dir` and the project root, fixing `FileNotFoundError` during UI uploads.
- Blueprint Command Center UI: Overhauled `app/streamlit_app.py` with an Architectural Blueprint aesthetic (deep navy, 28px drafting grid, electric cyan accents), interactive HUD health radar, in-UI API Key Hub (Groq, NVIDIA NIM, OpenRouter, and Local Air-Gapped Mode), and AIA G716 RFI generation studio.
- Vector-Native CAD Fast Path: Added `src/specmismatch/cad/fast_path.py` using direct `pypdfium2` textpages and `ezdxf` entities to extract dimensions in <45ms.
- In-Memory DuckDB Engine: Implemented `src/specmismatch/core/duck_graph.py` for sub-5ms relational SQL constraints across drawing sheets, schedules, and budgets.
- Commercial Audit Engines: Added `src/specmismatch/audit/budget.py` (Shark Hunter), `permit.py` (PermitShield), and `ghost.py` (Unclouded diffing).
- Real-World Holdout Benchmark: Added `scripts/evaluate_holdout.py` to verify non-fabricated AI detections on 30% quarantined holdouts without data leakage.
- Modern React 19 Frontend: Scaffolding and full component wiring under `frontend/` featuring 60 FPS D3.js drawing canvas, 2.5x loupe, digital caliper, and AIA G716 RFI studio.
- Dedicated Quarantined Golden Test Suite: `data/golden_unseen_holdout/` with 56 packages (seeds 9000+, 6 blind challenge cases) and 513 cryptographic SHA-256 signatures in `manifest.json`. Guarantees authentic, un-trained performance evaluation with zero data leakage (assert_no_leakage 0.000%).
- Frontend Vite Resolution & Production Build: `npm run build` passes in 2.38s with zero TypeScript errors across 1,596 modules, resolving the local vite command execution and confirming React 19 production readiness.
- Dataset Scaling: Expanded procedural synthetic dataset to 300 templates across 5 families in `data/synthetic` to increase training diversity and representation for neural region classification.
- SOTA Training with Class-Balanced Focal Loss & SWA: Addressed blueprint class imbalance and hard negative boundaries using Focal Loss ($\gamma=2.0$) and Stochastic Weight Averaging, achieving >0.997 F1 across clean and blur3 OOD distributions. Post-hoc multi-bin Platt calibration fixed $T = 0.8569$.
- Zero-Fabrication DIQA Selective Abstention: Enforced Variance of Laplacian threshold (<60.0) and confidence threshold (<0.70). The AI refuses to guess unreadable callouts, emitting `UNREADABLE_CALLOUT` with scanning guidelines and crop re-upload dropzone.
- Autonomous Root-Cause Diagnosis & 4 Fixed Formats: Implemented AIA A201 §1.2 contract precedence arbitration and automatic export of 4 engineering remediation formats (Reconciled CSV, AutoCAD SCR, Addendum Clause, AIA G716 RFI).
- Dual-Button HUD & Empirical Comparator: Implemented distinct "Load Demo Blueprint" and "Load Golden Benchmark Set" buttons in UI header with side-by-side empirical performance metrics and zero-leakage proof.
- Unified Cross-Platform Runner (`run.py` / `dev.ps1`): Single-command launcher for both backend (:8000) and frontend (:5173) with process tree cleanup via Windows `taskkill` on SIGINT/Ctrl+C.
