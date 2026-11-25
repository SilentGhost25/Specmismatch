# Instructions for coding agents (Antigravity, Claude Code, others)

Start every session by reading `PROJECT.md`, `STATUS.md` and `DECISIONS.md`. Then do one task.

## Rules

0. **IRON-CLAD ACTIVE WORKSPACE RULE**: ALL file modifications, code additions, tests, scripts, configurations, models, reports, and command executions MUST be strictly performed in `E:\Projects\specmismatch\specmismatch2\specmismatch`. The legacy workspace `E:\Projects\specmismatch\specmismatch` has been permanently ABANDONED. Never write files or execute tasks in the legacy directory.
1. Contracts first. Do not rename or change fields in `core/schemas.py`, the tool names, or the
   folder layout without adding an entry to `DECISIONS.md` and updating every caller.
2. Logic lives in `src/specmismatch/core/` as plain functions. `mcp_server/` and `app/` are thin
   wrappers. No business logic in them.
3. Write the test first for anything deterministic. `python -m pytest -q` must pass before you
   finish. Add a test for every bug you fix.
4. Ground truth comes from the synthetic generator. Check modules against it; do not eyeball.
5. Never let a model produce engineering values. GAN output is texture/linework only; text and
   dimensions are drawn by the deterministic renderer.
6. Restoration (DAE/VAE/DocDiff) never replaces the original. Always keep the original crop and
   report `restoration_effect()`.
7. No horizontal flips or other augmentations that change meaning of text or numbers.
8. Never guess: missing unit, unmatched ID, missing register -> emit the matching Finding type.
9. Seeds are fixed. Each experiment has a config in `config/` and writes CSVs to `reports/`.
10. Template-level splits only. Call `assert_no_leakage` in any data loader.
11. Do not hand-type numbers into the report; generate them with scripts.
12. Zero-cost policy: no paid APIs, hosting or services. Local inference only.
13. Pin new dependencies in `pyproject.toml`. Python 3.11. MCP SDK is v2 (`MCPServer`, not FastMCP).
14. Security: MCP tools accept no shell commands and no paths outside `data/` (use
    `core/security.resolve_inside`).
15. After finishing, update `STATUS.md` and write 5 plain-language lines on what the module does and
    why, so a student can explain it in a viva.
16. Restoration stays off by default. Never enable it in the pipeline without a measured
    `broken_rate` near zero (docs/RESEARCH.md section 6).
17. Read `docs/RESEARCH.md` before changing OCR, preprocessing or restoration choices.

18. The CNN needs detector hard negatives (`--det-negatives`); without them it labels titles as data fields.
19. Run the long training scripts on the team GPU (README order); the cloud sandbox had 2 CPU cores.

## Commands

    python -m pytest -q
    python scripts/benchmark.py
    python scripts/evaluate_oracle.py
    python scripts/mcp_smoke_client.py
    python scripts/generate_dataset.py --out data/synthetic
    python scripts/evaluate_gate.py --data data/synthetic
    streamlit run app/streamlit_app.py
