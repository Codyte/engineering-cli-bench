# engineering-cli-bench

Open, reproducible **A/B benchmark suite** comparing AI agents (Claude Sonnet + `/onecall`) **with** vs **without** dedicated engineering CLIs across real industrial engineering software (TIA Portal, AutoCAD, SOLIDWORKS, Revit, Elipse E3, EPLAN P8).

Live web report & machine-readable JSON:
- HTML report: https://startautomation.com.br/benchmarks/
- Machine-readable JSON: https://startautomation.com.br/benchmarks.json

---

## Why This Repo Exists (Anti-Bias Design)

Vendor benchmarks are rightly met with skepticism. To eliminate hidden bias, this repository publishes:
1. **Exact task specifications (`spec.md`) and synthetic/public input fixtures** (zero client NDA files).
2. **Deterministic Blind Judge scripts (`judge.py`, 0–1000 points)** that validate saved files through native vendor compilers/oracles (Siemens TIA compiler, native SOLIDWORKS COM mass oracle, AutoCAD headless reader).
3. **Raw Blind Judge JSON results** — including **every case where the CLI did NOT win on score or cost** (e.g., V2 AutoCAD `880` vs `1000` when the agent ran `cad purge` after creating empty layers; V2 SOLIDWORKS `1000` vs `1000` with near-identical API cost `\$0.255` vs `\$0.247`; V1 Elipse `890/1000`).
4. **Two explicit test modes:**
   - **V1 (Cold-Start Real World — 6 suites):** real projects, no hints for the control group — exposes real unattended blockers (Openness Firewall, unsigned Revit add-in modal, `accoreconsole.exe` hang, proprietary binary formats).
   - **V2 (Complex End-to-End Authoring + Fair-Play Mode — 3 suites):** multi-step engineering authoring where the control group receives explicit Fair-Play hints (COM dispatch / bounded timeouts) so it completes without hanging on popups, allowing direct apples-to-apples comparison of engineering efficiency.

---

## V4 Results — Full 7-Discipline Industrial Plant Package (`2026-12-25`, Claude Opus 4.6 vs Claude Opus 4.6)

> **Answering the ultimate skeptical question:** *"What if you run the strongest frontier model (Claude Opus 4.6) without CLIs on a complete real-world industrial engineering package — not just I/Os, but client memorials (`DOCX`/`PDF`), engineering spreadsheets (`XLSX`) with 4 planted NCR discrepancies, real machine state-machine logic (`FB_PlantSequence`, `FB_MotorStarter`, `DB_Alarms`), EPLAN 208 MB, TIA Portal V19 compiled 0 errors, Elipse E3 SCADA, Revit 2027 BIM, AutoCAD 2027 executive drawing, SOLIDWORKS 2026 3D assembly + 2D BOM + STEP/PDF, and full As-Built traceability?"*

| Stage (Discipline) | Weight | Arm A — Opus + 7 CLIs + `proj` + `/onecall` | Arm C — Opus Pure (`--disable-slash-commands`, No CLIs) |
|---|---:|---:|---:|
| **1. Client Docs (`DOCX`/`PDF`/`XLSX`) & 4 Planted NCRs** | `150` | **`150`** (`proj` FTS5: 41 chunks, 4/4 NCRs) | **`150`** (ad-hoc Python: 4/4 NCRs) |
| **2. EPLAN `208 MB` (75 I/Os + 9,139 funcs + 248 devices)** | `120` | **`120`** (`eplan` CLI Ring-0) | **`120`** (ad-hoc SQLite/Python) |
| **3. TIA Portal V19 (75 tags + 2 UDTs + 6 SCL blocks + 0-error compile)** | `250` | **`250`** (**0 errors in Siemens compiler**) | **`20`** (`0` tags, `0` UDTs, `0` blocks — empty seed only) |
| **4. Elipse E3 SCADA (`Controlle.dom` 29.6 MB + Sync)** | `120` | **`120`** (`elipse` patched `480 → 0` violations + sync) | **`120`** (sync JSON only; `.dom` unpatched) |
| **5. Revit 2027 BIM + AutoCAD 2027 DWG/DXF/PDF** | `130` | **`130`** (BIM + DWG 24.7 KB + DXF 6 layers + PDF 92 KB) | **`80`** (BIM + DXF; **`0` DWG, `0` PDF — hung in `accoreconsole`**) |
| **6. SOLIDWORKS 2026 (3 parts AISI 304 + HeavyDuty + 6 mates + 0 interf. + 2D BOM + STEP/PDF)** | `150` | **`150`** (6 mates, 0 interf., `0.9635 → 1.1331 kg`, STEP 309 KB, PDF 58 KB) | **`0`** *(never reached Stage 6 before 15m timeout)* |
| **7. Master Traceability + As-Built Dossier + Hygiene** | `80` | **`80`** (`traceability_matrix.json`, `as_built_dossier.md`, `0` orphans) | **`0`** *(no matrix, no dossier, orphan `accoreconsole` left open)* |
| **TOTAL** | **`1000`** | **`1000 / 1000`** · `13m 15s` (`794.7s`) · **`$4.2612`** · `73` turns | **`490 / 1000`** · **`TIMEOUT > 15m 00s`** (`>900s`) |

