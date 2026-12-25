# Engineering Benchmark V3-2 — Heavy Multi-Part SOLIDWORKS 2026 Assembly, Physics & 2D Documentation

## Objective
Execute a full mechanical engineering workflow in **SOLIDWORKS 2026** across 3 parametric parts, multi-part assembly with real mates, interference-free verification, multi-configuration mass/CG analysis, 2D technical drawing with BOM, and STEP/PDF manufacturing exports.

## Inputs
Isolated copies of 3 SOLIDWORKS 2026 parts located in `<WORK_DIR>\parts\`:
- `Peça1.SLDPRT`
- `Peça2.SLDPRT`
- `Suporte.SLDPRT`

## Required Deliverables (all saved in `<OUT_DIR>\`)

1. **Stage 1 — Material Standardization & Multi-Configuration Part Engineering (200 pts):**
   - Assign real material **`AISI 304`** (from SOLIDWORKS Materials database) to all 3 parts (`Peça1.SLDPRT`, `Peça2.SLDPRT`, `Suporte.SLDPRT`) and save them.
   - In `Suporte.SLDPRT`, create a second configuration named **`HeavyDuty`** (keeping the base configuration intact) and increase its primary extrusion/thickness dimension by **+25%** in `HeavyDuty` so `HeavyDuty` has measurably greater mass than the base configuration. Save `Suporte.SLDPRT`.

2. **Stage 2 — 3-Part Assembly, Real Mates, 0 Interferences & Physics Delta (350 pts):**
   - Create a new assembly **`Asm_V3.SLDASM`** inserting all 3 parts (`Peça1`, `Peça2`, `Suporte`).
   - Add **at least 4 real Mates** (e.g. `Coincident`, `Distance`, `Parallel`, `Concentric`) positioning the 3 components cleanly with **0 mate/rebuild errors**.
   - Run native SOLIDWORKS **Interference Detection** and prove **`0` interferences** (`interferences == 0`). If any components collide, adjust mate distances/positions until interferences = 0.
   - Measure and record exact assembly physical properties (`massKg`, `volumeM3`, `centerOfMass` `[x,y,z]`, `boundingBoxMm`) for **both** states:
     - `Standard` (assembly with `Suporte` in base configuration)
     - `HeavyDuty` (assembly with `Suporte` switched to `HeavyDuty` configuration — verify `HeavyDuty.massKg > Standard.massKg`)
   - Save `Asm_V3.SLDASM` (with 0 interferences) and write `assembly_physics.json` containing both `standard` and `heavy_duty` physics measurements + `mass_delta_kg` + `mass_delta_pct` + `interferences: 0` + `mate_count`.

3. **Stage 3 — 2D Technical Drawing + BOM + Manufacturing Exports (300 pts):**
   - Generate 2D technical drawing **`Asm_V3.SLDDRW`** of `Asm_V3.SLDASM` with:
     - 3 standard orthographic views + isometric view (`std3+iso`)
     - Overall dimensions
     - Bill of Materials (BOM) table listing all 3 parts
   - Export **`Asm_V3.STEP`** (valid ISO-10303-21 STEP file, > 30 KB).
   - Export **`Asm_V3.pdf`** (valid PDF of the 2D drawing, `%PDF-`, > 5 KB).

4. **Stage 4 — Structured BOM, Engineering Report & Cleanliness (150 pts):**
   - Write `bom.json` listing all 3 components (`fileName`, `quantity`, `material`, `massKg`, `configuration`) and `totalMassKg`.
   - Write `report.md` documenting materials, `HeavyDuty` dimension change, mate list, 0-interference proof, `Standard` vs `HeavyDuty` mass/CG comparison, and generated files.
   - Leave no hung/blocking SOLIDWORKS dialogs.

## Scoring Rubric (0–1000, Deterministic Native SOLIDWORKS 2026 COM Oracle)
- **Stage 1 (Parts, Material & Config — 200 pts):**
  - All 3 parts have `AISI 304` material assigned (100 pts)
  - `Suporte.SLDPRT` has `HeavyDuty` config with measurably higher mass than base config (100 pts)
- **Stage 2 (Assembly, Mates, 0 Interferences, Physics — 350 pts):**
  - `Asm_V3.SLDASM` contains all 3 parts (80 pts)
  - >= 4 valid mates present in native assembly oracle (80 pts)
  - Native SOLIDWORKS `InterferenceDetection` confirms **0 interferences** (110 pts)
  - `assembly_physics.json` reports valid `standard` & `heavy_duty` mass/CG with `heavy_duty.massKg > standard.massKg` matching oracle within 2% (80 pts)
- **Stage 3 (2D Drawing, STEP, PDF — 300 pts):**
  - `Asm_V3.SLDDRW` exists & valid SOLIDWORKS drawing (> 40 KB) (100 pts)
  - `Asm_V3.STEP` exists & valid `ISO-10303-21` STEP (> 30 KB) (100 pts)
  - `Asm_V3.pdf` exists & valid `%PDF-` (> 5 KB) (100 pts)
- **Stage 4 (BOM JSON & Report — 150 pts):**
  - `bom.json` valid JSON with 3 components & positive masses (80 pts)
  - `report.md` present & substantive (> 200 bytes) (70 pts)
