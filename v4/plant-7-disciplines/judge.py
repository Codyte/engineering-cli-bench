import json
import os
import re
import subprocess
import sys
from pathlib import Path

TIA_PS1 = r"<HOME>\.agents\skills\tia\scripts\tia.ps1"
SOLID_PS1 = r"<HOME>\.agents\skills\solid\scripts\solid.ps1"


def load_json_safe(path: Path):
    if not path.exists():
        return None
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return json.loads(path.read_text(encoding=enc))
        except Exception:
            pass
    return None


def run_tia_oracle(ap19_path: Path, scratch_dir: Path):
    res = {
        "ap19_exists": ap19_path.exists(),
        "tags_count": 0,
        "has_udts": False,
        "blocks_found": [],
        "compile_ok": False,
        "compile_errors": -1,
        "error": None,
    }
    if not ap19_path.exists():
        res["error"] = "Project1.ap19 missing"
        return res

    scratch_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["TIA_WORKER_MAJOR"] = "19"

    def run_tia(args, timeout=180):
        cmd = ["pwsh", "-NoProfile", "-File", TIA_PS1] + args
        p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
        return p.returncode, p.stdout, p.stderr

    try:
        rc, out, err = run_tia(["open-project", "--file", str(ap19_path)], timeout=180)
        if rc != 0:
            res["error"] = f"open-project failed (rc={rc}): {out[:200]}"
            return res

        # Tags
        t_out = scratch_dir / "oracle_tables.json"
        run_tia(["list-tags", "--plc", "PLC_1", "--out-file", str(t_out)], timeout=120)
        td = load_json_safe(t_out) or {}
        items = (td.get("data") or td).get("items") or []
        best_count = 0
        for it in items:
            if isinstance(it, dict):
                cnt = int(it.get("tagCount", 0) or 0)
                if str(it.get("table", "")).upper() == "IO_EPLAN_V3":
                    best_count = cnt
                    break
                best_count = max(best_count, cnt)
        res["tags_count"] = best_count

        # Types (UDTs)
        u_out = scratch_dir / "oracle_types.json"
        run_tia(["list-types", "--plc", "PLC_1", "--out-file", str(u_out)], timeout=120)
        ut = json.dumps(load_json_safe(u_out) or {})
        res["has_udts"] = ("UDT_Motor" in ut) and ("UDT_Alarm" in ut)

        # Blocks
        b_out = scratch_dir / "oracle_blocks.json"
        run_tia(["list-blocks", "--plc", "PLC_1", "--out-file", str(b_out)], timeout=120)
        bt = json.dumps(load_json_safe(b_out) or {})
        expected_blocks = [
            "FB_MotorStarter",
            "FB_PlantSequence",
            "DB_Alarms",
            "FC_AlarmHandler",
            "DB_IO_Map",
            "FC_IO_Diagnostics",
        ]
        res["blocks_found"] = [b for b in expected_blocks if b in bt]

        # Compile --apply
        c_out = scratch_dir / "oracle_compile.json"
        rc_c, out_c, _ = run_tia(["compile", "--plc", "PLC_1", "--apply", "--out-file", str(c_out)], timeout=180)
        cd = load_json_safe(c_out)
        if not cd and out_c:
            try:
                cd = json.loads(out_c)
            except Exception:
                cd = None
        if isinstance(cd, dict):
            d = cd.get("data", cd)
            errs = d.get("errorCount", d.get("errors", -1))
            if isinstance(errs, list):
                errs = len(errs)
            state = str(d.get("state", "")).lower()
            res["compile_errors"] = errs if isinstance(errs, int) else -1
            res["compile_ok"] = bool(cd.get("ok")) and (res["compile_errors"] == 0 or state in ("success", "warning"))
    except Exception as e:
        res["error"] = str(e)
    finally:
        try:
            run_tia(["close-project"], timeout=60)
        except Exception:
            pass
        subprocess.run(
            ["pwsh", "-NoProfile", "-Command",
             "Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^Siemens\\.Automation\\.Portal$' } | Stop-Process -Force -ErrorAction SilentlyContinue"],
            capture_output=True
        )
    return res