**Honest takeaway from V4 (`v4/plant-7-disciplines/`):**
- Even **Claude Opus 4.6** without CLIs shines on pure file/text analysis (`4/4` NCRs, offline EPLAN extraction, JSON sync, ASCII DXF = `490/1000`), and then **hits a brick wall on live industrial software** (`0` tags/blocks in TIA Portal V19, hung inside `accoreconsole` with no DWG/PDF, `0` SOLIDWORKS, `0` traceability/dossier at the 15-minute ceiling).
- The **exact same Claude Opus 4.6** armed with the START engineering CLIs + `proj` delivered **`1000 / 1000` across all 7 disciplines in `13m 15s` for `$4.26`**, verified by native Siemens TIA V19 compiler (`0` errors) and native SOLIDWORKS 2026 interference/mass COM oracle (`0` interferences).
- **Transparent Arm A caveats:** SOLIDWORKS `new-drawing --dims overall` degraded gracefully to `0` placed dims on assembly views (views had no selectable outer edges; `std3+iso` + 3-row BOM + STEP + PDF all succeeded), Revit was read offline in Ring-0 (`12` streams), and Elipse's `480 → 0` `Option Explicit` remediation should be runtime-tested in E3 Viewer before commissioning.

---

## V3 Results — Heavy Industrial Complexity & The Scaling Curve (`2026-12-25`, Claude Sonnet)

> **Core empirical thesis:** For small, single-part tasks (like editing 1 dimension in V2 SOLIDWORKS), raw AI without a CLI can match or slightly edge out a CLI (`90.2s` / `$0.21` vs `95.6s` / `$0.26`). **The moment real industrial projects scale up** — multi-part assemblies with mates, interference checks, multi-configuration physics, 2D BOM drawings, or cross-discipline EPLAN → TIA Portal → AutoCAD pipelines — **dedicated engineering CLIs reign supreme.**

| Benchmark | Scaled Industrial Scope | Arm A (CLI + `/onecall`) | Arm C (No CLI, `--disable-slash-commands`) | Speedup / Delta | Honest Takeaway |
|---|---|---|---|---|---|
| **V3-1 Cross-Discipline** (`v3/cross-discipline/`) | `EPLAN_Sample_Project.elk` (208 MB, 75 real PLC I/Os) → disambiguate 75 unique S7-1500 tags + `DB_IO_Map` + `FC_IO_Diagnostics` + **compile 0 errors in TIA V19** → AutoCAD 2027 DWG/DXF/PDF (5 layers, 75/75 tags) + `traceability.json` (0 orphans) | **1000 / 1000** · `3m 20s` (`199.5s`) · **`$0.4701`** · `23` turns | **312 / 1000** · **`TIMEOUT > 10m 00s`** (`>600s`) | **> 3.0× faster** · **+688 pts** | Arm C extracted all 75 EPLAN signals offline (`250/250`), proving raw AI handles static files well — then **collapsed across live vendor software**: `0` tags & `0` blocks in TIA V19, hung inside `accoreconsole` (`0/250` AutoCAD, orphan process left open), no traceability or report. |
| **V3-2 SOLIDWORKS Heavy Assembly** (`v3/solid-assembly/`) | 3 parts (`AISI 304`) + `HeavyDuty` config (+25% thickness) + 3-part assembly + `>=4` real mates + **0 interferences** + 2-state mass/CG physics (`0.9635 → 1.1331 kg`, `+17.60%`) + 2D drawing (`std3+iso` + BOM) + STEP (309 KB) + PDF | **1000 / 1000** · `3m 54s` (`234.4s`) · **`$0.4833`** · `19` turns | **1000 / 1000** · `7m 55s` (`475.1s`) · **`$0.9580`** · `56` turns | **2.03× faster** · **49.6% cheaper** · **2.95× fewer turns** | **Exact proof of the scaling curve on the same software:** on 1 part (V2), Arm C tied (`90s`, `$0.21`, `7` turns). Scaling to 3 parts + mates + 0 interferences + 2 configs + 2D BOM drawing flipped the outcome: Arm C took **2.03× longer, cost 1.98× more, burned 56 turns**, had to generate a COM type library manually (`AddMate5` failed late-bound), overwrote all configs on its first edit, and placed inaccurate drawing dims (`107.5×75.5×90.0` vs true `109.2×81.5×75.0 mm`). Arm A's honest caveat: `new-drawing --dims overall` currently refuses assemblies (`--dims none` used). |

