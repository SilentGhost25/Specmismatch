# Research log: tools chosen, and what we measured

Everything here was run on the synthetic benchmark in a 2-thread cloud sandbox on 2026-11-23/24.
Accuracy numbers are machine-independent; timings are not (your i7-11800H will be faster).
Raw files are in `docs/results/`. Scripts to reproduce are in `scripts/`.

## 1. Tool decisions

| Need | Decision | Why (what I checked) |
|---|---|---|
| PDF -> image | **pypdfium2** | Permissive licence. PyMuPDF is AGPL-3.0 (read from its package metadata), so I avoided it. |
| PDF text boxes (validation) | **pdfplumber** (MIT) | Gives word boxes in the same top-left point coordinates as our labels. |
| Synthetic PDFs | **ReportLab** | Deterministic output with `invariant=1`; base-14 fonts, no font files to ship. |
| Primary OCR | **RapidOCR** (recognition-only mode) | Best on our data, see section 3. ONNX runtime, no torch or TensorFlow. Check its licence on its repo page before you publish. |
| Verifier / fallback OCR | **Tesseract 5** with `upscale2 + Otsu` + digit whitelist | Strongest on clean dimension strings; weak on blur. Used as a second opinion. |
| Scan realism | **Augraphy** (MIT repo) | Runs under OpenCV 5.x and NumPy 2 (tested). Optional `augraphy_photocopy()`. |
| CNN augmentation | **torchvision v2** + our OpenCV transforms | Albumentations moved to AGPL (AlbumentationsX) and the MIT package is archived. |
| Diffusion restoration | **DocDiff** (MIT, weights are in the repo, ~16 MB each) | Vendored in `third_party/docdiff/` with a CPU-safe patch, see `NOTICE.md`. |
| Engineering-drawing OCR | **eDOCr2** (MIT) | Not adopted: TensorFlow/Keras stack, aimed at mechanical drawings. Possible optional baseline. |
| docTR, PaddleOCR, EasyOCR | **Not tested** | Heavier installs (PaddlePaddle can clash with your torch CUDA build). Add behind `OcrEngine.read` only if RapidOCR fails on real drawings. |
| Experiment tracking | Plain CSV in `reports/` | MLflow/DVC/Hydra add setup cost a 3-person project doesn't need. |

## 2. Synthetic benchmark

150 templates x 5 variants x 3 documents = 2,250 PDFs (28 MB), 5 layout families, `ledger` held out
as the out-of-distribution family. `validate_dataset()` checks every label box against the PDF's
real text (position, extent, no overlaps) and checks the rules reproduce the expected findings
from label-derived facts. Result: no problems. Regenerates in about 4 seconds.

## 3. OCR bake-off (`scripts/ocr_bakeoff.py`, `docs/results/ocr_bakeoff_summary.csv`)

190 crops from held-out templates, 5 readers, 3 resolutions, 6 degradations (severity 3), 8,550 reads.

| Exact-match, all conditions pooled | beam_id | dimension* | revision | unit note |
|---|---|---|---|---|
| RapidOCR | **1.000** | 0.894 | **1.000** | **1.000** |
| Tesseract, no preprocessing, whitelist | 0.620 | 0.946 | 0.914 | 0.959 |
| Tesseract, 2x upscale + Otsu, whitelist | 0.728 | 0.937 | 0.956 | 0.941 |

\*RapidOCR writes `x` as `×`. The raw-text score counts that as wrong, but `parse_dimension_pair`
accepts both and the extracted values were correct (80 of 80 dimension crops in every condition
except blur, see section 4). Judge dimension accuracy by section 4, not this column.

- **Speed:** RapidOCR median 35 ms per crop, Tesseract about 150 ms.
- **Preprocessing matters (the OpenCV concept):** on low-contrast scans Tesseract's dimension
  accuracy goes 0.63 (no preprocessing) to 1.00 (upscale + Otsu); beam IDs go 0.30 to 0.91.
  Under heavy blur the same preprocessing hurts (0.72 down to 0.45). So the best preprocessing is
  condition-dependent and should be chosen and recorded, not applied blindly.
- **Blur:** RapidOCR stays at 1.00 on IDs, revisions and units under blur severity 3.

## 4. Two-engine check on dimensions (`scripts/ocr_ensemble.py`, `docs/results/ocr_ensemble.csv`)

80 dimension crops per condition. Tesseract (upscale + Otsu) verifies RapidOCR.

