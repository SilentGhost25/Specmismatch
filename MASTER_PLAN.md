# SpecMismatch AI — Master Plan (goal, research, methods, build plan)

Version: 2026-11-24. Audience: the 3-person student team and the AI coding agents you work with.
Status of the code: see `STATUS.md`. Measured numbers: see `docs/RESULTS.md` and `docs/RESEARCH.md`.
This file is the single place that says **what we are building, why, with which methods, in what order,
and how we prove it**. Numbers quoted from our own runs are marked **[measured]**; numbers from papers
are marked **[paper]** with a source in section 20. Anything marked **[to verify]** I could not confirm.

---

## Table of contents

1. Goal and one-paragraph pitch
2. Problem statement and who needs this
3. Scope: what we do and what we refuse to do
4. Claims we can defend (and claims we must not make)
5. Research landscape (what others did, what it means for us)
6. System architecture
7. Data contracts (the interfaces everything obeys)
8. Data plan: synthetic benchmark, public data, real samples
9. Method by method: every stage, the options, and the decision
10. The five syllabus concepts and where each lives
11. Experiments and ablation design
12. Evaluation protocol, metrics and statistics
13. MCP server design and security
14. UI and evidence report
15. Repository layout and engineering rules
16. Team roles and ten-week schedule
17. Compute plan for an RTX 3050 Ti (4 GB) laptop
18. Risks and mitigations
19. Viva / demo preparation
20. Sources
21. Appendix A: exact commands in order
22. Appendix B: definition of done checklist
23. Appendix C: report outline for the final submission
24. Appendix D: glossary

---

## 1. Goal and one-paragraph pitch

**Goal.** Build a zero-cost, open-source, locally-run system that reads a *set* of related structural
documents (framing-plan drawing, beam schedule, revision register) and flags **potential
inconsistencies between them**, each with page and box evidence, for a human engineer to review.

**Pitch.** Structural projects fail quietly when two documents disagree: the drawing says beam B02 is
250 x 600, the schedule says 250 x 700; the register says revision R3 is approved but the drawing is
stamped R2; a beam appears on the drawing that no schedule defines. People find these by eye,
sheet by sheet. SpecMismatch AI turns each document into *facts with evidence*, links the facts into a
graph, and applies **deterministic rules** to find disagreements. Deep learning is used where it is
good (finding and classifying text regions, being robust to scan damage), and never where it is
dangerous (it never writes an engineering value, never "fixes" a number, never approves anything).
The output is a ranked list of "please look at this" items, each with the cropped evidence.

**Why this is a good student project.**
- A real, checkable problem with a clean ground truth we can generate ourselves.
- Forces every syllabus topic to earn its place by measurement, including honest negative results.
- The architecture (extract -> graph -> rules -> evidence) is simple enough to explain in a viva and
  rich enough to carry a report, a demo and an MCP integration.

---

## 2. Problem statement and who needs this

### 2.1 The failure being addressed

| Mismatch type | Example | Why it happens | Cost if missed |
|---|---|---|---|
| Dimension conflict | Drawing B02 = 250x600, schedule B02 = 250x700 | Schedule edited, drawing not re-issued | Wrong member fabricated |
| Unresolved reference | B07 on drawing, absent from schedule | Beam added late | RFI, delay, or wrong default |
| Revision inconsistency | Register approves R3, drawing stamped R2 | Stale PDF circulated | Work from superseded drawing |
| Unit ambiguity (review flag) | One table in mm, another in m or unlabeled | Mixed conventions | 1000x errors |
| Unresolved match (review flag) | "B 7" vs "B07" vs "b-7" | Notation drift | False alarm or missed link |
| Revision unverifiable (review flag) | No register supplied | Missing document | Cannot judge currency |

### 2.2 Users
- Site and design engineers cross-checking issued sets (primary persona).
- Document controllers who maintain registers.
- Reviewers who need a *list of places to look*, not a verdict.

### 2.3 Why a pure large-VLM approach is not the plan
Recent benchmarks show multimodal models are strong at reading text on drawings but weak at
relations and symbols: AECV-Bench reports OCR-type questions as the strongest category and
"symbol interpretation and instance enumeration" as the bottleneck **[paper: AECV-Bench]**;
LED-BENCH reports the best model at 52.65% domain-average accuracy on full-sheet engineering-drawing
questions, with the largest failure category being relation reconstruction (47.3% of coded errors)
and crops/re-reading raising accuracy from 36.38% to about 49% **[paper: LED-BENCH]**;
Enginuity found models list most callouts (recall 0.61-0.87) but get descriptions wrong
(token F1 0.03-0.18) and warns against deployment without human oversight **[paper: Enginuity]**.
Lessons we take: (1) keep humans in the loop, (2) read locally (crops) rather than whole sheets,
(3) do relation checking in code, not in a model, (4) paid hosted VLMs are outside our zero-cost rule.
A small local VLM may be an *optional* experimental reader later (section 9.4), never the judge.

---

## 3. Scope

### 3.1 In scope
- Input: PDF (vector or scanned) of three document types. Single page per document in v1; multi-page is v2.
- Components: beam IDs (pattern B + digits), beam width/depth (mm), revision labels (R + digits),
  unit notes, revision-register rows linked to file names.
- Output: findings (3 mismatch types + 3 review-flag types), facts, a graph summary, an HTML report.
- Interfaces: Python library, MCP server (stdio and localhost HTTP), Streamlit app.
- Evaluation on a controlled synthetic benchmark and a small, separately reported real/public set.

### 3.2 Out of scope (v1) — say so in the report
- Structural design checks, code compliance, load/capacity calculations. We compare documents; we do not judge engineering.
- Columns, slabs, rebar detailing, sections, 3D/BIM/IFC (possible future work).
- Handwritten markups, photos of paper, non-English drawings.
- Any paid API, cloud GPU or hosted service (zero-cost policy).

### 3.3 Hard safety rules (also in `AGENTS.md`)
1. The system **never** approves, certifies or "passes" a drawing. Zero findings means "nothing flagged", not "correct".
2. No model produces engineering values. GAN output is line-work texture only.
3. Restoration (DAE/VAE/DocDiff) never replaces the original crop; the original is always kept and shown.
4. Never guess: missing unit -> `unit_ambiguity`; unmatched ID -> `unresolved_match`; no register -> `revision_unverifiable`.
5. Low-confidence or reader-disagreement readings are labelled "check the reading", not silently trusted.

---

## 4. Claims we can defend

| We may say | Evidence we have or will have |
|---|---|
| "A modular, local pipeline finds cross-document mismatches on a controlled synthetic benchmark." | `scripts/evaluate_all.py`, `reports/ablation_main` |
| "Entity matching (ID/unit normalisation) is necessary when documents use mixed notation." | A_exact vs A_matched: F1 about 0.08 vs 0.96 **[measured]** (baseline is weak by design; say so) |
| "In our experiments, image restoration did not improve digit reading and often broke correct digits." | `restoration_compare.csv`, `docdiff_experiment.csv` **[measured]** |
| "A two-engine reader flags unreliable reads without correcting them." | `ocr_ensemble.csv` **[measured]**: 0 silent errors in 9 conditions |
| "Every flagged item carries page and box evidence a person can verify." | Report screenshots |

| We must NOT say |
|---|
| "First/only system of its kind" (we have not surveyed commercial tools exhaustively). |
| "Works on real drawings" unless the real-data table (section 8.3) supports it, with its sample size. |
| "Better than LLMs" (not tested). |
| "Perfect/100% accuracy" (our gate F1 = 1.0 was saturated on 10 templates; we say so). |
| "Safe to rely on" or anything implying certification. |

---

## 5. Research landscape

This section records what I found and what we do about it. Our own measurements are in
`docs/RESEARCH.md`; here we place them in context.