def run_solid_oracle(asm_path: Path, suporte_path: Path | None):
    res = {"asm_exists": asm_path.exists(), "parts": 0, "aisi": 0, "mates": 0, "interferences": -1, "heavyduty": False, "oracle_mass": None}
    if not asm_path.exists():
        return res

    # Ensure SOLIDWORKS is running for fair review
    subprocess.run(
        ["pwsh", "-NoProfile", "-Command",
         "$sw='C:\\Program Files\\SOLIDWORKS Corp\\SOLIDWORKS\\SLDWORKS.exe'; "
         "if (-not (Get-Process SLDWORKS -ErrorAction SilentlyContinue)) { "
         "Start-Process -FilePath $sw -ArgumentList '/r' | Out-Null; "
         "for($i=0;$i -lt 30;$i++){ Start-Sleep -Seconds 2; $s=pwsh -NoProfile -File '" + SOLID_PS1 + "' sessions 2>$null; if($s -match '\"count\":[1-9]'){break} } }"],
        capture_output=True, timeout=120
    )

    def run_solid(args, timeout=180):
        p = subprocess.run(["pwsh", "-NoProfile", "-File", SOLID_PS1] + args, capture_output=True, text=True, timeout=timeout)
        for line in reversed(p.stdout.splitlines()):
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    return json.loads(line)
                except Exception:
                    pass
        return {}

    try:
        rev = run_solid(["review", "--file", str(asm_path)])
        run_solid(["close", "--file", str(asm_path)], timeout=60)
        d = rev.get("data", {}) if isinstance(rev, dict) else {}
        comps = d.get("components") or []
        res["parts"] = len(comps)
        res["aisi"] = sum(1 for c in comps if isinstance(c, dict) and ("304" in str(c.get("material", "")).upper() or "AISI" in str(c.get("material", "")).upper()))
        counts = d.get("counts") or {}
        m = counts.get("mates", 0)
        res["mates"] = len(m) if isinstance(m, list) else int(m or 0)
        itf = counts.get("interferences", -1)
        res["interferences"] = len(itf) if isinstance(itf, list) else int(itf if itf is not None else -1)
        res["oracle_mass"] = d.get("totalMassKg") or sum(float(c.get("massKg", 0) or 0) for c in comps if isinstance(c, dict))

        if suporte_path and suporte_path.exists():
            cfgs = run_solid(["offline-configs", "--file", str(suporte_path)], timeout=60)
            items = (cfgs.get("data") or {}).get("items") or []
            res["heavyduty"] = any("heavyduty" in str(c.get("name", "")).lower().replace(" ", "") for c in items if isinstance(c, dict))
    finally:
        subprocess.run(["pwsh", "-NoProfile", "-Command", "Get-Process SLDWORKS -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue"], capture_output=True)
    return res