- In 7 of 9 conditions both engines agreed and were correct on all 80.
- Blur severity 3: 42 of 80 disagreed, and RapidOCR was right in all 42. Skew 3: 1 disagreement, RapidOCR right.
- **Silent errors (both agree and wrong): 0.**
- **Limit:** RapidOCR made no dimension errors in this sample, so I have not shown that the
  verifier catches RapidOCR's mistakes. It only shows the mechanism flags unreliable reads.

`EnsembleEngine` implements this as a flag: on disagreement it keeps the primary text and caps the
confidence at 0.3, so findings built on it are shown as low-confidence. It never "corrects".

## 5. End-to-end gate (`scripts/evaluate_gate.py`, `docs/results/gate_summary.csv`)

Real OCR (RapidOCR) facts into the rules, held-out templates (5 test + 5 OOD), 5 conditions
(clean, blur3, noise3, lowcontrast3, skew3), 50 document sets per condition.

| | mismatch precision | recall | F1 | false-alarm rate on no-mismatch sets |
|---|---|---|---|---|
| Config F (matched IDs and units) | 1.000 | 1.000 | 1.000 | 0.0 |
| Config A (exact match) | 0.02 - 0.05 | 0.87 - 0.93 | 0.04 - 0.09 | 0.7 - 0.9 |

**How to read this, honestly:**
- Config A is a weak baseline **by construction**. The generator writes IDs in different styles
  (`B12`, `B-12`, `B 12`, `b12`) in 25% of documents and has a unit-variation variant, so exact matching
  raises false alarms. That demonstrates why entity matching is needed when documents disagree on
  notation. It does not say how a real baseline performs on real drawings.
- Config F's perfect score is **saturated**: only 10 templates, mild degradations, and region
  boxes taken from the renderer (not detected). Confidence intervals are degenerate (1.0 to 1.0).
  Do not report it as a general accuracy. Harder degradation, more templates (the script's
  `--templates-per-split`) and CNN-detected boxes are what will make this informative.
- Review flags (unresolved ID, missing unit, no register) were 0 per set in these runs.

## 6. Restoration: does it help or harm? (`scripts/docdiff_experiment.py`, `docs/results/docdiff_experiment.csv`)

30 digit-bearing crops, 4 stress conditions beyond severity 3, RapidOCR before and after.
`broken` = read correctly before restoration, wrongly after. DocDiff on CPU, 2 threads.

| Condition | OpenCV denoise+unsharp | DocDiff init (1 pass) | DocDiff full (100 steps) |
|---|---|---|---|
| blur sigma 3 (27/30 correct before) | broke 8 | broke 1 | broke 12 |
| blur sigma 4 (22/30 before) | broke 19 | broke 16 | broke 23 |
| noise sd 50 (28/30 before) | 0 | 0 | 0 |
| blur 2 + noise 25 (22/30 before) | broke 2 | broke 4 | broke 10 |
| Seconds per crop | 0.003 | 0.07 | **7** |

- **Fixed: 0 in every blur condition, for every method; one fix in blur+noise** (OpenCV and DocDiff full, one each).
  The restorers never rescued a misread number here and often corrupted a correct one.
- DocDiff full diffusion was the worst on harm (up to 77% of crops broken at sigma 4) and about 100x
  slower than the single-pass predictor.
- **Per the project rule, restoration stays off by default.** It remains available only as a
  previewed, checked branch with the original always kept.
- **Limits:** 30 crops, one OCR engine, tiny crops (about 30x100 px) versus DocDiff's 128 px
  document training crops, and the OCR was already robust on the unrestored crops, leaving little
  to fix. This is a negative result for *this setup*, not a verdict on DocDiff. Worth re-running
  on your GPU with whole-page tiles, more crops and a weaker OCR engine (Tesseract) as the reader.
- The `correct_before/after` columns in the saved CSV compare raw text (so `×` counts as wrong). The
  script now uses digits; `fixed`, `broken` and `broken_rate` were always digit-based and are unaffected.

## 7. What this changes in the plan

1. Use RapidOCR as the reader, Tesseract as verifier. Keep per-class character sets.
2. Treat restoration (DAE, VAE, DocDiff) as an experiment with a likely negative outcome. The
   deliverable is the measured harm rate, which is a legitimate finding.
3. The CNN's practical job is region classes (so the right OCR config runs on the right crop) and
   proposing the boxes the pipeline currently takes from the renderer.
4. Evidence is only informative once degradation is harsher than severity 3 and boxes are detected.
