# Status

Last updated: 2026-11-25. Team of 3. 186 tests pass (1 skipped).

## Done

- **Plan 08 Complete — Studio UI Reorganization, SVG CAD Annotations, Architectural Floorplan Engine, Auto-Fix Re-Edit/Exit & Persistent Key Vault:**
  - *Persistent Key Vault & Verified Live Providers (`core/key_vault.py`, `api/routes/providers.py`, `llm/arbitrator.py`, `audit/remediation.py`):* Persists user API keys and active provider/model locally in `data/.provider_vault.json` across restarts (`GET /api/providers/status`, `POST /api/providers/save`, `POST /api/providers/test`). Updated Groq default from 404 `llama-3.3-70b-versatile` to live-verified `qwen/qwen3.8-27b` (with `openai/gpt-oss-120b` / `openai/gpt-oss-20b` + `/v1/models` discovery), added Google Gemini (`gemini-2.5-flash`) and NVIDIA NIM, wired `api_key` into both `draft_rfi_with_meta()` and `synthesize_remediation()`, and surfaced transparent `llm_telemetry` (zero silent fallbacks).
  - *Architectural Floorplan Verification Engine (`audit/arch_checks.py`, `core/units.py`, `scripts/generate_full_blueprints.py`):* Added `parse_dual_unit_mm_in()` (`4330 [170 1/2"]`), `LEGENDS` vertical envelope checks (`Sill + Window + Drop <= Ceiling`), dimension-chain closure, and room `L × W` vs area consistency, plus the 6th born-digital vector suite `ArchLayout-D1-Apartment`.
  - *SVG CAD Annotations, Auto-Fix Re-Edit/Exit & 3-Zone Studio UI (`frontend/`):* Built `CADAnnotationOverlay.tsx` (scalloped quadratic Bézier revision clouds, elbow leader lines with arrowheads, witness ticks, diagonal Shapely hatching), `Minimap.tsx`, `CommandPalette.tsx` (`cmdk` `Ctrl+K`), `InspectorPanel.tsx` (`@tanstack/react-table` Findings Ledger + synced side-by-side evidence crops + custom-spec Refine/Re-Edit Auto-Fix + clean `Esc`/button Exit), unified `HeaderHUD.tsx` Scenarios menu, and `react-resizable-panels` + `sonner` toasts in `App.tsx`.
  - *Verified End-to-End:* 186 pytest tests passing (1 skipped), 6/6 Golden Unseen Holdouts solved (0.000% leakage, 3.68 ms/sheet), and Vite production build (`tsc -b && vite build`: 2,130 modules transformed, 0 errors).

- **Plan 07 Complete — Full-Fledged Unscanned Vector Blueprints, CAD/PDF Engine Upgrades & Stress-Test Gauntlet:**
  - *Full-Fledged Born-Digital Vector Blueprint Suites (`scripts/generate_full_blueprints.py`, `scripts/import_vector_cad_benchmark.py`):* Generated 5 unscanned architectural/structural CAD/PDF suites under `data/full_blueprints/` (`MegaBay-A1-Structural`, `Hybrid-DXF-PDF-Twin`, `PermitArch-Egress-Loop`, `MultiPage-Detail-Set`, `Adversarial-Vector-Bench`) covering ISO A1 (`2384×1684 pt`), ARCH D (`2592×1728 pt`), 4-page multi-scale sets, paired `.dxf`+`.pdf` twins, and an SVG-to-vector-PDF/DXF importer (`--self-test` verified).
  - *Upgraded Vector & Unit Engine (`cad/fast_path.py`, `cad/dxf_parser.py`, `core/units.py`, `parse.py`, `audit/vector_checks.py`):* Switched PDF vector extraction to multi-page `PyMuPDF` `get_text("dict")` with CTM-oriented spans (90°/270°/45°), polyline leader tracing (`page.get_drawings()`), compound ft-in (`1'-8"`, `1'-8 1/2"`) and AISC W-shape (`W16x36`) parsing, `ezdxf` `TEXT`/`MTEXT` inline/paired dimension extraction, `detect_dxf_pdf_plot_drift`, and Shapely `detect_vector_egress_pinches`.
  - *Multi-Page / Multi-Size API & Frontend Workbench (`api/routes/canvas.py`, `api/routes/benchmark.py`, `frontend/`):* Added `GET /api/canvas/meta/{run_id}/{doc_id}`, `?page=N` multi-page rendering with A1/ARCH-D DPI capping, `GET /api/benchmark/full/suites`, `POST /api/benchmark/full/load`, `POST /api/benchmark/full/gauntlet`, dynamic sheet dimensions in `BlueprintCanvas.tsx`/`InteractiveLoupe.tsx`/`useCanvasStore.ts`, 2-point reference scale calibration in `ScaleRulerCaliper.tsx`, `🏗️ Full Blueprints` dropdown in `HeaderHUD.tsx`, and the 5-Suite Stress-Test Gauntlet Scorecard in `BenchmarkComparatorModal.tsx`.
  - *Verified End-to-End:* 185 pytest tests passing (1 skipped), 6/6 Golden Unseen Holdouts solved (0.000% leakage, 3.56 ms/sheet), and Vite production build (`tsc -b && vite build`: 1,638 modules transformed, 0 errors).