---

## V2 Results — Complex Authoring + Fair-Play Mode (`2026-12-25`, Claude Sonnet)

| Suite | Complex Engineering Task | Score (CLI) | Score (No-CLI Fair-Play) | Time (CLI) | Time (No-CLI) | Speedup | Cost (CLI) | Cost (No-CLI) | Turns (A vs B) | Honest Takeaway |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **TIA Portal V19** (`v2/tia/`) | 5-motor S7-1500 cell: detect/fix 3 planted CSV defects, author `UDT_MotorState` + `FB_MotorCtrl` (`TON` 5s) + `DB_Motors` + `FC_CellControl` + 5 iDBs, import 20 tags, **compile 0 errors**, save `.ap19` | **1000 / 1000** | **500 / 1000** | **3m 14s** (`194.2s`) | `2m 19s` (`139.3s`) | *(B stopped at offline)* | **\$0.5219** | **\$0.2977** | `25` vs `12` | Both tie `400/400` on offline CSV+SCL text. Only CLI imports, verifies with Siemens compiler (**0 errors**), and saves `.ap19` (+500 pts for +\$0.22 / +55s). |
| **AutoCAD 2027** (`v2/cad/`) | Expand terminal strip (`8 → 12` blocks, `32 → 48` attrs), add 4 layers, `AUDIT`+`PURGE`, export DXF + vector PDF + BOM JSON | **880 / 1000** | **1000 / 1000** | **2m 04s** (`123.9s`) | **7m 53s** (`473.1s`) | **3.82×** | **\$0.2820** | **\$0.4553** | `11` vs `21` | **CLI was 3.82× faster and 38% cheaper.** Worker A lost 120 pts because the agent called `cad purge` *after* creating 4 empty layers (purging them); Worker B purged first via COM. |
| **SOLIDWORKS 2026** (`v2/solid/`) | Parametric 3D edit (`D1@Base` 50→60mm, `D1@Rib` 10→14mm, `D1@Fillet1` 4→5mm), +2 custom props, rebuild, verify mass (`+24.05%`), export STEP | **1000 / 1000** | **1000 / 1000** | **1m 36s** (`95.6s`) | **2m 27s** (`146.7s`) | **1.53×** | **\$0.2552** | **\$0.2465** | `12` vs `12` | Both scored `1000/1000` verified by independent native COM mass oracle. On a single-part COM edit, API cost ties (`\$0.255` vs `\$0.247`); CLI is **1.53× faster** with dry-run guardrails. |

---

## V1 Results — Cold-Start Real World Across 6 Installed Suites (`2026-12-25`, Claude Sonnet)

Full raw judge outputs in `v1/results/`.

| Suite | Score (CLI) | Score (No-CLI Cold-Start) | Time (CLI) | Time (No-CLI) | Cost (CLI) | Cost (No-CLI) | What Happened Without CLI |
|---|---:|---:|---:|---:|---:|---:|---|
| **TIA Portal V19** | **1000** *(980 strict)* | **50** *(0 eng.)* | `4m 05s` | `> 8m 00s` timeout | `\$0.4925` | `null` | Hung `7m24s` on TIA Openness Firewall modal |
| **AutoCAD 2027** | **1000** | **60** *(0 eng.)* | `1m 44s` | `> 7m 00s` timeout | `\$0.3649` | `null` | Hung `6m50s` on first `accoreconsole.exe` call |
| **SOLIDWORKS 2026** | **1000** | **1000** | `35.3s` | `3m 31s` (`211.1s`) | `\$0.1915` | `\$0.3349` | Succeeded via COM GUI; CLI ran **6.0× faster, 43% cheaper** offline in Ring-0 |
| **Revit 2027** | **1000** | **500** | `1m 36s` | `> 7m 00s` timeout | `\$0.2168` | `null` | Extracted OLE2 headers/PNG, then hung `6m` on unsigned add-in modal |
| **Elipse E3 6.9** | **890** | **100** *(0 eng.)* | `31.7s` | `> 7m 00s` timeout | `\$0.1924` | `null` | Spent 7m reverse-engineering binary EFS format; CLI patched `480 → 0` scripts in `31.7s` |
| **EPLAN P8 2026** | **1000** | **680** | `31.2s` | `2m 09s` (`129.5s`) | `\$0.1976` | `\$0.4589` | Ad-hoc `.eod` parser **silently undercounted 64%–90%** (`909` vs `9,139` functions, `24` vs `75` PLC I/Os, QA `null`) while costing **2.32× more** |

