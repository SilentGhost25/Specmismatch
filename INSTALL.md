# Installation & Quick-Start Guide (ConstructGraph Pro / SpecMismatch AI)

Follow these exact steps to clone the repository, pull the pretrained model weights and datasets, and run the full backend + React studio workbench locally.

---

## 1. Prerequisites
- **Git** & **Git LFS**: Install Git and run `git lfs install` once.
- **Python 3.11+** (recommended `3.11` or `3.12`)
- **Node.js 18+** & **npm** (for the React + Vite frontend)
- *(Optional)* **Tesseract OCR** added to `PATH` (only needed if running raster OCR fallback tests; born-digital vector CAD/PDFs work without it)

---

## 2. Clone Repository & Pull Datasets / Models

```powershell
git clone https://github.com/Prince649294u83/SpecMismatch.git
cd SpecMismatch
git lfs pull
```

> `git lfs pull` downloads the pretrained weights in `models/` (`cnn.pt`, `cnn_gan.pt`, `ae.pt`, `dae.pt`, `vae.pt`, `denoiser.pth`, `init.pth`, `gan_extra.npz`).  
> All training & evaluation datasets (`data/synthetic/`, `data/golden_unseen_holdout/`, `data/full_blueprints/`, `data/external_vector/`) are included directly in the repository.

---

## 3. Python Environment & Dependencies

```powershell
# Create & activate virtual environment (Windows PowerShell)
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install all pinned dependencies + editable package
pip install -r requirements.txt
pip install -e . --no-deps
```

*(macOS / Linux alternative: `python3.11 -m venv .venv && source .venv/bin/activate`)*

> **GPU Users (Optional):** `requirements.txt` installs PyTorch. If you have an NVIDIA CUDA GPU and want CUDA-accelerated training/benchmarking, install the matching CUDA wheel from https://pytorch.org/get-started/locally/.

---

## 4. Frontend Dependencies

```powershell
cd frontend
npm install
cd ..
```

---

## 5. Run the Full Application

Launch both the **FastAPI Backend (`:8000`)** and **React Studio UI (`:5173`)** with one command:

```powershell
python run.py
```

Open your browser at **http://localhost:5173** (API docs at **http://localhost:8000/docs**).

---

## 6. Configuring AI Providers (Optional)

By default, ConstructGraph Pro runs **100% air-gapped & offline** using the local deterministic engine + ONNX/PyTorch models.  
To enable cloud LLM narrative synthesis (**Groq**, **NVIDIA NIM**, or **Google Gemini**):
1. Click the **AI Provider / ⚙ Settings** button in the top-right header.
2. Select your provider, paste your own API key, click **Test Connection**, and click **Save & Persist to Vault**.
3. Your key is stored locally in `data/.provider_vault.json` (git-ignored) and persists across restarts.

---

## 7. Verify Everything Works

```powershell
# Full unit & API integration suite (186 tests)
python -m pytest tests -q

# Blind Golden Unseen Holdout Evaluation (6/6 challenges, 0.000% leakage)
python scripts/evaluate_unseen_holdout.py

# Frontend TypeScript & Vite production build check
npm --prefix frontend run build
```
