# SpecMismatch AI - project contract

Read this before changing anything. Changes to sections 2-4 must be logged in `DECISIONS.md`.

## 1. What this is

Compares a structural drawing, a beam schedule and a revision register, and reports **potential**
inconsistencies with page/region evidence for a human to check. It never approves a drawing,
certifies safety, or picks the "correct" value. All data is synthetic or public; nothing is a real
structural design.

Pipeline: PDF ingestion -> OpenCV preprocessing -> CNN region classes -> OCR/fact extraction
-> optional restoration (DAE/VAE/DocDiff) -> graph + deterministic rules -> evidence report.
GAN/DCGAN is a **training-time augmentation experiment only**; it never produces evidence.

## 2. Data contracts (src/specmismatch/core/schemas.py)

`Provenance` -> `Fact` -> `Finding`. The rule engine sees only `Fact`s. Key conventions:

- `Fact.component_id` is the RAW extracted text. Rules normalise it (`core/entities.py`).
- `Fact.unit = None` means "not established". It is never guessed; it yields `UNIT_AMBIGUITY`.
- Unmatchable IDs yield `UNRESOLVED_MATCH`; the values are not compared. OCR confusions
  (I/1, O/0) are not auto-repaired.
- No revision register -> `REVISION_UNVERIFIABLE`. "Newest date wins" is never used.
- Every `Finding` carries evidence facts with doc, page, bbox, confidence and extractor id.

## 3. Rules and configurations

Rule checks (`core/rules.py`): dimension conflict, unresolved reference, revision inconsistency,
plus the no-guessing outcomes above. `RuleConfig(normalize_ids, convert_units)`.

| Config | Meaning |
|---|---|
| A | Raw OCR/PDF text + exact-match rules (`normalize_ids=False, convert_units=False`) |
| B | A + OpenCV preprocessing + CNN region recognition |
| C | B + DAE/VAE restoration (as a checked, optional branch) |
| D | B vs B + DocDiff restoration |
| E | CNN trained with vs without quality-screened GAN variants |
| F | Normalised matching + graph provenance (`RuleConfig()` defaults) |

All configs are evaluated on the same held-out templates. Reported with 95% bootstrap CIs.

## 4. MCP tools (final list, 9)

`ingest_document`, `preprocess_page`, `classify_regions`, `restore_patch(method=dae|vae|diffusion)`,
`generate_augmentation`, `extract_facts`, `build_graph`, `detect_mismatches`, `generate_report`.
Evaluation is a CLI (`scripts/`), not an MCP tool.
Implemented now: `detect_mismatches` plus helpers `ping`, `normalize_component_id`,
`list_data_files`. Each new tool is a thin wrapper over a tested `core` function.
Transport: stdio first; streamable-http bound to 127.0.0.1 if Streamlit needs a persistent link.
No tool may take a shell command or an unrestricted path (`core/security.py`).

## 5. Dataset

- Synthetic generator: 150 templates, 5 layout families (`synthetic.FAMILIES`).
- Variants per template: `clean`, `dimension_conflict`, `unresolved_reference`,
  `revision_conflict`, `unit_variation` (same values in different units: a hard NEGATIVE,
  expected findings = none).
- Splits are by template (`core/splits.py`); one whole family ("ledger") is the OOD test.
- Degradation: blur, Gaussian noise, low contrast, uneven brightness, skew, JPEG; 3 severities.
- External (qualitative only): CAD Technical Drawings, Engineering Drawings AS1100. Verify size,
  licence and counts on the dataset pages before use. They are mechanical, not structural.
- CNN classes: dimension, beam_id, table, revision, linework/symbol, background. No horizontal flips.

## 6. Evaluation rules

- Every number in the report is produced by a script in `scripts/` and saved to `reports/*.csv`.
- Synthetic and external results go in separate tables.
- Restoration safety metric: `restoration_effect()['broken_rate']` (right digit before, wrong after).
  Disable any restoration path whose broken rate is not near zero.
- GAN is kept only if it improves macro F1 on val/OOD; otherwise report the negative result.
- `scripts/evaluate_oracle.py` is a ceiling on oracle facts, not a result about OCR.

## 7. Hardware (team laptop: i7-11800H, 32 GB RAM, RTX 3050 Ti 4 GB, ~100 GB free)

Fine: CNN, AE/VAE, 64x64 DCGAN, OCR, graph. Keep batch sizes small (4 GB VRAM). DocDiff
inference on 128x128 crops is expected to be feasible but is unverified: benchmark it in Session 9
before depending on it. Do not train DocDiff.

## 8. Implementation notes (2026-11-24)

- Label classes written by the renderer: `beam_id`, `dimension`, `revision`, `unit_note`, `table`,
  `linework` (`core.schemas.LabelBox`). Other text is drawn but not labelled; background patches for
  the CNN are sampled from unlabelled areas.
- Boxes are PDF points, origin top-left; rasterise at `dpi` and scale by `dpi/72` (`render/raster.py`).
- Reader policy: RapidOCR primary, Tesseract verifier on `dimension` and `revision`; per-class
  character sets in `parse.WHITELIST`.
- Mismatch metrics count only dimension conflict, unresolved reference and revision inconsistency;
  review flags (unresolved match, unit ambiguity, unverifiable revision) are reported separately.