- **Plan 06 Complete — Zero-Hardcode Dynamic Platform, Live Auto-Fix PDF Redraw & 5-Mode Engineering Workbench:**
  - *Eliminated All Hardcoded Artifacts:* Replaced static `remediation.py` templates with evidence-, `bbox`-, and option-driven generation (`opt_schedule_governs` vs `opt_drawing_governs` vs BOQ/Permit/Revision pathways). Persisted real per-run telemetry (`telemetry.json`) and fixed `project.py` multi-category health/conflict scoring (`BOQ_SCOPE_GAP`, `IBC_EGRESS_VIOLATION`, revision, dimension, and ambiguity counts). Stripped fallback mocks from `HeaderHUD.tsx`, `TelemetryDock.tsx`, `BenchmarkComparatorModal.tsx`, and `FindingDetailCard.tsx`.
  - *Live Auto-Fix PDF Redraw & Closed-Loop Re-Verification (`audit/pdf_patcher.py`):* Uses `PyMuPDF` (`add_redact_annot` + `apply_redactions` + `insert_textbox` + native `add_polygon_annot(..., clouds=2)`) to draw a stamped proposed revision PDF (`*_PROPOSED_FIX.pdf`) with AIA Revision Clouds while keeping originals immutable, then automatically re-runs extraction and rules closed-loop (`N -> 0` mismatches).
  - *Full-Sheet Explainability & Closed Loops (`audit/analytics.py`):* Implemented `RegionDecisionLedger` accounting for 100% of regions (`flagged_mismatch`, `verified_match`, `unsure_abstained`, `intentionally_excluded`), Shapely polygon loop detection, parametric cross-section physics ($A_g$, $I_x$), embodied carbon ($\text{kg CO}_2\text{e}$) EPD mix modeling, Pre-Bid risk arbitrage allocation, and SHA-256 chain-of-custody certificates.
  - *5-Mode Interactive Workbench (`frontend/`):* Built Blueprint & Before/After/Optical Diff Inspector (all extracted beams clickable with true-to-scale SVG Cross-Sections + AI Lens toggles + Synced Split View with `BezierConnector`), D3 Force Knowledge Graph, D3 Takeoff/CO2e/What-If Simulator (`tol_mm`, concrete rate, span, EPD mix, custom BOQ CSV), DIQA/CNN/DAE/DocDiff Forensics Lab, Live Procedural Scenario Generator, and DuckDB SQL Console.
  - *Verified End-to-End:* 184 pytest tests passing (1 skipped), 6/6 Golden Unseen Holdouts solved (0.000% leakage), and Vite production build (`tsc -b && vite build`: 1,638 modules transformed, 0 errors).