### 5.1 Benchmarks of models on engineering drawings
- **AECV-Bench (2026)** [paper]: 120 floor plans for counting, 192 QA pairs over 21 drawings; ten
  frontier and open models. Counting exact-match accuracy tops out near 0.51; OCR-type QA is strongest
  (about 0.70-0.95 for top models); doors/windows (symbols) far lower than text-labelled rooms.
  Limits: single image per item, no cross-sheet referencing, small data. **Takeaway:** text reading
  is feasible, symbol/relation reasoning is not reliable -> our design reads text and does relations in code.
- **LED-BENCH (2026)** [paper]: 107 large-format sheets, 377 questions; best model 52.65%; crop-based
  access (fixed overlapping crops, search-then-reread) lifts accuracy; higher render resolution helps.
  **Takeaway:** tile/crop and re-read at higher DPI; our pipeline already crops each text line and re-reads.
- **Enginuity (2026)** [paper]: 2,056 diagram-parts-table pairs from military manuals; models recall
  callouts but paraphrase/garble descriptions; LLM-judge agreement with human only kappa 0.40.
  **Takeaway:** do not use an LLM as an evaluation judge for our numbers; use exact-match ground truth.
- Related work worth reading in the literature review (titles from my search, not fully read):
  a multi-stage hybrid VLM framework for multi-view engineering drawings; context-aware mapping of 2D
  drawing annotations to CAD features; topology extraction with VLMs (Knossos/Ariadne). **[to verify
  details before citing]**.

### 5.2 Document parsing / OCR stacks
- **RapidOCR (ONNX)**: our primary reader. Best on our crops, no torch dependency, 35 ms/crop **[measured]**.
  Licence: **[to verify]** on its repository before publishing; PaddleOCR-derived models are Apache-2.0 historically.
- **Tesseract 5**: strong on clean digit strings with upscale + Otsu + whitelist; weak on blur **[measured]**.
- **PaddleOCR-VL (0.9B)** [paper]: layout detector + 0.9B VLM, 109 languages, tables/formulas/charts;
  OmniDocBench v1.5 score 92.86 and olmOCR-Bench 80.0; benchmarked on A100, VRAM use varies widely by
  backend (about 11.9 GB average on an RTX 3060 with vLLM). **Takeaway:** too heavy for a 4 GB laptop GPU
  and unnecessary for single-line crops; consider only as an optional page-level table parser on a lab machine.
  Licence **[to verify]**.
- **docTR, EasyOCR, Docling, MinerU, eDOCr2**: not tested by us. eDOCr2 targets mechanical drawings
  (TensorFlow stack). They are fallback candidates behind the `OcrEngine.read` interface if RapidOCR
  fails on real drawings. Decision rule: swap only if real-data exact-match is worse by more than the
  bootstrap CI.

### 5.3 Restoration and enhancement
- **DocDiff** [paper]: coarse predictor (about 4M params) + residual diffusion refiner (about 4.2M);
  deblurring, binarization, watermark/seal removal; reports Tesseract CER 28.7% -> 1.8% on 50
  watermark-removal patches and CER 4.4% after deblurring; 5-step version 0.33 s/MP, 100-step 5.69 s/MP.
  The authors themselves list **distorted or wrong characters** as a limitation.
  **Our measurement:** on 30 tiny digit crops with an already-robust reader it fixed ~0 and broke many
  **[measured]**. These are compatible: their gains are on blurred/watermarked *full text* judged by
  Tesseract; ours is a harder test (short numerals, strong OCR, mismatched patch size).
- **Text-reconstruction diffusion (DocRevive, 2026)** [paper]: *invents* missing text using language
  models. **Takeaway:** exactly the behaviour we forbid for engineering values. Cite it as the reason for rule 3.
- **Our DAE/VAE** **[measured]**: DAE lifts PSNR 20.7->24.7 and SSIM 0.63->0.96 on corrupted crops and
  fixed 9/60 reads (broke 0) under blur+noise, but broke 14/60 and 51/53 under heavy blur it was not trained
  on, and in the full pipeline it *lowered* F1. VAE broke most reads. **Takeaway:** pixel metrics are
  not a safety metric; always report downstream `broken` rate.

### 5.4 Generative augmentation
DCGAN-style models can add training texture variety for the *non-text* classes (line-work, hatching,
table rules). Our rule: GANs only generate line-work; samples are screened (ink check, memorisation,
dedup, classifier-agrees check) and added to the **training set only**. Expected honest outcome: small
or no gain on synthetic data (it is already cleanly generated); a gain is plausible in a low-data regime.
We pre-register that a null result is acceptable and report it.

### 5.5 MCP (Model Context Protocol) security
From the MCP security best-practices page (spec dated 2026-07-28) and the OWASP MCP cheat sheet:
- Treat all tool inputs as untrusted (they come from model output). Use strict JSON schemas, forbid
  extra properties, validate patterns; never pass strings to a shell.
- Restrict filesystem access to the directories the server needs; reject traversal; sandbox the process.
- For local servers prefer **stdio**; if HTTP, bind to **localhost**, validate `Origin` and `Host`, add rate limits and timeouts.
- MCP is stateless: any "handle" we mint (our `run_id`) must be unguessable (random), is **not** authentication,
  and in a multi-user setting must be bound to the authenticated user.
- Log every tool call with parameters; redact secrets; pin/hash reviewed tool definitions (anti rug-pull);
  require confirmation for destructive actions; never forward tokens to upstream APIs; least-privilege scopes.
- SSRF: we make no outbound requests from tools, which removes this class entirely. Keep it that way.

### 5.6 What the research changes in our plan
1. Keep the reader local and per-crop; do not depend on a hosted VLM.
2. Relations (matching, comparing, revision logic) stay deterministic and unit-tested.
3. Report restoration as a risk-measured experiment, default OFF.
4. Do not use LLM-as-judge anywhere in evaluation.
5. Add a real-data table early, because every benchmark paper above warns about small, narrow data.

---

## 6. System architecture

```
 PDF(s) ──► rasterise (pypdfium2, 200 DPI)
              │
              ├─ [optional] OpenCV preprocessing variants (otsu, adaptive, clahe, upscale, denoise)
              ▼
        text-line detection (RapidOCR detector)  ──► boxes + first-pass text
              ▼
        region classifier  ─ CNN (32x96 patches) | regex baseline
              │   classes: beam_id, dimension, revision, unit_note, table, linework, other
              ▼
        crop reader (RapidOCR recognition-only, per-class character set)
              │      ├─ [optional] restorer: DAE | VAE | DocDiff  (OFF by default; original kept)
              │      └─ [optional] verifier: Tesseract second opinion (flags disagreement, caps confidence 0.3)
              ▼
        geometry linking: dimension ↔ beam ID (same row / nearest label), column header ↔ width/depth,
                          register row ↔ file name, title ↔ document type, "PROJECT P###" ↔ project
              ▼
        Facts (Pydantic, with Provenance: doc, page, bbox, confidence, extractor)
              ▼
        Graph (NetworkX): project–document–beam–property–evidence–revision
              ▼
        Deterministic rules (entity matching + unit conversion + comparison)
              ▼
        Findings (needs_human_review) ─► HTML evidence report / MCP tools / Streamlit
```

Design principles:
- **Narrow waist:** everything between extraction and rules is `Fact` objects; the rule engine never sees pixels.
- **One knob per config:** `PipelineConfig` fields (classifier, reread, restorer, verify, rules, degradation)
  let the ablation flip exactly one thing.
- **Provenance everywhere:** every fact carries doc id, page, bbox, extractor id, confidence, so any finding
  can be traced to a rectangle on a page.
- **Fail visible:** unresolved things become findings or warnings, never silent defaults.

---

## 7. Data contracts

Defined in `src/specmismatch/core/schemas.py`. Changing them requires a `DECISIONS.md` entry.