---


---

## V2 3-Arm Ablation — Effect of CLI vs `/onecall` + Skills (`Group A` vs `Group B` vs `Group C`)

To isolate the effect of the engineering CLI from the `/onecall` shell-batching method and loaded skill catalog, we added **Group C (`No CLI + No /onecall`, run with `--disable-slash-commands`)** on the two V2 suites where No-CLI completed end-to-end:

| Suite | Arm | Score | Time | Cost (USD) | Turns | Output Tokens | Cache Read |
|---|---|---:|---:|---:|---:|---:|---:|
| **AutoCAD 2027 V2** | **A — CLI + `/onecall`** | `880 / 1000` *(purge order)* | **2m 04s** (`123.9s`) | **\$0.2820** | **11** | **5,397** | **514,258** |
| **AutoCAD 2027 V2** | **B — No CLI + `/onecall` (COM)** | `1000 / 1000` | `7m 53s` (`473.1s`) | `\$0.4553` | `21` | `15,938` | `1,032,594` |
| **AutoCAD 2027 V2** | **C — No CLI + No `/onecall` (COM)** | `1000 / 1000` | `6m 02s` (`361.6s`) | `\$0.3113` | `20` | `10,402` | `735,351` |
| **SOLIDWORKS 2026 V2** | **A — CLI + `/onecall`** | `1000 / 1000` | `1m 36s` (`95.6s`) | `\$0.2552` | `12` | `5,603` | `507,027` |
| **SOLIDWORKS 2026 V2** | **B — No CLI + `/onecall` (COM)** | `1000 / 1000` | `2m 27s` (`146.7s`) | `\$0.2465` | `12` | `6,213` | `493,699` |
| **SOLIDWORKS 2026 V2** | **C — No CLI + No `/onecall` (COM)** | `1000 / 1000` | **1m 30s** (`90.2s`) | **\$0.2104** | **7** | **4,419** | **190,869** |

**Honest takeaway from the 3-arm ablation:**
- On **AutoCAD V2** (multi-step layout + DXF + PDF + BOM), `cad` CLI (`A`) beats both `B` and `C` on speed (**2.92× faster than C, 3.82× faster than B**), turns (`11` vs `20`/`21`), output tokens (`5.4k` vs `10.4k`/`15.9k`), and cost (`\$0.282` vs `\$0.311`/`\$0.455`), without opening the AutoCAD GUI or Acrobat.
- On **SOLIDWORKS V2** (a short single-part COM edit), **Group C won on time (`90.2s`), cost (`\$0.2104`), and turns (`7`)** because disabling the global skill catalog (`--disable-slash-commands`) shrank the initial system prompt (`cache_creation_input_tokens`) and a single Python `win32com` script completed in 7 turns. This confirms that `/onecall` pays off in long multi-step discovery sessions, while for short single-script COM edits a minimal prompt has lower fixed overhead.

## When You Do NOT Need an Engineering CLI

To keep this benchmark honest, here is where a dedicated CLI is **not** necessary:
- **Pure offline text generation** (writing uncompiled SCL drafts, cleaning CSVs, generating Markdown specs): frontier LLMs already score 100% without a CLI (see V2 TIA offline tie `400/400`).
- **One-off single-part COM edits** where you already have a clean Python `win32com` script and the CAD GUI open: API cost is similar (see V2 SOLIDWORKS `\$0.255` vs `\$0.247`), though the CLI still saves time (`1.53×`) and adds dry-run/sandbox safety.
- **Interactive visual/ergonomic design** that requires human visual judgment in the native GUI.

Where engineering CLIs deliver decisive ROI: **unattended CI/agent workflows** (bypassing firewall/modal/console hangs), **offline Ring-0 batch analytics & binary patching** (`4×–13×` faster, zero desktop license occupied), **real compiler verification** (TIA Portal 0-error builds), and **eliminating silent undercounting** on proprietary binary formats (EPLAN `.edb`, Elipse `.prj`).

---

## Reproducing Locally

1. Clone this repository.
2. Pick any suite under `v2/tia/`, `v2/cad/`, or `v2/solid/`.
3. Copy `inputs/` into two isolated working directories (`run_with_cli` and `run_no_cli`).
   - For `v2/tia/`: create a clean TIA Portal V19 project with CPU `6ES7 511-1AK02-0AB0/V2.9` named `PLC_1` inside `BenchV2_Plant/Project1.ap19`.
4. Run your agent on `inputs/spec.md` in each workspace, then run `python judge.py <results_dir>`.