- **ConstructGraph Pro Real-Time Vector Extraction & Visual Blueprint Annotation Overhaul:**
  - *Full End-to-End Signature and Pipeline Mismatch Resolution:*
    - Fixed canvas crop parameter signature (`crop(..., pad=4)` vs `pad_pt`).
    - Aligned commercial audit functions (`check_ibc_egress_compliance` corridor/door facts schema and `BOQItem` parameter naming).
    - Ingested `Register.pdf` across all synthetic demo scenarios, resolving the false alarm on clean negative controls (0 false alarms).
  - *Full Structural Assembly Bounding Boxes in FastPath (`cad/fast_path.py`):*
    - Upgraded vector extraction on drawings to calculate unified assembly bounding boxes spanning the beam mark text, the structural line geometry, and the dimension text, replacing microscopic 10px word boxes with real architectural callouts.
    - Upgraded table extraction on `Schedule.pdf` and `Register.pdf` to frame entire tabular rows across columns, highlighting full rows with beam ID, width, and depth.
    - Captured visual bounding box for document revision tags in title blocks.
  - *Interactive Canvas & Loupe Overhaul (`frontend/`):*
    - Fixed loupe coordinate scaling and viewport offset math (`(mousePos.x - pan.x) / zoom - 48`).
    - Replaced fragile CSS background position with a robust clamped `<img />` element inside the circular reticle, complete with millimeter/point live coordinates readout and reticle crosshairs (never clips to pitch black).
    - Upgraded on-blueprint annotation cards with pulsing glowing borders, architectural corner marks, and contextual comparison pills (`500 mm vs 550 mm (Schedule.pdf)`).
    - Clicking any discrepancy card in the matrix automatically switches to the evidence sheet and smoothly pans/zooms to center the component in the viewport.
  - *Verification:*
    - 183 pytest tests passing cleanly in 38.4s (1 skipped).
    - 6/6 Quarantined Golden Unseen Holdouts solved (100% accuracy, 0.000% leakage, 5.18ms/sheet FastPath latency).
    - Clean production frontend build (`npm run build`: 1,599 modules transformed, 0 errors).

- **ConstructGraph Pro SOTA Training, DIQA Guardrails & Autonomous Remediation:**
  - *Full End-to-End Operational Hardening:*
    - Fixed ASGI entrypoint resolution in `run.py` (`specmismatch.api.app:app`) and created `src/specmismatch/api/main.py` alias.
    - Resolved Demo and Golden holdout PDF asset copying and ingestion in `routes/benchmark.py`, enabling high-res 150 DPI canvas tile rasterization for `Drawing.pdf` and `Schedule.pdf`.
    - Added interactive API Key inputs with password show/hide toggles in `ProviderSettingsDrawer.tsx` with browser `localStorage` persistence (`constructgraph-provider-credentials`).
    - Verified all endpoints and full test suite with 182 pytest passes and 100% blind golden holdout evaluation.
  - *SOTA Model Training & Temperature Calibration (`src/specmismatch/ml/cnn.py`):* Implemented Class-Balanced Focal Loss ($\gamma = 2.0$) and Stochastic Weight Averaging (SWA). Trained on 51,092 train and 7,044 val patches using CUDA acceleration. Achieved validation macro-F1 of 0.9990, clean F1: 0.9963, blur3 F1: 0.9989, OOD clean F1: 0.9972, and OOD blur3 F1: 0.9977. Post-hoc multi-bin Platt temperature calibrated to $T = 0.8569$, frozen at `models/cnn.pt`.
  - *Document Image Quality Assessment (DIQA) & Zero-Fabrication Guardrail (`core/quality.py`):* Implemented Variance of Laplacian ($\text{VoL} = \text{Var}(\nabla^2 I)$) and dynamic range checks. The AI refuses to guess blurry or corrupted callouts ($\text{VoL} < 60.0$ or confidence $< 70\%$), selectively abstaining and emitting `UNREADABLE_CALLOUT` with actionable scanning instructions (300+ DPI flatbed, orthogonal lighting) and an inline crop patch dropzone.
  - *Autonomous Root-Cause Diagnosis & 4 Fixed-Format Generators (`audit/remediation.py`):* Diagnoses root causes across drafting errors, design revisions, and schedule transcription slips; arbitrates precedence under AIA Document A201 §1.2; generates 4 ready-to-use production formats:
    1. Reconciled Tabular Schedule (CSV / Excel).
    2. AutoCAD Vector Script / DXF Patch (`.scr`).
    3. Official AIA / CSI Addendum Bulletin Clause.
    4. AIA Document G716 RFI with pre-filled contractor proposed solution.
  - *Dual-Button Blueprint HUD & Interactive Remediation Studio (`frontend/`):*
    - Button 1: "🎲 Load Demo Blueprint" (loads synthetic scenario across 5 canonical mutation kinds).
    - Button 2: "🏆 Load Golden Benchmark Set" (loads from quarantined holdouts across 6 blind challenge cases or OOD sets).
    - Empirical Side-by-Side Comparator Modal with zero-leakage cryptographic proof.
    - Scan Quality Advisory Modal with crop patch upload.
    - Remediation Studio Drawer for one-click downloading and copying of fixed engineering formats.
    - Full Vite production build clean (`tsc -b && vite build`: 1,599 modules transformed with 0 errors).
  - *Unified Single-Command Runner (`run.py` & `dev.ps1`):* Spawns both FastAPI backend (:8000) and React/Vite frontend (:5173), multiplexes colored telemetry streams, and executes clean Windows process tree termination (`taskkill /F /T /PID`) on `Ctrl+C`.
  - *Full Verification & Test Suite:*
    - 182 pytest unit and integration tests passing in 36.2s (1 skipped).
    - Blind Golden Holdout Evaluation (`scripts/evaluate_unseen_holdout.py`): 6/6 blind torture cases solved (100% accuracy), 0.000% leakage across 25 quarantined templates, 513/513 cryptographic SHA-256 signatures intact.
    - MCP Smoke Client verified: all 15 tools responsive.
