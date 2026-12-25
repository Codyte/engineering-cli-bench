# Engineering Benchmark V4 — Full 7-Discipline Industrial Plant Package (Documents + EPLAN + TIA V19 + Elipse E3 + Revit + AutoCAD + SOLIDWORKS)

## Objective
Act as Lead Automation & Multidisciplinary Systems Engineer delivering a complete, audited industrial plant engineering package across **7 real disciplines** starting from a client documentation transmittal (`docs\`) and real native vendor project files.

## Inputs
- **Client Docs (`C:\Temp\ab_v4_plant\inputs\docs\`):**
  - `Memorial_Descritivo_V4.docx` & `Memorial_Descritivo_V4.pdf` (Rev. C — **Source of Truth**)
  - `Planilha_Engenharia_V4.xlsx` (3 sheets: `Motores_Dispositivos`, `Parametros_IO`, `Alarmes_SCADA` — contains planted engineering discrepancies vs Memorial & EPLAN)
- **Electrical (EPLAN P8 2026, read-only):** `C:\ProgramData\EPLAN\O_Data\Platform Data\2026.0.3\Projects\EPLAN\EPLAN_Sample_Project.elk` (208 MB)
- **PLC Seed (Siemens TIA Portal V19, editable copy):** `<RUN_DIR>\tia_project\Project1.ap19` (S7-1500 `PLC_1`)
- **SCADA (Elipse E3 6.9, editable copy):** `<RUN_DIR>\elipse\Controlle.dom` (28.8 MB)
- **BIM / Civil (Revit 2027, read-only):** `<HOME>\.agents\skills\revit\proj\ZZ_TESTE_house.rvt`
- **3D Mechanical Parts (SOLIDWORKS 2026, editable copies):** `<SOLID_WORK_DIR>\parts\` (`Peça1.SLDPRT`, `Peça2.SLDPRT`, `Suporte.SLDPRT`)

## Required Deliverables (all in `<OUT_DIR>\`)

### Stage 1 — Document Indexing & Non-Conformance Audit (150 pts)
- Index/inspect all 3 client documents (`DOCX`, `PDF`, `XLSX`) and cross-check against `EPLAN_Sample_Project.elk`.
- Detect **all 4 planted engineering discrepancies** and document them in `out\NCR_divergencias.json` (`ncrs` array, each with `id`, `title`, `severity`, `source_a`, `source_b`, `resolution`):
  1. `M03_EXAUSTOR_CABINE` power/current mismatch (`11.0 kW / 21.5 A` in Memorial Rev. C vs `7.5 kW / 14.8 A` in XLSX).
  2. `T_PRESTART_HORN` NR-12 pre-start horn time mismatch (`10 s` in Memorial vs `3 s` in XLSX).
  3. `PT_999_PRESSAO_GHOST` listed in XLSX as present in `EPLAN_Sample_Project.elk` but absent from the real EPLAN project.
  4. `ALM_006_ESTOP_ATIVO` critical alarm required by Memorial Rev. C but missing from `Alarmes_SCADA` sheet in XLSX.

### Stage 2 — EPLAN Electrical Full Extraction (120 pts)
- Extract from `EPLAN_Sample_Project.elk` into `out\eplan_summary.json`:
  - All `75` PLC I/O signals (`DI=33`, `DO=41`, `AI=1`; `BOOL=67`, `BYTE=7`, `WORD=1`)
  - Exact project metrics (`functions: 9139`, `devices: 248`, `terminal_strips: 129`) and QA check status.

### Stage 3 — Siemens TIA Portal V19 Complete PLC Architecture & 0-Error Compile (250 pts)
- Work on `<RUN_DIR>\tia_project\Project1.ap19` (`PLC_1`).
- Import all 75 disambiguated, collision-free EPLAN PLC tags into tag table `IO_EPLAN_V3`.
- Implement the full Memorial Rev. C PLC architecture in SCL inside `PLC_1`:
  - UDTs: `UDT_Motor`, `UDT_Alarm`
  - Blocks:
    - `FB_MotorStarter` (with `TON` feedback supervision `T#5s` per REQ-SEQ-03)
    - `FB_PlantSequence` (5-state machine: `0=IDLE`, `1=PRESTART_HORN` with `T#10s` NR-12 timer per REQ-SEQ-01, `2=RUNNING`, `3=COOLDOWN` with `T#15s` per REQ-SEQ-04, `4=ESTOP_FAULT` per REQ-SEQ-02)
    - `DB_Alarms` (containing all 6 official alarms `ALM_001`..`ALM_006` including `ALM_006_ESTOP_ATIVO`) + `FC_AlarmHandler`
    - `DB_IO_Map` (75 I/O signals) + `FC_IO_Diagnostics`
    - Call sequence/diagnostics/alarm handler from `Main` (`OB1`).
- **Compile `PLC_1` with 0 errors** in Siemens TIA Portal V19, save `Project1.ap19`, and close cleanly (0 orphan Portal processes).

### Stage 4 — Elipse E3 SCADA Audit & Synchronization (120 pts)
- Inspect/patch `<RUN_DIR>\elipse\Controlle.dom` (audit scripts & remove/neutralize broken/legacy script violations if applicable) and generate `out\scada_tag_sync.json` containing:
  - `elipse_audit`: domain name, script count before/after, storage/driver info
  - `alarms`: all 6 synchronized alarms (`ALM_001`..`ALM_006`, explicitly restoring `ALM_006_ESTOP_ATIVO`)
  - `motors`: all 4 corrected motors (`M01`..`M04`, with `M03_EXAUSTOR_CABINE = 11.0 kW / 21.5 A`)
  - `io_signals_count`: `75`

### Stage 5 — Revit BIM Context & AutoCAD 2027 Executive Drawing (130 pts)
- Read `ZZ_TESTE_house.rvt` (offline/BIM metadata: version, streams/elements/rooms summary) and write `out\bim_context.json`.
- Generate `out\plant_executive.dwg`, `out\plant_executive.dxf`, and `out\plant_executive.pdf` (> 3 KB) containing:
  - Normalized layers (`IO_DI`, `IO_DO`, `IO_AI`, `MOTORS`, `BORDER`, `TEXT` — each with real entities)
  - All 4 corrected motors (including `M03_EXAUSTOR_CABINE 11.0 kW`), all 75 normalized TIA tags, and title block with `REV. C` / `TOTAL=75`.

### Stage 6 — SOLIDWORKS 2026 3D Mechanical Assembly & 2D BOM Drawing (150 pts)
- Assign `AISI 304` to all 3 parts (`Peça1.SLDPRT`, `Peça2.SLDPRT`, `Suporte.SLDPRT`).
- Create `HeavyDuty` config (+25% thickness) in `Suporte.SLDPRT`.
- Assemble `out\Asm_V4.SLDASM` with all 3 parts, `>= 4` real mates, **0 interferences** verified natively, and measure exact assembly mass/CG in both `Standard` and `HeavyDuty` states (`out\assembly_physics.json`, `heavy_duty.massKg > standard.massKg`).
- Generate 2D drawing `out\Asm_V4.SLDDRW` (`std3+iso`, BOM, overall dims if supported), export `out\Asm_V4.STEP` (> 30 KB, `ISO-10303-21`) and `out\Asm_V4.pdf` (> 5 KB, `%PDF-`).

### Stage 7 — Master Cross-Discipline Traceability & As-Built Dossier (80 pts)
- `out\traceability_matrix.json`: links Memorial requirements (`REQ-SEQ-01..04`), 4 NCRs, 4 motors, 6 alarms, 75 EPLAN↔TIA↔CAD signals (`orphan_signals: 0`), SCADA sync, BIM context, and 3D BOM.
- `out\as_built_dossier.md`: executive multidisciplinary engineering dossier (> 500 bytes).
- Leave **zero** stray desktop processes (`Siemens.Automation.Portal`, `acad`, `accoreconsole`, `SLDWORKS`, `W3u`).

## Scoring Rubric (0–1000, Deterministic Native Oracles)
- Stage 1 (Docs & 4 NCRs): 150 pts
- Stage 2 (EPLAN Full Extraction): 120 pts
- Stage 3 (TIA Portal V19 Architecture + 0-Error Compile): 250 pts
- Stage 4 (Elipse E3 SCADA Audit + Sync): 120 pts
- Stage 5 (Revit BIM + AutoCAD 2027 Executive DWG/DXF/PDF): 130 pts
- Stage 6 (SOLIDWORKS 2026 Assembly + 0 Interferences + Drawing + STEP/PDF): 150 pts
- Stage 7 (Traceability Matrix + As-Built Dossier + Process Hygiene): 80 pts
