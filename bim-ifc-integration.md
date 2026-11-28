# BIM IFC Model Ingestion & Benchmark Integration Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Enable SpecMismatch to directly parse, ingest, and render real openBIM IFC models (starting with buildingSMART Duplex Apartment) into the material-aware 3D Digital Twin and discrepancy pipeline.

**Architecture:** Pure-Python STEP ISO-10303-21 parser extracting IFC building storeys, walls, columns, beams, slabs, glazing, and material associations into canonical `BuildingModel3D` instances, exposed via FastAPI routes and loaded into the Three.js viewport with openBIM benchmark support.

**Tech Stack:** Python 3.12+, Pydantic v2, FastAPI, Three.js, React, TypeScript.

---

### Task 1: Create Pure-Python IFC STEP Parser
**Files:**
- Create: `src/specmismatch/core/ifc_parser.py`
- Test: `tests/test_ifc_parser.py`

**Step 1: Write failing test for IFC parsing**
Verify parsing of `IFCPROJECT`, `IFCBUILDINGSTOREY`, `IFCWALL`, `IFCCOLUMN`, `IFCBEAM`, `IFCSLAB`, and `IFCMATERIAL`.

**Step 2: Implement `parse_ifc_file()` and `ifc_to_building_model_3d()`**
Extract local placements, bounding dimensions, material associations, and map to `BuildingModel3D`.

**Step 3: Run test and verify it passes**
`pytest tests/test_ifc_parser.py -v`

---

### Task 2: Create Standard Benchmark Fixture (buildingSMART Duplex Apartment)
**Files:**
- Create: `data/benchmarks/duplex_apartment.ifc`
- Test: `tests/test_ifc_parser.py::test_parse_duplex_apartment_benchmark`

**Step 1: Add canonical openBIM Duplex Apartment IFC model**
Include storeys, structural framing, exterior walls, and material records.

**Step 2: Verify component extraction and material distribution**
Ensure concrete, steel, brick, and glass members are properly extracted.

---

### Task 3: Add Backend IFC Import & Benchmark Routes
**Files:**
- Modify: `src/specmismatch/api/routes/building_3d.py`
- Test: `tests/test_building_3d.py`

**Step 1: Add `/api/projects/{project_id}/runs/{run_id}/3d/import-ifc` and `/api/projects/benchmarks/ifc`**
Support uploading custom `.ifc` files and loading built-in openBIM benchmarks.

**Step 2: Run test suite to verify endpoints pass**
`pytest tests/test_building_3d.py -v`

---

### Task 4: Frontend Integration in 3D Digital Twin View
**Files:**
- Modify: `frontend/src/components/views/BuildingTwin3DView.tsx`
- Modify: `frontend/src/api/client.ts`

**Step 1: Add IFC Benchmark selector to 3D HUD**
Add "Load openBIM Benchmark (Duplex Apartment)" button in top floating HUD.

**Step 2: Verify Vite production build**
`npm run build` in `frontend/`.

---

### Task 5: End-to-End Verification & Commit
**Step 1: Run comprehensive tests across all suites**
`pytest tests/ -v`
**Step 2: Commit and push changes to GitHub**