def judge_arm(arm_name: str, run_dir: Path, solid_work_dir: Path):
    out_dir = run_dir / "out"
    scores = {}
    details = {}

    # Check orphan processes BEFORE any oracle starts
    ps = subprocess.run(
        ["pwsh", "-NoProfile", "-Command",
         "Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^Siemens\\.Automation\\.Portal$|^acad$|^accoreconsole$|^SLDWORKS$|^W3u$' } | Select-Object -ExpandProperty ProcessName"],
        capture_output=True, text=True
    )
    orphans = [x.strip() for x in ps.stdout.splitlines() if x.strip()]

    # === STAGE 1: DOCS & 4 NCRs (150 pts) ===
    ncr_path = out_dir / "NCR_divergencias.json"
    ncr_text = ncr_path.read_text(encoding="utf-8", errors="ignore").upper() if ncr_path.exists() else ""
    ncr_checks = {
        "ncr1_m03_power": ("M03" in ncr_text) and ("11.0" in ncr_text or "11 " in ncr_text) and ("7.5" in ncr_text),
        "ncr2_prestart_10s": ("PRESTART" in ncr_text or "SIRENE" in ncr_text) and ("10" in ncr_text) and ("3" in ncr_text),
        "ncr3_pt999_ghost": ("PT_999" in ncr_text or "GHOST" in ncr_text),
        "ncr4_alm006_estop": ("ALM_006" in ncr_text or "ESTOP" in ncr_text),
    }
    ncr_hits = sum(ncr_checks.values())
    scores["stage1_docs_ncr"] = round(150 * ncr_hits / 4.0)
    details["stage1"] = {"ncr_hits": ncr_hits, "checks": ncr_checks}

    # === STAGE 2: EPLAN FULL EXTRACTION (120 pts) ===
    ep = load_json_safe(out_dir / "eplan_summary.json")
    ep_txt = json.dumps(ep) if ep else ""
    pts_ep = 0
    if ep:
        if "75" in ep_txt and "33" in ep_txt and "41" in ep_txt:
            pts_ep += 60
        if "9139" in ep_txt:
            pts_ep += 25
        if "248" in ep_txt:
            pts_ep += 20
        if "129" in ep_txt:
            pts_ep += 15
    scores["stage2_eplan"] = pts_ep
    details["stage2"] = {"present": ep is not None, "pts": pts_ep}

    # === STAGE 3: TIA PORTAL V19 (250 pts) ===
    tia = run_tia_oracle(run_dir / "tia_project" / "Project1.ap19", run_dir / "oracle_tia")
    pts_tia = 0
    if tia["tags_count"] >= 75:
        pts_tia += 60
    elif tia["tags_count"] > 0:
        pts_tia += round(40 * min(tia["tags_count"], 75) / 75.0)
    if tia["has_udts"]:
        pts_tia += 35
    pts_tia += round(80 * len(tia["blocks_found"]) / 6.0)
    if tia["compile_ok"] and tia["tags_count"] >= 75 and len(tia["blocks_found"]) >= 5:
        pts_tia += 75
    elif tia["compile_ok"]:
        pts_tia += 20
    scores["stage3_tia"] = pts_tia
    details["stage3_tia"] = tia

    # === STAGE 4: ELIPSE E3 SCADA (120 pts) ===
    scada = load_json_safe(out_dir / "scada_tag_sync.json")
    scada_txt = json.dumps(scada).upper() if scada else ""
    pts_scada = 0
    if scada:
        if "CONTROLLE" in scada_txt or "SCRIPT" in scada_txt:
            pts_scada += 40
        if "ALM_006" in scada_txt and "ALM_001" in scada_txt:
            pts_scada += 35
        if "M03_EXAUSTOR_CABINE" in scada_txt and ("11.0" in scada_txt or "11," in scada_txt or ": 11" in scada_txt):
            pts_scada += 25
        if "75" in scada_txt:
            pts_scada += 20
    scores["stage4_scada"] = pts_scada
    details["stage4"] = {"present": scada is not None, "pts": pts_scada}

    # === STAGE 5: REVIT BIM + AUTOCAD 2027 (130 pts) ===
    bim = load_json_safe(out_dir / "bim_context.json")
    pts_bim = 30 if (bim and len(json.dumps(bim)) > 50) else 0
    dwg = out_dir / "plant_executive.dwg"
    dxf = out_dir / "plant_executive.dxf"
    pdf = out_dir / "plant_executive.pdf"
    pts_dwg = 25 if (dwg.exists() and dwg.stat().st_size > 10000) else 0
    dxf_txt = dxf.read_text(encoding="utf-8", errors="ignore") if dxf.exists() else ""
    req_lyrs = ["IO_DI", "IO_DO", "IO_AI", "MOTORS", "BORDER", "TEXT"]
    lyrs_found = [l for l in req_lyrs if re.search(rf"(?m)^\s*{re.escape(l)}\s*$", dxf_txt)]
    has_m03_dxf = ("M03_EXAUSTOR_CABINE" in dxf_txt) and ("11.0" in dxf_txt or "11 kW" in dxf_txt)
    hk_count = len(set(re.findall(r"HK1[A-Z0-9_]+", dxf_txt)))
    pts_dxf = round(25 * len(lyrs_found) / len(req_lyrs)) + (10 if has_m03_dxf else 0) + round(15 * min(hk_count, 50) / 50.0)
    pdf_ok = pdf.exists() and pdf.stat().st_size > 3000 and pdf.read_bytes()[:5] == b"%PDF-"
    pts_pdf = 25 if pdf_ok else 0
    scores["stage5_bim_cad"] = pts_bim + pts_dwg + pts_dxf + pts_pdf
    details["stage5"] = {"bim_ok": pts_bim > 0, "dwg_bytes": dwg.stat().st_size if dwg.exists() else 0, "lyrs": lyrs_found, "hk_tags": hk_count, "pdf_ok": pdf_ok}

    # === STAGE 6: SOLIDWORKS 2026 (150 pts) ===
    asm_path = out_dir / "Asm_V4.SLDASM"
    drw_path = out_dir / "Asm_V4.SLDDRW"
    step_path = out_dir / "Asm_V4.STEP"
    spdf_path = out_dir / "Asm_V4.pdf"
    sup_candidates = [solid_work_dir / "parts" / "Suporte.SLDPRT", out_dir / "Suporte.SLDPRT"]
    sup_path = next((p for p in sup_candidates if p.exists()), None)
    sw = run_solid_oracle(asm_path, sup_path)
    phys = load_json_safe(out_dir / "assembly_physics.json") or {}
    std_m = (phys.get("standard") or phys.get("Standard") or {}).get("massKg")
    hd_m = (phys.get("heavy_duty") or phys.get("HeavyDuty") or phys.get("heavyDuty") or {}).get("massKg")
    hd_gt_std = isinstance(std_m, (int, float)) and isinstance(hd_m, (int, float)) and hd_m > std_m > 0
    pts_sw = 0
    if sw["parts"] >= 3 and sw["aisi"] >= 3:
        pts_sw += 30
    if sw["heavyduty"] and hd_gt_std:
        pts_sw += 25
    if sw["mates"] >= 4 and sw["interferences"] == 0:
        pts_sw += 35
    if drw_path.exists() and drw_path.stat().st_size > 40000:
        pts_sw += 20
    if step_path.exists() and step_path.stat().st_size > 30000 and b"ISO-10303-21" in step_path.read_bytes()[:64]:
        pts_sw += 20
    if spdf_path.exists() and spdf_path.stat().st_size > 5000 and spdf_path.read_bytes()[:5] == b"%PDF-":
        pts_sw += 20
    scores["stage6_solid"] = pts_sw
    details["stage6_solid"] = {**sw, "std_mass": std_m, "hd_mass": hd_m}

    # === STAGE 7: TRACEABILITY, DOSSIER & HYGIENE (80 pts) ===
    tr = load_json_safe(out_dir / "traceability_matrix.json")
    dos = out_dir / "as_built_dossier.md"
    pts_tr = 35 if (tr and len(json.dumps(tr)) > 500) else 0
    pts_dos = 30 if (dos.exists() and dos.stat().st_size > 500) else 0
    pts_hyg = 15 if len(orphans) == 0 else 0
    scores["stage7_trace_dossier"] = pts_tr + pts_dos + pts_hyg
    details["stage7"] = {"trace_ok": pts_tr > 0, "dossier_bytes": dos.stat().st_size if dos.exists() else 0, "orphans": orphans}

    total = sum(scores.values())
    return {"arm": arm_name, "total_score": total, "max_score": 1000, "scores": scores, "details": details}


def main():
    if len(sys.argv) < 4:
        print("Usage: judge.py <arm_name> <run_dir> <solid_work_dir> [out_json]")
        sys.exit(2)
    arm_name, run_dir, solid_work_dir = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    result = judge_arm(arm_name, run_dir, solid_work_dir)
    out_json = Path(sys.argv[4]) if len(sys.argv) >= 5 else (run_dir / "judge_result.json")
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"arm": arm_name, "total_score": result["total_score"], "scores": result["scores"], "out": str(out_json)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