| Type | Purpose | Key fields |
|---|---|---|
| `BBox` | rectangle in PDF points, top-left origin | x1,y1,x2,y2 (validated ordered) |
| `Provenance` | where a fact came from | doc_id, doc_type, page, bbox, ocr_confidence, extractor, source_crop |
| `Fact` | one extracted statement | project_id, prop, component_id (raw), value, unit (None = unknown), subject_doc_id, raw_text, provenance |
| `Prop` | what the fact is about | width, depth, presence, doc_revision, approved_revision |
| `Finding` | a flagged item | finding_id, type, subject, message, evidence[Fact], low_confidence, status=`needs_human_review` |
| `FindingType` | dimension_conflict, unresolved_reference, revision_inconsistency (mismatches); revision_unverifiable, unresolved_match, unit_ambiguity (review flags) |
| `LabelBox`, `DocContent`, `Variant`, `ProjectSpec` | synthetic generator ground truth |

Rule semantics (see `core/rules.py`, tests in `tests/test_core.py`):
- IDs normalised ("b-12", "B 12", "B012" -> `B12`); only prefix `B` accepted (BI2 is not a beam).
- Units converted to mm when known; `None` unit -> `unit_ambiguity`, comparison skipped.
- Dimension conflict: same normalised ID + same property + different mm value across documents.
- Unresolved reference: ID present in drawing, absent from schedule (and vice versa) after normalisation.
- Revision inconsistency: register's approved revision for a file differs from the revision stated by that file.
- No register -> `revision_unverifiable`, never infer by date.

---

## 8. Data plan

### 8.1 Synthetic benchmark (built, validated)
- 150 templates x 5 variants x 3 documents = 2,250 PDFs (28 MB), regenerates in about 4 s **[measured]**.
- Variants: `clean`, `dimension_conflict`, `unresolved_reference`, `revision_conflict`,
  `unit_variation` (a *hard negative*: different notation/units, no real mismatch).
- Five layout families: classic, compact, wide_table, annotated, **ledger = out-of-distribution (held out from training)**.
- Splits are **by template** (train/val/test/ood) with `assert_no_leakage`.
- `validate_dataset()` checks every label box against the PDF's own text layer (position, extent, overlaps)
  and that rules over label-derived facts reproduce the expected findings.
- Why synthetic first: exact ground truth, unlimited size, controlled degradations, zero licensing risk.
- Why it is not enough: layouts are ours; fonts are base-14; no stamps, title blocks, clouds, handwriting.
  Therefore the real-data table (8.3) is mandatory for any claim beyond "on our benchmark".

### 8.2 Degradations (`render/degrade.py`)
blur, gaussian_noise, low_contrast, uneven_brightness, jpeg, skew, optional Augraphy photocopy; severities 1-3 (stronger blur levels used only in the restoration stress tests).
Training uses severities 1-2 in places; evaluation reports severity 3 (and stress levels for restoration).
Observation **[measured]**: the CNN is robust to blur but drops to macro-F1 about 0.74-0.79 under heavy noise and
0.55-0.57 under heavy low-contrast. Therefore add degradation-aware training (section 9.3) before claiming robustness.

### 8.3 Real / public data (to build; keep in a separate table)
Plan (all steps zero-cost):
1. **Collect 20-30 real or realistic structural beam schedules/framing plans** from sources whose licence allows
   research use: your own college coursework/drawings with permission, open-licence sample drawing sets from
   government or university sites, and open CAD sample packs. Record the licence and URL for each in `data/real/SOURCES.csv`.
   Do not use confidential employer/client drawings.
2. **Annotate** with a simple tool (Label Studio community edition, or a CSV of boxes you draw on the PNG).
   Minimum labels: beam ID boxes, dimension boxes, revision boxes, document type, project.
3. **Create controlled mismatches** on real documents: you may edit a copy of a schedule in a PDF editor
   (change a dimension, remove a row) and record it as a *known injected* mismatch. State clearly that these are injected.
4. **Report separately** (Table R1: synthetic; Table R2: real/injected). Do not pool.
5. Public image datasets worth checking for the region-classification / restoration parts (licences **[to verify]**):
   floor-plan collections (e.g. CubiCasa5k, FloorPlanCAD) for line-work texture; DIBCO/H-DIBCO for binarization
   benchmarking of restorers; document-deblurring datasets used by DocDiff. These do *not* contain beam schedules.

### 8.4 Hygiene
- Template-level splitting always. A loader that touches data calls `assert_no_leakage`.
- Seeds fixed (default 0) and recorded in `config/default.yaml`.
- Datasets, models, reports under `data/`, `models/`, `reports/` (git-ignored except small result CSVs).

---

## 9. Methods, stage by stage

For each stage: options considered -> decision -> why -> how we test it -> known weakness.

### 9.1 PDF to pixels
- Options: PyMuPDF (fast, **AGPL-3.0**), pdf2image/poppler (needs binary), pypdfium2 (permissive, pure wheel).
- **Decision: pypdfium2** at 200 DPI. 150 DPI for training patches, 200 DPI for the pipeline (letterboxing absorbs scale).
- Vector PDFs also have a text layer (pdfplumber/pdfminer). We deliberately do **not** read it in the
  pipeline: real inputs are often scans. We use it only to *validate* synthetic labels.
- Weakness: very large sheets (A0) at 200 DPI are heavy. Tile (e.g. 2048 px with overlap) in v2 following the
  LED-BENCH lesson that crops help.

### 9.2 Preprocessing (syllabus: OpenCV)
- Variants implemented: none, Otsu, adaptive Gaussian, CLAHE, 2x upscale, 2x upscale + Otsu, fastNlMeans denoise.
- Finding **[measured]**: preprocessing is condition-dependent. For Tesseract on low-contrast crops, upscale + Otsu moved
  dimension accuracy 0.63 -> 1.00 and beam IDs 0.30 -> 0.91, but under heavy blur it *hurt* (0.72 -> 0.45).
- **Decision:** do not apply blindly; choose per condition. Primary reader (RapidOCR) works on grayscale as-is;
  Tesseract verifier uses upscale + Otsu + whitelist.
- Future: a cheap **quality estimator** (variance of Laplacian for blur, histogram spread for contrast,
  noise estimate) picks the preprocessing variant. This is a good small contribution and fully classical.
- Also include: deskew by Hough/minAreaRect when skew > 1 degree; border removal; page DPI normalisation.

### 9.3 Region detection and classification (syllabus: CNN + augmentation)
- Detection: RapidOCR's DBNet-style text detector gives line boxes. We do not train a detector (v1).
  Alternatives (YOLO/RT-DETR trained on our boxes) are possible if the detector misses lines in real data; Ultralytics
  is AGPL, so prefer RT-DETR via permissive code or torchvision Faster R-CNN if needed.
- Classification: small CNN on 32x96 letterboxed patches, 7 classes: beam_id, dimension, revision, unit_note,
  table, linework, other.
  - Architecture: 3 conv blocks (conv-BN-ReLU-pool), FC 128, dropout 0.3. About 0.3 M parameters; trains on CPU in minutes.
  - **Augmentation (syllabus):** brightness/contrast, Gaussian blur, noise, +/-3 degree rotation, +/-10% scale.
    **No horizontal flips** (would change meaning of text), no vertical flips, no crops that cut digits.
  - **Hard negatives (important lesson):** training "other" from random empty boxes made the pipeline label titles,
    headers and markers as data fields (smoke test recall 0.33, ~15 review flags/set). Adding detector-found non-field
    lines (titles, headers, file names, dates, markers) fixed it (recall 1.0 on the smoke set). Rule 18 in `AGENTS.md`.
  - Results **[measured]**: val/test macro-F1 about 1.0 clean and blur3; OOD (ledger) 0.96/0.98; noise3 0.74-0.79;
    low-contrast3 0.55-0.57.
- Improvement backlog (do in this order):
  1. Degradation-mixed training (blur/noise/contrast sampled per patch) and re-measure noise3/lowcontrast3.
  2. Add class-conditional confidence thresholds; route below-threshold patches to `other` and emit a warning.
  3. Compare with a tiny pretrained backbone (MobileNetV3-small, torchvision) fine-tuned on the same patches; keep the
     small CNN if it matches within CI (explainability for viva).
  4. Calibrate probabilities (temperature scaling) so "low confidence" is meaningful.