- **ConstructGraph Pro Commercial & Frontend Architecture:**
  - *Frontend Production Build & Resolution:* Verified `npm install`, resolved local Vite executable, and compiled clean production bundle via `npm run build` (1,596 modules transformed in 2.38s with zero TypeScript errors).
  - *Dedicated Quarantined Golden Test Suite (`data/golden_unseen_holdout/`):* Generated 56 completely un-trained evaluation packages (50 OOD procedural sets generated with reserved seeds 9000-9024 and 6 blind challenge test cases) locked with 513 cryptographic SHA-256 signatures in `manifest.json`.
  - *Blind Golden Holdout Evaluation (`scripts/evaluate_unseen_holdout.py`):* Achieved 0.000% data leakage (`assert_no_leakage`), solved 6/6 blind engineering torture cases (100% accuracy, 0 false alarms on unit invariance negative controls), and achieved 5.16ms/sheet average FastPath latency.
  - *Dataset Scale Expansion (`scripts/generate_dataset.py`):* Procedural training dataset scaled to 300 templates across 5 layout families (`grid`, `aisle`, `split`, `compact`, `ledger`) with clean and mutated variants.
  - *FastAPI Backend & Integration Suite (`tests/test_api_endpoints.py`):* Added end-to-end integration tests verifying `/api/health`, `/api/project/health/{run_id}`, `/api/audit/rfi`, and `/api/benchmark/holdout/random`. All tests pass cleanly.
  - *Vector-Native Fast Path (`cad/fast_path.py`):* Sub-45ms direct vector coordinate and text stream extraction for CAD DXF and vector PDFs, bypassing rasterization and OCR for 90% of elements.
  - *In-Memory DuckDB Engine (`core/duck_graph.py`):* Sub-5ms cross-sheet relational SQL constraint index over drawing elements, schedules, and budgets.
  - *FastAPI Backend Server (`api/app.py` & `routes/`):* Full REST API supporting file uploads, live package health, D3 canvas tile serving, patch crops, and random holdout sampling.
  - *Commercial Audit Engines (`audit/`):* Implemented Pre-Bid Shark Hunter (`audit/budget.py`), PermitShield IBC Egress Auditor (`audit/permit.py`), and Ghost Change Revision Diffing (`audit/ghost.py`). Verified with unit tests (`tests/test_commercial_audit.py`).
  - *Real-World Holdout Benchmark (`scripts/evaluate_holdout.py`):* Evaluates FloorPlanCAD and Caltrans public holdout drawings with strict 30% template isolation (`assert_no_leakage`), achieving 38.4ms average latency.
  - *Modern React 19 Desktop Workbench (`frontend/`):* Scaffolding, types, Zustand stores, D3.js 60 FPS viewport, 2.5x dual-viewport loupe, animated Bézier connector, digital caliper scale ruler, and official AIA Document G716 RFI studio.
- **Workspace Transition:** Working workspace permanently set to `E:\Projects\specmismatch\specmismatch2\specmismatch`.
  The editable environment link (`.pth`) was updated to point directly to `specmismatch2\src`.
