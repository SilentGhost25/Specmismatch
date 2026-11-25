# ConstructGraph Pro (SpecMismatch AI)

Multi-document engineering consistency, CAD/PDF blueprint verification, and automated remediation platform for structural framing plans, architectural floorplans, beam schedules, BOQs, and revision registers.

> **New to this repo?** See **[INSTALL.md](INSTALL.md)** for the complete step-by-step clone, Git LFS, Python, Node.js, and verification guide.

---

## Quick Start

```powershell
git clone https://github.com/Prince649294u83/SpecMismatch.git
cd SpecMismatch
git lfs pull

py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e . --no-deps

cd frontend && npm install && cd ..
python run.py
```

- **Studio UI:** http://localhost:5173
- **FastAPI Backend & OpenAPI Docs:** http://localhost:8000/docs

---

## Included Assets
- **`src/specmismatch/`** — Core deterministic verification engine, `PyMuPDF` vector FastPath, `ezdxf` CAD parser, architectural floorplan checks (`arch_checks.py`), Shapely egress & polygon checks, PDF redline/cloud patcher (`pdf_patcher.py`), persistent local key vault, and FastAPI server.
- **`frontend/`** — React 19 + TypeScript + Tailwind Studio Workbench with `react-resizable-panels`, `CADAnnotationOverlay` (scalloped revision clouds, elbow leaders, witness ticks, hatching), `cmdk` (`Ctrl+K`), `@tanstack/react-table`, D3 Knowledge Graph, Takeoff/CO2e/What-If Lab, DIQA Forensics Lab, and DuckDB SQL explorer.
- **`data/`** — Included training & benchmark datasets (`synthetic/`, `golden_unseen_holdout/`, `full_blueprints/`, `external_vector/`, `models/`).
- **`models/`** — Pretrained PyTorch weights (`cnn.pt`, `cnn_gan.pt`, `ae.pt`, `dae.pt`, `vae.pt`, `denoiser.pth`, `init.pth`, `gan_extra.npz`) tracked via Git LFS.
- **`tests/` & `scripts/`** — 186-test pytest suite, blind unseen holdout evaluator, synthetic/full-blueprint generators, and MCP smoke client.

---

## Verification Commands

```powershell
python -m pytest tests -q
python scripts/evaluate_unseen_holdout.py
npm --prefix frontend run build
```

This is a research and engineering review tool. Findings are flagged for human technical review and do not constitute a licensed PE design certification.
