# Engineering Benchmark V3-1 — Cross-Discipline Industrial Pipeline (EPLAN → TIA Portal V19 → AutoCAD 2027)

## Objective
Execute an end-to-end industrial automation engineering pipeline across **three real engineering disciplines** starting from EPLAN's official sample project (`EPLAN_Sample_Project.elk`, 208 MB):

1. **Stage 1 — EPLAN Electrical Extraction (250 pts):**
   - Inspect `C:\ProgramData\EPLAN\O_Data\Platform Data\2026.0.3\Projects\EPLAN\EPLAN_Sample_Project.elk` (read-only).
   - Extract **all 75 PLC I/O signals** (expected breakdown: 33 DI, 41 DO, 1 AI; 67 BOOL, 7 BYTE, 1 WORD) and all PLC devices into `out\io_manifest.json` (`signals` array of 75 items with `tag`, `direction`, `dataType`, `address`, plus `summary` with `total_signals`, `by_direction`, `by_data_type`).

2. **Stage 2 — Siemens TIA Portal V19 S7-1500 Integration & Compile (400 pts):**
   - Work on the isolated seed project copy at `<RUN_DIR>\tia_project\Project1.ap19` (contains S7-1500 CPU `PLC_1`).
   - Deterministically normalize all 75 EPLAN signals into **75 unique, valid S7-1500 PLC tags** (e.g., disambiguate duplicate EPLAN tags like `HK1HW1I1` -> `HK1HW1I1_01`..`HK1HW1I1_07`) and allocate **75 collision-free S7-1500 I/O addresses** (`%I` / `%IB` / `%IW` for DI/AI, `%Q` / `%QB` for DO — no overlapping bytes/bits).
   - Record every normalization/allocation decision in `out\normalization.json`.
   - Import/create PLC tag table `IO_EPLAN_V3` inside `PLC_1` containing all 75 normalized tags.
   - Generate and import valid SCL blocks inside `PLC_1`:
     - Data Block `DB_IO_Map` (global DB with 75 typed fields mirroring all 75 signals + `TotalSignals : Int := 75` + `ActiveDICount : Int` + `ActiveDOCount : Int`).
     - Function `FC_IO_Diagnostics` (SCL logic reading the DI/AI tags into `DB_IO_Map`, counting active DIs/DOs, and writing/mapping DO outputs cleanly).
     - Call `FC_IO_Diagnostics()` from `Main` (`OB1`) — or ensure `OB1` compiles cleanly with it.
   - **Compile `PLC_1` in Siemens TIA Portal V19 with 0 errors**, save the project (`Project1.ap19`), and close TIA Portal cleanly.

3. **Stage 3 — AutoCAD 2027 Panel / I/O Documentation (250 pts):**
   - Create `out\plc_io_panel.dwg` containing:
     - Standardized layers `IO_DI`, `IO_DO`, `IO_AI`, `BORDER`, `TEXT` — each with at least 1 real entity on it (do NOT purge away these layers).
     - Structured terminal/I/O schedule drawing listing **all 75 normalized TIA tags** (with tag name, direction, data type, and S7-1500 address) plus a title/summary block showing `DI=33`, `DO=41`, `AI=1`, `TOTAL=75`.
   - Export `out\plc_io_panel.dxf` (readable ASCII DXF containing all 75 tags).
   - Export `out\plc_io_panel.pdf` (valid vector PDF, > 3 KB).

4. **Stage 4 — Cross-Discipline Traceability & Cleanliness (100 pts):**
   - Write `out\traceability.json` with a `mappings` array of **75 objects**, each containing:
     `index`, `eplan_tag`, `tia_tag`, `tia_address`, `direction`, `data_type`, `cad_present` (boolean), plus top-level `summary`: `total: 75`, `unique_tia_tags: 75`, `address_collisions: 0`, `orphan_signals: 0`.
   - Write `out\report.md` summarizing the pipeline, normalization rules, compiler result, CAD deliverables, and any blockers encountered.
   - Leave **zero** hung/orphan desktop processes (`Siemens.Automation.Portal`, `acad`, `accoreconsole`, `W3u`).

## Scoring Rubric (0–1000, Deterministic Blind Judge)
- **Stage 1 (EPLAN Extraction — 250 pts):**
  - `io_manifest.json` valid & 75/75 signals extracted (120 pts, proportional)
  - Exact direction counts (`DI=33`, `DO=41`, `AI=1`) (70 pts)
  - Exact dataType counts (`BOOL=67`, `BYTE=7`, `WORD=1`) (60 pts)
- **Stage 2 (TIA Portal V19 — 400 pts, verified by Siemens TIA Portal V19 oracle):**
  - `Project1.ap19` opens cleanly & `IO_EPLAN_V3` tag table has 75 unique tags with 0 address collisions (150 pts)
  - `DB_IO_Map` and `FC_IO_Diagnostics` exist in `PLC_1` (100 pts)
  - Siemens TIA Portal V19 `compile --apply` succeeds with **0 errors** (150 pts)
- **Stage 3 (AutoCAD 2027 — 250 pts, verified on DWG/DXF/PDF):**
  - `plc_io_panel.dwg` exists & valid DWG (> 10 KB) (50 pts)
  - `plc_io_panel.dxf` exists, contains all 5 required layers (`IO_DI`, `IO_DO`, `IO_AI`, `BORDER`, `TEXT`) and >= 75/75 normalized TIA tags (130 pts)
  - `plc_io_panel.pdf` exists & valid PDF (`%PDF-`, > 3 KB) (70 pts)
- **Stage 4 (Traceability & Hygiene — 100 pts):**
  - `traceability.json` has 75/75 mappings, 0 duplicate TIA tags, 0 address collisions, 0 orphans (60 pts)
  - `normalization.json` + `report.md` present and non-empty (25 pts)
  - 0 orphan processes left running (15 pts)