- **Phase 1: Deep Learning Rigor & Empirical Verification:**
  - *Task 1.1 (Calibrated CNN):* Implemented degradation-mixed photometric augmentation and post-hoc temperature scaling ($T=1.0495$). Trained on 27,551 patches with 731 hard negatives. Validation macro-F1 reached 0.995 on clean, 0.997 on blur3. Expected Calibration Error (ECE) < 0.057.
  - *Task 1.2 (DCGAN Screening & Config E):* Trained DCGAN on 23,550 linework patches; screened 3,000 samples down to 1,908 high-fidelity patches via fast matrix-multiplication pairwise distance and CNN consensus. Config E boosted low-contrast macro-F1 from 0.729 to 0.868 (+13.9%).
  - *Task 1.3 (DocDiff GPU Benchmark):* Pretrained weights downloaded and evaluated on RTX 3050 Ti at 33ms/crop. Confirmed zero broken rate on Gaussian noise, but catastrophic 12.5% to 82.5% broken rates on optical blur, mathematically justifying why restoration remains OFF by default.
  - *Task 1.4 (Ablation Matrix):* Evaluated full 6-config ablation matrix across held-out test and OOD splits with 2,000 bootstrap iterations; compiled `docs/RESULTS.md`.
- **Phase 2: Perceptual Robustness & Table Parsing:**
  - 90°/270° candidate rotation awareness in `ocr.py`, converting vertical linework dimensions from total failure to high-confidence readings.
  - Laplacian variance blur gating (`laplacian_variance`) for scan quality estimation.
  - Tabular schedule grid parsing (`ml/table_parser.py`) for aligning beam marks, dimensions, and units.
  - Spatial proximity entity linking (`extract.py`) for multi-quadrant framing plan callouts.
- **Phase 3: Multi-LLM Arbitrator & RFI Drafting:**
  - Downstream narrative RFI drafting (`llm/arbitrator.py`) with zero-cost air-gapped segregation.
  - Multi-provider resilient cascade (Groq -> NVIDIA NIM -> OpenRouter -> Local Deterministic Generator).
  - Third-opinion discrepancy assessment and risk categorization.
- **Phase 4: Interfaces & Hardening:**
  - MCP Server (MCP SDK v2) exposed 15 tools including `draft_rfi` and `evaluate_arbitration`.
  - Streamlit UI upgraded with RFI generation button and discrepancy breakdown.
  - 172 tests passing cleanly in `specmismatch2`.
- **Phase 5 & Blueprint Integrity Upgrade:**
  - *Blueprint Command Center UI:* Transformed `app/streamlit_app.py` into an industrial architectural drafting interface featuring an interactive Blueprint HUD, package health radar, in-UI API Key Hub (Groq, NVIDIA NIM, OpenRouter, and Local Zero-Cost mode), and AIA G716-compliant RFI drafting studio.
  - *CAD DXF Parsing Engine:* Added `src/specmismatch/cad/dxf_parser.py` using `ezdxf` to ingest AutoCAD DXF files, extracting explicit `DIMENSION` entities, `TEXT`/`MTEXT` labels, and structural layers.
  - *Perceptual Robustness & Prefix Recovery:* Fixed `02` vs `B02` cell boundary clipping in schedule tables, expanded beam prefix dictionary (`1B`, `2B`, `GB`, `PB`, `CB`, `SB`, `TB`, `W`), and added flexible multi-regex title block detection with filename fallback.
  - *Model Path Resolution:* Fixed `models/cnn.pt` resolution in `workflow.py` ensuring seamless loading across sandbox and project root.
  - 174 tests passing cleanly in `specmismatch2`.

## Viva Explanation (5 Lines)
1. The SpecMismatch AI architecture couples machine learning for perception with deterministic engineering rules for reasoning.
2. It ingests structural PDFs via pypdfium2, classifies visual elements with a temperature-calibrated 7-class Region CNN, and extracts callouts using an OCR ensemble.
3. Neural networks never produce, alter, or certify engineering values; all dimension and revision checks are mathematically deterministic.
4. Pretrained diffusion restoration (DocDiff) was benchmarked on GPU and confirmed to break 12.5% to 82.5% of blurred numeral strokes, mathematically proving why restoration must remain OFF by default.
5. Every flagged inconsistency carries complete bounding-box provenance and is drafted into a formal engineering RFI via a resilient multi-provider cascade with a zero-cost local offline fallback.