- Baseline to beat honestly: **regex on detector text** (A_matched). On our synthetic data the regex baseline scored higher
  than the CNN **[measured]** (F1 0.96 vs 0.83 clean). The CNN's value case is robustness when text is garbled and for
  non-text classes; we must show that on harder or real data, or report that it is comparable.

### 9.4 Reading values
- Primary: **RapidOCR recognition-only on each crop**, with per-class character whitelists (digits and x/× for dimensions,
  "B" + digits for IDs, "R" + digits for revisions).
- Verifier: **Tesseract** (psm 7, upscale2 + Otsu, digit whitelist). On disagreement: keep primary text, cap confidence at 0.3,
  mark finding `low_confidence`. Never auto-correct. **[measured]** 9 conditions, 0 silent errors.
- Parser (`parse.py`): accepts `×` and `x`, decimals, spaces; rejects ambiguous strings; returns None rather than guessing.
- Optional experimental reader: a small local VLM (e.g. a ~1-3B open model) used **only as a third opinion on
  low-confidence crops**, never as ground truth. Gate it behind a flag; measure its disagreement rate; keep out of the headline.
- Alternatives retained as fallbacks: docTR, EasyOCR, PaddleOCR (watch for CUDA clashes with your torch), eDOCr2.

### 9.5 Linking geometry to meaning (`extract.py`, `pipeline.py`)
- Dimension "250 x 600" next to a beam label -> width/depth for that beam.
- Single-value cells: the **column header** ("Width", "Depth") above/below decides which property; unknown columns (e.g. span) are skipped.
- Register rows: a revision token on the same text row as a `*.pdf` name links APPROVED_REVISION to that document.
- Title text decides document type; "PROJECT P###" decides project id; multiple projects raise a warning.
- Weakness: rule-based linking is tuned to our layouts. Real drawings need a **layout-agnostic linker**: nearest-neighbour
  with direction priors, or a learned pairwise scorer (small MLP on relative box geometry). Plan this as the main v2 learning task.

### 9.6 Graph (`core/graph.py`)
NetworkX multigraph with node types project/document/beam/property/evidence/revision. Used for (a) a summary shown
in the UI and (b) traversal: "which documents mention B07?". It is a presentation and query layer; the rules do not depend on it,
which keeps rule tests simple.

### 9.7 Rules (`core/rules.py`)
- Pure functions over `list[Fact]`; no I/O; exhaustively unit-tested including adversarial cases (BI2, unit None, mixed units).
- Config flags `normalize_ids`, `convert_units` give the A_exact / A_matched baselines used in the ablation.
- Tolerance: exact equality after unit conversion (beam sizes are discrete). A tolerance parameter is a v2 option.

### 9.8 Autoencoders (syllabus: AE / DAE / VAE)
- Data: 48x160 grayscale text-line crops (beam_id, dimension, revision, unit_note) from train templates.
- Models: ConvAE (identity-ish), **DAE** (train with synthetic corruption: noise, blur, low contrast, brightness), **ConvVAE** (beta=1e-3).
- Uses: (a) **restorer** `make_restorer(model)` for crops, (b) **VAE anomaly score** (reconstruction error): text vs line-work/table AUROC 0.73 **[measured]**.
- Results **[measured]**: DAE best PSNR/SSIM; VAE blurrier and harmful for OCR; plain AE barely helps.
- Decision: restoration stays **off by default**; available via MCP `restore_patch` for visual inspection only.
- Next experiment: train the DAE with the *same degradation mix as the evaluation* including blur, and add an OCR-in-the-loop
  selection rule ("use restored crop only if the reader's confidence rises and digits agree with the original on re-read"). Measure `broken` first.

### 9.9 GAN / DCGAN (syllabus: GAN)
- Purpose: augment **line-work/table-rule** training patches, never text.
- Architecture: DCGAN generator (z=64 -> 32x96) and discriminator; BCE with label smoothing 0.9; Adam(2e-4, beta1=0.5).
- Screening before use: ink check (reject blank), memorisation check (reject near-copies of training patches), dedup,
  baseline-CNN agreement (keep only samples the classifier calls `linework` with prob >= 0.6).
- Experiment (`scripts/gan_experiment.py`): low-data regime (10 templates), 3 seeds, with/without GAN patches; evaluate on
  test/OOD x clean/blur/noise/low-contrast. Pre-registered: a null result is a valid result.
- Status: trained to epoch 10 in the sandbox then stopped; **run on your GPU**.
- Safety framing for the viva: "GAN is a data-augmentation tool for non-text texture; the numbers on the page are drawn by the renderer."

### 9.10 Diffusion restoration (syllabus: pretrained diffusion)
- **DocDiff** (MIT, 8.2 M params): vendored in `third_party/docdiff/` with a CPU-safe patch (see NOTICE.md). Modes: `init` (coarse predictor only,
  0.07 s/crop CPU) and `full` (100-step diffusion, ~7 s/crop CPU).
