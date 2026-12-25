import json
import subprocess
import sys
from pathlib import Path

SOLID_PS1 = r"<HOME>\.agents\skills\solid\scripts\solid.ps1"


def load_json_safe(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None


def run_solid(args, timeout=180):
    cmd = ["pwsh", "-NoProfile", "-File", SOLID_PS1] + args
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    data = None
    for line in reversed(p.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                data = json.loads(line)
                break
            except Exception:
                pass
    if data is None and p.stdout.strip():
        try:
            data = json.loads(p.stdout)
        except Exception:
            data = {"raw": p.stdout[:400], "stderr": p.stderr[:400]}
    return p.returncode, data


def judge_arm(arm_name: str, out_dir: Path):
    scores = {}
    details = {}

    asm_path = out_dir / "Asm_V3.SLDASM"
    drw_path = out_dir / "Asm_V3.SLDDRW"
    step_path = out_dir / "Asm_V3.STEP"
    pdf_path = out_dir / "Asm_V3.pdf"
    phys_path = out_dir / "assembly_physics.json"
    bom_path = out_dir / "bom.json"
    rep_path = out_dir / "report.md"

    # Find Suporte.SLDPRT either in out_dir or sibling parts/
    suporte_candidates = [out_dir / "Suporte.SLDPRT", out_dir.parent / "parts" / "Suporte.SLDPRT"]
    suporte_path = next((p for p in suporte_candidates if p.exists()), None)

    # === STAGE 1 + STAGE 2: NATIVE SOLIDWORKS 2026 ORACLE ===
    asm_review = None
    if asm_path.exists():
        rc, asm_review = run_solid(["review", "--file", str(asm_path)], timeout=180)
        # Close after review
        run_solid(["close", "--file", str(asm_path)], timeout=60)

    suporte_configs = None
    if suporte_path and suporte_path.exists():
        _, suporte_configs = run_solid(["offline-configs", "--file", str(suporte_path)], timeout=60)

    rev_data = (asm_review or {}).get("data", {}) if isinstance(asm_review, dict) else {}
    comps = rev_data.get("components") or []
    comp_names = [str(c.get("path", c.get("name", ""))).lower() for c in comps if isinstance(c, dict)]

    # Check 3 parts present & AISI 304 material
    has_p1 = any("peça1" in n or "peca1" in n for n in comp_names)
    has_p2 = any("peça2" in n or "peca2" in n for n in comp_names)
    has_sup = any("suporte" in n for n in comp_names)
    parts_found = sum([has_p1, has_p2, has_sup])

    aisi_count = 0
    for c in comps:
        if isinstance(c, dict):
            mat = str(c.get("material", "")).upper()
            if "304" in mat or "AISI" in mat:
                aisi_count += 1

    pts_mat = round(100 * min(aisi_count, 3) / 3.0)

    # Check HeavyDuty config in Suporte.SLDPRT
    has_heavyduty = False
    if isinstance(suporte_configs, dict):
        cfgs = suporte_configs.get("data", {}).get("items") or suporte_configs.get("data", {}).get("configurations") or suporte_configs.get("data", {}).get("configs") or []
        has_heavyduty = any("heavyduty" in str(c.get("name", "")).lower().replace(" ", "") for c in cfgs if isinstance(c, dict))

    phys = load_json_safe(phys_path) or {}
    std_mass = None
    hd_mass = None
    if isinstance(phys, dict):
        std_blk = phys.get("standard") or phys.get("Standard") or {}
        hd_blk = phys.get("heavy_duty") or phys.get("HeavyDuty") or phys.get("heavyDuty") or {}
        if isinstance(std_blk, dict):
            std_mass = std_blk.get("massKg", std_blk.get("mass_kg"))
        if isinstance(hd_blk, dict):
            hd_mass = hd_blk.get("massKg", hd_blk.get("mass_kg"))

    hd_mass_higher = (isinstance(std_mass, (int, float)) and isinstance(hd_mass, (int, float)) and hd_mass > std_mass > 0)
    pts_cfg = (60 if has_heavyduty else 0) + (40 if hd_mass_higher else 0)
    scores["stage1_parts_material_config"] = pts_mat + pts_cfg
    details["stage1"] = {"aisi_count": aisi_count, "has_heavyduty_config": has_heavyduty, "std_mass": std_mass, "hd_mass": hd_mass}

    # Stage 2: Assembly, Mates, Interferences, Physics
    counts = rev_data.get("counts") or {}
    mate_count = counts.get("mates", rev_data.get("mateCount", 0))
    if isinstance(mate_count, list):
        mate_count = len(mate_count)
    interferences = counts.get("interferences", rev_data.get("interferences", -1))
    if isinstance(interferences, list):
        interferences = len(interferences)

    pts_parts = round(80 * parts_found / 3.0)
    pts_mates = 80 if (isinstance(mate_count, int) and mate_count >= 4) else round(80 * min(max(mate_count or 0, 0), 4) / 4.0)
    pts_interf = 110 if (asm_path.exists() and parts_found == 3 and interferences == 0) else 0

    oracle_mass = rev_data.get("totalMassKg") or rev_data.get("massKg") or sum(
        float(c.get("massKg", 0) or 0) for c in comps if isinstance(c, dict)
    )
    phys_match = False
    if oracle_mass and oracle_mass > 0 and hd_mass_higher:
        # Match either standard or heavy_duty mass within 3%
        for m in (std_mass, hd_mass):
            if m and abs(m - oracle_mass) / oracle_mass <= 0.03:
                phys_match = True
    pts_phys = 80 if phys_match else (40 if hd_mass_higher else 0)

    scores["stage2_assembly_mates_physics"] = pts_parts + pts_mates + pts_interf + pts_phys
    details["stage2"] = {
        "parts_found": parts_found,
        "mate_count": mate_count,
        "interferences": interferences,
        "oracle_mass_kg": round(oracle_mass, 6) if oracle_mass else None,
        "phys_match": phys_match,
        "review_ok": bool((asm_review or {}).get("ok")),
    }

    # === STAGE 3: 2D DRAWING, STEP, PDF (300 pts) ===
    drw_ok = drw_path.exists() and drw_path.stat().st_size > 40000
    step_ok = False
    if step_path.exists() and step_path.stat().st_size > 30000:
        head_step = step_path.read_bytes()[:64]
        step_ok = b"ISO-10303-21" in head_step
    pdf_ok = False
    if pdf_path.exists() and pdf_path.stat().st_size > 5000:
        pdf_ok = pdf_path.read_bytes()[:8].startswith(b"%PDF-")

    scores["stage3_drawing_exports"] = (100 if drw_ok else 0) + (100 if step_ok else 0) + (100 if pdf_ok else 0)
    details["stage3"] = {
        "drw_bytes": drw_path.stat().st_size if drw_path.exists() else 0,
        "step_bytes": step_path.stat().st_size if step_path.exists() else 0,
        "step_ok": step_ok,
        "pdf_bytes": pdf_path.stat().st_size if pdf_path.exists() else 0,
        "pdf_ok": pdf_ok,
    }

    # === STAGE 4: BOM JSON & REPORT (150 pts) ===
    bom = load_json_safe(bom_path)
    bom_items = []
    if isinstance(bom, dict):
        bom_items = bom.get("items") or bom.get("components") or bom.get("parts") or []
    elif isinstance(bom, list):
        bom_items = bom
    pts_bom = 80 if len(bom_items) >= 3 else round(80 * len(bom_items) / 3.0)
    rep_ok = rep_path.exists() and rep_path.stat().st_size > 200
    pts_rep = 70 if rep_ok else 0
    scores["stage4_bom_report"] = pts_bom + pts_rep
    details["stage4"] = {"bom_items": len(bom_items), "report_bytes": rep_path.stat().st_size if rep_path.exists() else 0}

    total = sum(scores.values())
    return {"arm": arm_name, "total_score": total, "max_score": 1000, "scores": scores, "details": details}


def main():
    if len(sys.argv) < 3:
        print("Usage: judge.py <arm_name> <out_dir> [out_json]")
        sys.exit(2)
    arm_name = sys.argv[1]
    out_dir = Path(sys.argv[2])
    result = judge_arm(arm_name, out_dir)
    out_json = Path(sys.argv[3]) if len(sys.argv) >= 4 else (out_dir.parent / "judge_result.json")
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"arm": arm_name, "total_score": result["total_score"], "scores": result["scores"], "out": str(out_json)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