- Result **[measured]**: no fixes in blur conditions, many broken digits; full diffusion worst on harm and ~100x slower.
- Why this is still a good result: it is a *measured safety finding* that supports rule 3 and matches the authors' own warning about distorted characters.
- Better experiment on GPU: tile whole-page patches at 128-256 px (DocDiff's training scale) rather than 30x100 crops, use Tesseract as the reader
  (weaker reader = more room to improve), and report `fixed`/`broken` per class. If still negative: report "diffusion restoration is unsafe for numerals in this setting".
- Alternative safer use: restoration only for **human viewing** in the report ("enhanced preview"), clearly labelled, never as evidence.

### 9.11 Ensembles and decision policy
Reader agreement + classifier confidence + parser success form a **trust score** per fact. Findings inherit the minimum trust of their evidence.
UI shows "check the reading" when trust is low. Evaluate trust calibration: among low-trust facts, the error rate should be higher than among high-trust facts.

---

## 10. The five syllabus concepts and where each lives

| Concept | Where in the system | Honest role | Evidence file |
|---|---|---|---|
| OpenCV preprocessing | `preprocess.py`, degradation, deskew, quality estimator | Real, measured effect; condition-dependent | `ocr_bakeoff_summary.csv` |
| CNN + augmentation | `ml/cnn.py`, `ml/patches.py` | Region classifier; augmentation policy w/o flips; hard negatives | `cnn_eval_hn.csv` |
| AE / DAE / VAE | `ml/autoencoder.py` | DAE restorer (pixel gain, mixed OCR effect); VAE anomaly score | `ae_eval.csv`, `restoration_compare.csv` |
| GAN / DCGAN | `ml/gan.py`, `scripts/gan_experiment.py` | Line-work augmentation with screening | `gan_experiment.csv` (run it) |
| Pretrained diffusion | `restore/docdiff.py` | Measured restoration risk; preview-only | `docdiff_experiment.csv` |

Each concept has: a module, a test, a script, a CSV, and a 5-line plain-language explanation (see `STATUS.md`).

---

## 11. Experiments and ablation design

### 11.1 Configurations (each differs from its neighbour by one thing)
| Config | Classifier | Reader | Restoration | Verifier | Rules |
|---|---|---|---|---|---|
| A_exact | regex on detector text | detector text | none | none | exact strings, no unit conversion |
| A_matched | regex | detector text | none | none | normalised IDs + units |
| B | CNN | crop re-read | none | none | normalised |
| C | CNN | crop re-read | DAE | none | normalised |
| D | CNN | crop re-read | DocDiff init | none | normalised |
| E | CNN trained with GAN line-work | crop re-read | none | none | normalised |
| F_full | CNN | crop re-read | none | Tesseract flags | normalised |

### 11.2 Conditions
clean, blur3, lowcontrast3, noise3; add skew3 and jpeg3 for the final run. Held-out templates (test + OOD).
Recommended final size: 6 templates per split x 5 variants x 3 documents x 4 conditions (CPU ~ hours; GPU for CNN/DAE only).

### 11.3 Results so far **[measured]** (4 templates, clean/blur3; small!)
| Config | clean F1 | blur3 F1 | note |
|---|---|---|---|
| A_exact | 0.077 | 0.075 | straw baseline, false alarms 0.75 |
| A_matched | 0.960 | 0.957 | regex + matching is strong on synthetic text |
| B | 0.833 | 0.909 | CNN pipeline, ~3-4 review flags/set |
| C | 0.645 | 0.171 | DAE hurts in pipeline |
| F_full | 0.833 | 0.909 | verifier flags, no correction |
D and E not yet run.
Reading: do not claim the CNN beats regex. Claim: matching is necessary; restoration is unsafe; the CNN pipeline is comparable
on clean synthetic and its benefit must be shown on harder data.

### 11.4 Extra experiments worth doing (ordered by value per effort)
1. **Harder detection test:** corrupt text so detector text is wrong (blur 4-5, jpeg 5) and see whether CNN+re-read beats regex.
2. **OOD layouts:** ledger already held out; add a second held-out family (e.g. rotated title block).
3. **Learning curve:** CNN with 5/10/20/50/100% of templates; with/without GAN patches.
4. **Reader ablation:** RapidOCR vs Tesseract vs both on the full pipeline.
5. **Trust calibration:** reliability plot of low-confidence tags vs actual error.
6. **Real/injected data table** (section 8.3).
7. **Latency table:** seconds/page for each config on your laptop (GPU vs CPU).
8. **Error analysis:** a hand-labelled sample of 30 false positives/negatives categorised (detector miss, wrong class, misread, linking error, rule logic).

### 11.5 Pre-registration (write before running the big evaluation)
- Primary metric: mismatch F1 on held-out templates, per condition, with bootstrap 95% CI over templates.
- Secondary: false-alarm rate on no-mismatch sets; review flags per set; seconds per page.
- Decision rules: a component is "kept on" only if it improves primary metric with CI not overlapping zero difference **and** `broken` rate is near 0.
- Negative results are reported with equal prominence.

---

## 12. Evaluation protocol and metrics

- **Finding match:** a predicted finding matches an expected one iff `(type, subject)` are equal. Subject keys: `B12:depth`, `B12`, or a document id.
- **Mismatch metrics** count only the three mismatch types. Review flags (unit_ambiguity, unresolved_match, revision_unverifiable) are reported as flags-per-set.
- **Precision / recall / F1** pooled over sets; **per-template F1** used for the bootstrap (2,000 resamples, percentile CI, seed 0) because sets within a template are not independent.
- **False-alarm rate** = fraction of no-mismatch sets (clean and unit_variation) that raise a mismatch.
- **Region classifier:** macro-F1, per-class P/R/F1, confusion matrix on val/test/OOD x degradations.
- **Reader:** exact-match on digit strings (and character error rate); `restoration_effect()` gives fixed/broken/unchanged and `broken_rate`.
- **Restoration:** PSNR/SSIM (pixel) *and* downstream `broken` rate (safety). Pixel metrics alone are never reported.
- **Fact-level F1** (extension): compare extracted (doc, ID, property, value) tuples to the generator's oracle facts; helps separate extraction errors from rule errors.
- **Statistics hygiene:** report n, CI, seed; no cherry-picking conditions; no tuning on test/OOD; threshold choices made on val only.
- **Reproducibility:** every number in the report comes from a CSV written by a script; `make_results_md.py` builds `docs/RESULTS.md`; rule 11 forbids hand-typed numbers.

---

## 13. MCP server design and security

### 13.1 Why MCP here
MCP lets an AI assistant (Claude Desktop, Antigravity, etc.) call our pipeline as tools, so "check these three PDFs" becomes a conversation
while the *deterministic work stays in our code*. The server is a thin wrapper over `workflow.py`.

### 13.2 Tool list (13)
`ping`, `normalize_component_id`, `detect_mismatches(facts)`, `list_data_files`,
`ingest_document(path, run_id?)`, `preprocess_page(run_id, doc_id, method)`, `classify_regions(run_id, doc_id, classifier)`,
`restore_patch(run_id, doc_id, bbox, method)`, `generate_augmentation(run_id, kind, severity, doc_id, n)`,
`extract_facts(run_id, classifier)`, `build_graph(run_id)`, `detect_run_mismatches(run_id, ...)`, `generate_report(run_id)`.

### 13.3 Security checklist (mapped to the sources in 5.5)
| Risk | Mitigation in code | Test |
|---|---|---|
| Path traversal | all paths via `core/security.resolve_inside(DATA_DIR, ...)` with suffix allow-list | `test_core`, `test_mcp` |
| Shell injection | no tool takes a command; no `subprocess` in tools | code review rule 14 |
| Guessable handles | `run_id` = 12 hex random; validated by regex before use; never a path | `test_report::test_run_id_cannot_be_a_path` |
| Handle != auth | single-user local tool; document that multi-user needs per-user binding | docs |
| Arbitrary file types | PDFs only for ingest (magic bytes `%PDF` checked in app upload) | `test_app` |
| Network exposure | HTTP bound to 127.0.0.1; default transport stdio | `server.py` |
| SSRF | tools make no outbound HTTP | review |
| Tool poisoning / rug pull | tool descriptions are static strings in repo; add a hash of the tool list to CI | TODO |
| Resource exhaustion | add per-call timeout and max pages/size (TODO: limit 50 MB per PDF, 20 pages) | TODO |
| Logging | add structured log of each tool call (name, args, duration), no content | TODO |
| Model hallucination of paths | tools return only paths under `runs/<id>/` | tests |

### 13.4 Packaging
`python -m specmismatch.mcp_server.server` (stdio). Add a `claude_desktop_config.json` / Antigravity MCP snippet to the README.
`scripts/mcp_smoke_client.py` is the end-to-end smoke test.

---

## 14. UI and evidence report

### 14.1 Report (`report.py`) — one self-contained HTML file
- Banner: "For human review. Nothing here is approved or certified."
- Summary chips by finding type; one card per finding with plain-language title, subject, message, and **side-by-side evidence crops**
  with the exact box outlined, extracted text, confidence, document and page.
- "Check the reading" tag when confidence < 0.6 or reader disagreement.
- "Limits of this run" list from pipeline warnings (e.g. no register supplied).
- Accessibility: semantic headings, alt text, visible focus, light/dark by `prefers-color-scheme`, responsive grid, no external assets.
- Design choices: a quiet engineering-sheet look (neutral cool paper, ink text, one magenta "revision-cloud" accent used only for boxes and the banner rule); serif title, system sans body.

### 14.2 Streamlit app
Upload PDFs -> "Check documents" -> findings list -> download report -> inline preview. Everything local. Option to use the CNN classifier when `models/cnn.pt` exists.
To add (v2): per-finding "mark as reviewed/false alarm" saved to a CSV so the team can measure human-confirmed precision.

### 14.3 UX copy rules
Plain verbs, sentence case; failure messages say what happened and what to do; never say "approved", "verified correct", "compliant".

---

## 15. Repository layout and engineering rules

```
src/specmismatch/
  core/        schemas, units, entities, rules, graph, splits, metrics, security   (pure logic)
  synthetic.py spec generator, variants, oracle facts
  render/      layout, pdf, raster, validate, labels, dataset, degrade
  preprocess.py parse.py ocr.py extract.py pipeline.py workflow.py report.py store.py
  ml/          patches, cnn, autoencoder, gan
  restore/     docdiff wrapper
  mcp_server/  server.py (thin)
third_party/docdiff/   vendored MIT code + NOTICE.md
scripts/       train_*, evaluate_*, ocr_*, docdiff_experiment, restoration_compare, gan_experiment, make_results_md
app/           streamlit_app.py
config/        default.yaml
docs/          PROJECT, RESEARCH, RESULTS (generated), MASTER_PLAN (this)
tests/         pytest (162 passing)
```
Rules (`AGENTS.md`): contracts first; logic in `core/`; tests before logic; ground truth from generator; no model-made values; restoration never replaces originals;
no flips; never guess; fixed seeds; template-level splits; no hand-typed numbers; zero-cost; pin dependencies; MCP v2 `MCPServer`; path security; viva notes after each module.

Licences: avoid AGPL (PyMuPDF, Albumentations-X, Ultralytics) unless the whole project is AGPL; DocDiff MIT; check RapidOCR/model licences before publishing.

---

## 16. Team roles and ten-week schedule

### 16.1 Roles (3 people)
| Role | Owns | Daily artefacts |
|---|---|---|
| A — Data & evaluation lead | synthetic generator, real-data collection/annotation, `evaluate_all`, statistics, RESULTS | CSVs, error-analysis sheet |
| B — Vision/ML lead | CNN, AE/DAE/VAE, GAN, DocDiff experiments, training runs on the GPU laptop | model files, training logs, learning curves |
| C — Systems & product lead | pipeline linking, MCP server, Streamlit/report, security, packaging, docs/demo | working demo, MCP config, README |
Everyone: writes the viva notes for what they build; reviews each other's PRs; runs the full test suite before merging.

### 16.2 Schedule (adjust to your deadline; week 0 = now)
| Week | Goal | Exit criterion |
|---|---|---|
| 0 | Set up the repo on all three laptops; run tests; read PROJECT/AGENTS/RESEARCH | `pytest` passes on each laptop; benchmark JSON saved |
| 1 | Reproduce all existing results on GPU laptop (README order); regenerate dataset | `docs/RESULTS.md` regenerated with GPU timings |
| 2 | Degradation-mixed CNN training; calibration; per-class confusion matrices | noise3/lowcontrast3 macro-F1 re-measured; decision on threshold |
| 3 | GAN experiment (full), `cnn_gan.pt` (Config E) | GAN table + sample grids + honest conclusion |
| 4 | Restoration redo: tile-scale DocDiff, DAE with blur, OCR-in-the-loop gating, Tesseract as reader | `broken` table by method/condition |
| 5 | Real-data collection + annotation (A) in parallel with layout-agnostic linker (C) | 20+ annotated real sets; linker v2 tests |
| 6 | Full ablation (6 templates/split, 4-6 conditions); fact-level F1; trust calibration | `reports/ablation_main` final; plots |
| 7 | Real/injected evaluation (Table R2); error analysis of 30 failures | categorised error table |
| 8 | MCP hardening (limits, logging, tool-hash), UI polish, reviewer-mark feature | security checklist all green |
| 9 | Report writing, figures, demo video script, viva Q&A rehearsal | draft report |
| 10 | Freeze; final run from clean clone; tag release; submit | reproducible from README |

Buffer: weeks 5 and 7 are the riskiest (real data). If real data stalls, shrink to 10 sets and say so.

---

## 17. Compute plan (i7-11800H, 32 GB RAM, RTX 3050 Ti 4 GB)

- 4 GB VRAM is enough for: the small CNN (batch 256), AE/DAE/VAE (48x160), DCGAN (32x96), DocDiff init/full on 128-256 px tiles (batch 1-4).
  Not enough for: PaddleOCR-VL-class VLMs or large diffusion models. Do not plan on them.
- Use `torch.cuda.amp` for training; set `num_workers=0` on Windows if dataloader issues appear; pin torch to the `cu124` build you already have.
- Expected times on your GPU (estimates, **[to verify]** by running `scripts/benchmark.py`): CNN 10-12 epochs ~2-5 min; AE/DAE/VAE ~5-10 min each;
  GAN 30 epochs ~15-30 min; restoration comparison ~10 min; ablation dominated by RapidOCR detection (~5 s/page CPU) -> 1-2 h for the big run.
  The cloud sandbox had 2 CPU cores and took hours; your laptop will be much faster.
- Cache detector outputs (already keyed by pixel hash) and reuse across configs; run configs in separate processes if RAM allows.
- Keep every run's seed, git commit, config and CSV together (`reports/<run>/`).

---

## 18. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Synthetic results do not transfer to real drawings | High | High | Real/injected table; layout-agnostic linker; honest scope statement |
| CNN not better than regex | Already seen | Medium | Report as comparable; show robustness/OOD or non-text value; do not oversell |
| Restoration harms digits | Already seen | Low (it is a finding) | Default OFF; report `broken`; preview-only |
| GAN shows no gain | Likely | Low | Pre-registered null result; frame as risk-aware augmentation |
| OCR licence/model terms unclear | Medium | Medium | Verify RapidOCR + models licences; fall back to Tesseract |
| Detector misses small text on large sheets | Medium | High | Tiling at higher DPI; detector threshold sweep; second detector |
| Linking errors on new layouts | High | High | Learned pairwise linker; error analysis; unresolved -> flags not guesses |
| Over-flagging causes alarm fatigue | Medium | Medium | Report flags/set; ranking by trust; reviewer-mark feature |
| MCP misuse (path/shell) | Low | High | Allow-list paths, no shell, localhost, limits, logging |
| Team time overruns | High | Medium | Weekly exit criteria; cut order: GAN full run -> diffusion tiles -> real set size |
| AI-agent drift (edits break contracts) | Medium | Medium | AGENTS.md rules, 162 tests, DECISIONS.md for contract changes |
| Plagiarism/"first" claims | Low | High | No "first" claims; cite all sources; vendored code credited |

---

## 19. Viva / demo preparation

### 19.1 Five-minute demo script
1. Upload `Drawing.pdf`, `Schedule.pdf`, `Register.pdf` of a dimension-conflict set.
2. Show the finding: B02 depth 600 mm (Drawing) vs 700 mm (Schedule), both crops boxed, confidences visible.
3. Upload a clean set: "No potential mismatches were flagged. This is not an approval."
4. Show the unit-variation set: it does **not** raise a false mismatch because normalisation is on; flip normalisation off to show A_exact's false alarms.
5. Show MCP: ask an assistant to run `extract_facts` then `generate_report`.
6. Show the restoration page: original vs DAE vs DocDiff crops and the `broken` table — "this is why restoration is off by default".

### 19.2 Likely examiner questions (answer in your own words)
1. *Why not just use ChatGPT/GPT-5/Claude on the PDFs?* Zero-cost/local rule; benchmarks show relation reasoning is weak and costs vary; we use models for reading, code for logic; evidence is verifiable.
2. *Where does deep learning actually help?* Region classification robustness, OOD behaviour, noise handling, the safety measurements; and where it doesn't (restoration) — we measured it.
3. *Why is regex better than your CNN?* On clean synthetic text the detector reads text well; the CNN's role is robustness and non-text classes; here's the harder-condition table.
4. *What is a GAN doing in an engineering tool?* Only line-work texture for training; numbers are drawn by the renderer; screened samples; result reported either way.
5. *Why a DAE and a VAE?* DAE learns to remove corruption; VAE gives a latent/anomaly view; we measured both; VAE harms OCR.
6. *What does diffusion add?* A pretrained restorer; we tested it as a risk; it distorted numerals; the authors also list distorted characters as a limitation.
7. *How do you know it generalises?* Template-level splits, a held-out layout family, and the separate real/injected table.
8. *What if OCR misreads 600 as 800?* Two-engine disagreement lowers confidence and tags the finding for manual check; no silent correction.
9. *How is the MCP server secured?* Path allow-list, no shell, random run ids, localhost, limits, logging.
10. *What are the limits?* Single page, beam schedules only, synthetic-heavy, layout-specific linker.
11. *What is the F1 and how is it computed?* `(type, subject)` match, per-template bootstrap CI.
12. *Why do you need a revision register?* Without it, revisions are unverifiable; we never infer by date.

### 19.3 Viva notes per module
Each module has 5 plain-language lines in `STATUS.md`; extend them as you work (rule 15).

---

## 20. Sources

Papers and pages consulted for this plan (fetched or searched on 2026-11-24):
- AECV-Bench: Benchmarking Multimodal Models on Architectural and Engineering Drawings Understanding — https://arxiv.org/abs/2601.04819
- LED-BENCH: A Benchmark for Large-format Engineering Drawing Understanding — https://arxiv.org/abs/2610.19571
- Enginuity: A Dataset and Benchmark for Vision-Language Understanding of Engineering Diagrams — https://arxiv.org/abs/2606.03410
- PaddleOCR-VL: Boosting Multilingual Document Parsing via a 0.9B Ultra-Compact Vision-Language Model — https://arxiv.org/abs/2510.14528
- DocDiff: Document Enhancement via Residual Diffusion Models — https://arxiv.org/abs/2305.03892
- DocRevive (document text restoration with language and diffusion models) — https://arxiv.org/abs/2604.10077
- MCP Security Best Practices (spec version 2026-07-28) — https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices.md
- OWASP MCP Security Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html
- Our own measurements: `docs/RESEARCH.md`, `docs/RESULTS.md`, `reports/*.csv`.

Titles seen in search but **not read** (read before citing): Enginuity-adjacent works on multi-view drawing VLM frameworks, drawing-annotation-to-CAD mapping,
diagram topology extraction (Knossos/Ariadne), NAF-DPM document enhancement diffusion model (arXiv 2404.05669).

---

## 21. Appendix A — Exact commands in order

Run from the repo root in an activated venv (PowerShell on Windows 11).

```powershell
# 0. Setup (once)
py -3.12 -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -e ".[dev,mcp,ui,vision,ml]"
# torch: keep your CUDA build (2.6.0+cu124). Tesseract must be on PATH.
python -m pytest -q                      # expect all green (162 tests in the sandbox)
python scripts/benchmark.py              # save reports/benchmark_<host>.json

# 1. Data
python scripts/generate_dataset.py --out data/synthetic      # ~4 s, validates labels

# 2. Research reproduction (optional but recommended once)
python scripts/ocr_bakeoff.py --data data/synthetic --out reports/ocr_bakeoff.csv
python scripts/ocr_ensemble.py --data data/synthetic
python scripts/evaluate_gate.py --data data/synthetic --templates-per-split 20
python tools/fetch_docdiff.py            # downloads init.pth, denoiser.pth to models/docdiff
python scripts/docdiff_experiment.py --data data/synthetic

# 3. Train (GPU) — order matters
python scripts/train_cnn.py --data data/synthetic --out models/cnn.pt --epochs 12 --report reports/cnn_eval_hn.csv
python scripts/train_ae.py  --data data/synthetic --out models --epochs 15 --report reports/ae_eval.csv
python scripts/restoration_compare.py --data data/synthetic --models models --weights models/docdiff
python scripts/gan_experiment.py --data data/synthetic --cnn models/cnn.pt --out models --epochs 30
python scripts/train_cnn.py --data data/synthetic --out models/cnn_gan.pt --extra models/gan_extra.npz --report reports/cnn_eval_gan.csv

# 4. Final ablation and results document
python scripts/evaluate_all.py --data data/synthetic --models models --templates-per-split 6 `
       --conditions clean,blur3,lowcontrast3,noise3 --out reports/ablation_main
python scripts/make_results_md.py        # writes docs/RESULTS.md

# 5. Use it
streamlit run app/streamlit_app.py
python scripts/mcp_smoke_client.py
python -m specmismatch.mcp_server.server                      # stdio MCP server
```

Troubleshooting: if RapidOCR is slow on first call it downloads nothing (models ship in the wheel); if `tesseract` is not found, add its folder to PATH;
if CUDA is unavailable the scripts fall back to CPU automatically; if tests time out, close other heavy processes (CPU contention was the cause of earlier timeouts).

---

## 22. Appendix B — Detailed build backlog (tasks you can hand to an AI agent)

Each task = goal, files, acceptance test. Give the agent `AGENTS.md`, this file and the task only.

### B1. Degradation-mixed CNN training
- Files: `ml/patches.py` (add `degradation="mixed"` that samples a kind/severity per patch), `scripts/train_cnn.py`.
- Accept: noise3 and lowcontrast3 macro-F1 on val improve by >= 0.05 absolute or the report states they did not; clean/blur macro-F1 does not drop by more than 0.01; new test in `tests/test_cnn.py`.

### B2. Probability calibration and confidence routing
- Files: `ml/cnn.py` (temperature scaling fit on val), `pipeline.py` (`min_class_prob` per class).
- Accept: expected calibration error reported; patches below threshold become `other` with a warning; test with a synthetic miscalibrated model.

### B3. Image-quality estimator for preprocessing choice
- Files: `preprocess.py` (`estimate_quality(img) -> {blur, contrast, noise}`), `pipeline.py` option `auto_preprocess`.
- Accept: on degraded crops, auto choice reaches >= the best fixed variant's exact-match minus 0.02; test with synthetic blur/contrast.

### B4. Layout-agnostic linker (learned pairwise scorer)
- Files: new `link.py` + `scripts/train_linker.py`; features = relative dx, dy, width ratio, same-row flag, class pair; model = small MLP or gradient boosting (scikit-learn).
- Data: generator already provides which dimension belongs to which beam; add a flag to emit negatives.
- Accept: on held-out families (incl. ledger) linking accuracy >= rule-based; unresolved links produce `unresolved_match`, not a guess.

### B5. Multi-page and tiling
- Files: `pipeline.py` (`pages: int | None`), `render/raster.py` (`tile(img, size=2048, overlap=128)`), merge boxes with NMS.
- Accept: a synthetic A1-size sheet (generate with larger page) yields the same facts as the A3 version; test for tile seam duplicates.

### B6. Reviewer feedback loop
- Files: `app/streamlit_app.py`, `store.py` (`feedback.csv`: finding_id, verdict, note, reviewer, timestamp).
- Accept: human-confirmed precision computed by a script; feedback never edits findings.

### B7. MCP hardening
- Files: `mcp_server/server.py`, `workflow.py`.
- Add: max PDF size (50 MB), max pages (20), per-call timeout, structured call log (no document content), `additionalProperties:false` verified for all tool schemas, a hash of the tool list written to `docs/tool_manifest.sha256` and checked in a test.
- Accept: tests for oversize file, traversal, wrong suffix, unknown run id, schema extra fields rejected.

### B8. Real-data adapter
- Files: `scripts/import_real.py` (reads `data/real/SOURCES.csv` + annotation CSV, produces the same `manifest.csv`/labels JSON as the synthetic set with `split="real"`).
- Accept: `evaluate_all.py --data data/real` works unchanged; table R2 generated.

### B9. Fact-level evaluation
- Files: `core/metrics.py` (`fact_prf`), `scripts/evaluate_all.py` (adds fact F1 columns).
- Accept: unit tests with hand-made fact lists; ablation CSV includes `fact_f1`.

### B10. Error-analysis tooling
- Files: `scripts/error_report.py` writes an HTML contact sheet of false positives/negatives with crops and a category dropdown (saved to CSV).
- Accept: 30 cases categorised; summary table into RESULTS.

### B11. Optional local VLM third opinion (experimental, off by default)
- Files: `ocr.py` new `VlmEngine` behind an extra `[vlm]`; prompt = "Read the digits in this image. Reply with digits only."
- Accept: disagreement rate vs primary reader reported; never changes `value`; only adds a flag. Skip if it needs more than 4 GB VRAM.

### B12. Packaging and CI
- Files: `.github/workflows/test.yml` (CPU tests only), `pyproject.toml` pins, `README` badges, `scripts/make_release.sh`.
- Accept: green CI from a clean clone; `pip install -e .[dev]` works on Python 3.11 and 3.12.

Prompt template for an agent session:
> Read `AGENTS.md`, `STATUS.md`, `DECISIONS.md` and `docs/MASTER_PLAN.md` section {n}. Do task {Bk} only. Write the test first. Run `python -m pytest -q`.
> Update `STATUS.md` with 5 plain-language lines. Do not change `core/schemas.py` or tool names.

---

## 23. Appendix C — Final report outline (aim ~40 pages)

1. Abstract (150 words): problem, approach, three headline numbers, one limitation sentence.
2. Introduction: motivation (section 2), contributions (list of what is *measured*, not "novel"), scope.
3. Related work: engineering-drawing benchmarks (AECV-Bench, LED-BENCH, Enginuity), document parsing (RapidOCR, PaddleOCR-VL, Tesseract), restoration (DocDiff, DocRevive), safe use of generative models; position honestly.
4. Problem formulation: mismatch types, data contracts, never-guess policy.
5. System: architecture figure, each stage, MCP design, UI.
6. Data: synthetic generator, splits, degradations, real/injected set with licences.
7. Methods: preprocessing, CNN + augmentation, readers and verifier, AE/DAE/VAE, GAN, DocDiff.
8. Experiments: pre-registered protocol, configs A-F, metrics, statistics.
9. Results: tables R1 (synthetic), R2 (real/injected), restoration safety table, GAN table, latency table, calibration plot.
10. Error analysis: 30 categorised failures with crops.
11. Security and ethics: MCP checklist, no certification, privacy of drawings, licences.
12. Limitations and future work (single page, rule-based linking, synthetic bias, small samples).
13. Conclusion (what is proven, what is not).
Appendices: reproduction commands, config files, viva Q&A, tool list, licence table.

Figures to prepare: architecture diagram; example finding with boxed crops; CNN confusion matrices (clean vs noise3); DAE before/after grid; GAN raw vs real grid; restoration `fixed` vs `broken` bar chart; ablation F1 with CIs; latency bars.

---

## 24. Appendix D — Configuration reference (`config/default.yaml`)

| Key | Default | Meaning |
|---|---|---|
| seed | 0 | global seed |

Note: `config/default.yaml` is partly stale (it still lists `ocr.engine: tesseract`, `gan_patch_size: 64`, `crop_size: 128`; the code uses RapidOCR, 32x96 GAN patches). Task: make the YAML the single source of truth.

| dpi | 200 | pipeline raster DPI |
| patch_size | 32x96 | CNN input |
| ae_size | 48x160 | AE/DAE/VAE input (code constant, not yet in the YAML) |
| split_ratios | 0.70 / 0.15 / 0.15 over non-held-out templates; every `ledger` template goes to `ood` | `core/splits.py` |
| min_class_prob | 0.0 | below -> `other` (raise after calibration) |
| verify | false | Tesseract second opinion |
| restorer | none | dae / vae / docdiff-init (never default) |
| low_conf_threshold | 0.6 | UI "check the reading" tag |
| bootstrap | 2000 | CI resamples |

---

## 25. Appendix E — Test inventory and what each protects

| Test file | Protects |
|---|---|
| `test_core` | schemas, ID/unit normalisation, rules incl. adversarial cases, graph, splits/leakage, security paths |
| `test_render` | PDF generation determinism, label validation, dataset integrity |
| `test_degrade` | degradations deterministic, bbox transforms |
| `test_parse`, `test_extract` | dimension/revision parsing; geometry linking into facts |
| `test_ensemble` | two-engine disagreement caps confidence, never corrects |
| `test_docdiff` | DocDiff wrapper shape/dtype, determinism |
| `test_cnn` | CNN train/eval/save/load, augment has no flips |
| `test_generative` | DAE reduces error, VAE runs, restorer keeps crop size, GAN shapes and screening |
| `test_report` | report is self-contained, HTML-escaped, states human review; run-id cannot be a path |
| `test_mcp` | tools registered; detect via MCP; traversal rejected |
| `test_app` | Streamlit loads; non-PDF upload rejected |
Add before the final run: `test_pipeline` (end-to-end on one generated set, marked slow), `test_tool_manifest`, `test_limits`.

---

## 26. Appendix F — Error-analysis template

For each of ~30 failures record: `sample_id, config, condition, expected, predicted, category, note`.
Categories: (1) detector miss, (2) detector merge/split, (3) wrong region class, (4) misread digit, (5) wrong linking (beam <-> dimension),
(6) wrong property (width/depth), (7) rule logic, (8) unit handling, (9) generator edge case, (10) other.
Then count by category and condition; the biggest bars drive the next iteration. Put the table in the report.

---

## 27. Appendix G — Ethics, privacy, licensing

- Drawings can be confidential; the system runs locally and sends nothing out. State this in the README and UI.
- Do not upload client/employer drawings to any cloud tool while developing; use synthetic or openly licensed samples.
- Keep `data/real/SOURCES.csv` with licence and URL; do not redistribute drawings whose licence forbids it.
- Credit vendored/used projects: DocDiff (MIT), RapidOCR and its models, Tesseract (Apache-2.0), OpenCV (Apache-2.0), PyTorch (BSD-style), ReportLab (BSD), pypdfium2, pdfplumber (MIT), NetworkX (BSD), Streamlit (Apache-2.0), MCP SDK. **[to verify each licence line before publishing]**.
- Wording: findings are "potential inconsistencies for human review"; the tool is a research prototype, not a substitute for engineering review.
- If an AI assistant helped write code or text, disclose it according to your institution's policy.

---

## 28. Appendix H — Glossary

- **Provenance:** where a fact was read from (document, page, rectangle, reader, confidence).
- **Fact:** one extracted statement, e.g. "B02 depth is 600 mm in Drawing.pdf".
- **Finding:** a flagged disagreement or review flag built from facts.
- **Hard negative:** an example that looks like a positive but is not (e.g. a title line in the "other" class).
- **OOD:** out-of-distribution; our `ledger` layout family never seen in training.
- **DAE / VAE:** denoising autoencoder / variational autoencoder.
- **DCGAN:** deep convolutional GAN.
- **DocDiff:** pretrained residual-diffusion document enhancement model.
- **Broken rate:** fraction of crops read correctly before restoration and wrongly after.
- **Macro-F1:** mean of per-class F1 scores.
- **Bootstrap CI:** confidence interval from resampling templates with replacement.
- **MCP:** Model Context Protocol, a standard for exposing tools to AI assistants.
- **Review flag:** a finding that asks a person to look because the system refused to guess.

---

## 29. Appendix I — Decision log summary (why we chose what we chose)

| Decision | Alternative | Reason |
|---|---|---|
| Deterministic rules | LLM judges consistency | Testable, explainable, zero hallucination risk |
| RapidOCR primary + Tesseract verifier | single engine | Best measured accuracy + independent check |
| Per-crop re-read | whole-page VLM | Local, cheap, matches crop-wins finding in LED-BENCH |
| Restoration off by default | always restore | Measured harm; authors' own caveat |
| GAN for line-work only | GAN for text | Prevents invented values |
| Template-level splits | random patch splits | Avoid leakage from near-identical documents |
| CSV experiment tracking | MLflow/DVC | Simplicity for 3 people |
| Synthetic first, real second | real only | Exact ground truth, then honest transfer test |
| pypdfium2 | PyMuPDF | AGPL licence risk |
| `MCPServer` v2 | FastMCP v1 | Current SDK; pin `mcp>=2.0,<3` |

---

## 30. Appendix J — "If we only have two weeks" cut plan

Must keep: pipeline + rules + report + MCP basic tools + Streamlit; CNN with hard negatives; A/B/F configs; restoration safety table; 5-line viva notes.
Can cut: full GAN run (report the code and an honest "not run"), DocDiff tile experiment, real-data set beyond 10 samples, VLM third opinion, tiling.
Never cut: tests, the "human review only" framing, honest limitations, reproducible commands.

---

*End of plan. Update this file whenever a decision changes; record the change in `DECISIONS.md`.*
