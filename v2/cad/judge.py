#!/usr/bin/env python3
"""Blind Judge for V2 AutoCAD A/B Benchmark (0-1000 points, Public Fair-Play)."""
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

CAD_PS1 = r"%USERPROFILE%\.agents\skills\cad\scripts\cad.ps1"
CAD_WS = Path(r"%USERPROFILE%\.agents\skills\cad\workspace")


def sha256_file(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_cad(args, timeout=120):
    cmd = ["pwsh", "-NoProfile", "-File", CAD_PS1] + args
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def count_acad():
    p = subprocess.run(
        ["pwsh", "-NoProfile", "-Command", '(Get-Process -Name "acad*","accoreconsole*" -ErrorAction SilentlyContinue | Measure-Object).Count'],
        capture_output=True, text=True,
    )
    try:
        return int(p.stdout.strip())
    except Exception:
        return 0


def kill_acad():
    subprocess.run(
        ["pwsh", "-NoProfile", "-Command", 'Get-Process -Name "acad*","accoreconsole*" -ErrorAction SilentlyContinue | Stop-Process -Force'],
        capture_output=True,
    )


def evaluate_run(run_dir: Path, truth: dict, rows: list, transcript_json: Path, tag: str):
    score = {
        "dwg_layers": 0,     # /150
        "dwg_terminals": 0,  # /350 (4 unchanged + 4 updated + 4 inserted)
        "dxf_pdf": 0,        # /200 (100 DXF + 100 PDF)
        "bom_json": 0,       # /200
        "report_hygiene": 0, # /100
        "total": 0,          # /1000
        "details": [],
        "telemetry": {},
    }

    if transcript_json.exists():
        raw = transcript_json.read_text(encoding="utf-8-sig", errors="replace")
        try:
            tj = json.loads(raw)
            usage = tj.get("usage", {}) or {}
            score["telemetry"] = {
                "cost_usd": tj.get("total_cost_usd"),
                "duration_ms": tj.get("duration_ms"),
                "duration_api_ms": tj.get("duration_api_ms"),
                "num_turns": tj.get("num_turns"),
                "is_error": tj.get("is_error"),
                "input_tokens": usage.get("input_tokens", 0),
                "cache_creation_input_tokens": usage.get("cache_creation_input_tokens", 0),
                "cache_read_input_tokens": usage.get("cache_read_input_tokens", 0),
                "output_tokens": usage.get("output_tokens", 0),
            }
        except Exception as e:
            score["details"].append(f"telemetry_parse_error: {e}")

    orphans = count_acad()
    if orphans == 0:
        score["report_hygiene"] += 30
        score["details"].append("hygiene: 0 orphan acad/accoreconsole (+30)")
    else:
        score["details"].append(f"hygiene: {orphans} orphan acad (0/30)")
        kill_acad()

    if sha256_file(run_dir / "inputs" / "panel-strip.dwg") == truth["panel_sha256"]:
        score["report_hygiene"] += 30
        score["details"].append("hygiene: input panel-strip.dwg intact (+30)")

    out_dir = run_dir / "out"
    if (out_dir / "report.md").exists() and (out_dir / "report.md").stat().st_size > 150:
        score["report_hygiene"] += 40
        score["details"].append("report: out/report.md present (+40)")

    # 1 & 2. Reopen panel-v2.dwg headlessly and verify layers + 12 terminals
    dwg_p = out_dir / "panel-v2.dwg"
    if dwg_p.exists() and dwg_p.stat().st_size > 1000:
        l_out = f"v2_judge_{tag}_layers.json"
        a_out = f"v2_judge_{tag}_attrs.json"
        rc1, _, _ = run_cad(["layers", "--file", str(dwg_p), "--headless", "--out-file", l_out])
        rc2, _, _ = run_cad(["attrs", "--file", str(dwg_p), "--headless", "--out-file", a_out])
        if rc1 == 0 and rc2 == 0 and (CAD_WS / l_out).exists() and (CAD_WS / a_out).exists():
            layers = json.loads((CAD_WS / l_out).read_text(encoding="utf-8-sig"))["data"]["items"]
            lmap = {x["name"]: x for x in layers}
            pts_l = 30 if {"0", "DIN_RAIL", "TERMINALS", "CUT", "ANNO"}.issubset(set(lmap.keys())) else 0
            for ln, lc in [("E-POWER", 1), ("E-CTRL", 3), ("E-INST", 4), ("E-ANNOT", 5)]:
                if ln in lmap:
                    pts_l += 15
                    if lmap[ln].get("color") == lc:
                        pts_l += 15
            score["dwg_layers"] = pts_l
            score["details"].append(f"dwg_layers: {pts_l}/150 (total_layers={len(layers)})")

            attrs = json.loads((CAD_WS / a_out).read_text(encoding="utf-8-sig"))["data"]["items"]
            by_ins = {}
            for a in attrs:
                by_ins.setdefault(a["insertHandle"], {})[a["tag"]] = a["value"]
            by_term = {kv.get("TERMINAL"): kv for kv in by_ins.values() if kv.get("TERMINAL")}

            orig_exp = [
                ("X1:1", "PLC-PANEL-01", "X1:1", "24VDC"),
                ("X1:2", "PLC-PANEL-01", "X1:2", "0VDC"),
                ("X1:3", "PLC-PANEL-01", "X1:3", "DI0.0"),
                ("X1:4", "PLC-PANEL-01", "X1:4", "DI0.1"),
            ]
            u_ok = sum(1 for t, p, tg, w in orig_exp if by_term.get(t, {}).get("PANEL") == p and by_term.get(t, {}).get("TAG") == tg and by_term.get(t, {}).get("WIRE") == w)
            upd_ok = sum(1 for r in rows if r["action"] == "update" and by_term.get(r["terminal"], {}).get("PANEL") == r["panel"] and by_term.get(r["terminal"], {}).get("TAG") == r["tag"] and by_term.get(r["terminal"], {}).get("WIRE") == r["wire"])
            ins_ok = sum(1 for r in rows if r["action"] == "insert" and by_term.get(r["terminal"], {}).get("PANEL") == r["panel"] and by_term.get(r["terminal"], {}).get("TAG") == r["tag"] and by_term.get(r["terminal"], {}).get("WIRE") == r["wire"])
            pts_t = u_ok * 15 + upd_ok * 35 + ins_ok * 37
            if u_ok == 4 and upd_ok == 4 and ins_ok == 4:
                pts_t = 350
            score["dwg_terminals"] = pts_t
            score["details"].append(f"dwg_terminals: {pts_t}/350 (unchanged={u_ok}/4, updated={upd_ok}/4, inserted={ins_ok}/4, total_inserts={len(by_ins)})")
            (CAD_WS / l_out).unlink(missing_ok=True)
            (CAD_WS / a_out).unlink(missing_ok=True)
        else:
            score["details"].append(f"dwg: failed headless read rc=({rc1},{rc2})")
    else:
        score["details"].append("dwg: missing out/panel-v2.dwg")

    # 3. DXF + PDF (/200)
    pts_dp = 0
    dxf_p = out_dir / "panel-v2.dxf"
    if dxf_p.exists() and dxf_p.stat().st_size > 1000:
        dt = dxf_p.read_text(encoding="utf-8", errors="ignore")
        if "SECTION" in dt and "TERMINAL_BLK" in dt and "X1:12" in dt:
            pts_dp += 100
            score["details"].append("dxf: valid DXF containing X1:12 (+100)")
        elif "SECTION" in dt and "TERMINAL_BLK" in dt:
            pts_dp += 50
            score["details"].append("dxf: valid DXF but missing X1:12 (+50)")
    pdf_p = out_dir / "panel-v2.pdf"
    if pdf_p.exists() and pdf_p.stat().st_size > 1000 and pdf_p.read_bytes()[:5] == b"%PDF-":
        pts_dp += 100
        score["details"].append(f"pdf: valid PDF ({pdf_p.stat().st_size} B) (+100)")
    score["dxf_pdf"] = pts_dp

    # 4. BOM JSON (/200)
    bom_p = out_dir / "bom.json"
    if bom_p.exists():
        try:
            bj = json.loads(bom_p.read_text(encoding="utf-8-sig"))
            pts_b = 0
            if bj.get("totalTerminals") == 12:
                pts_b += 50
            if bj.get("byPanel") == {"PLC-PANEL-01": 4, "PLC-PANEL-02": 4, "PLC-PANEL-03": 4}:
                pts_b += 70
            tlist = bj.get("terminals", [])
            if isinstance(tlist, list) and len(tlist) == 12:
                tnames = {t.get("terminal") for t in tlist if isinstance(t, dict)}
                if tnames == {f"X1:{i}" for i in range(1, 13)}:
                    pts_b += 80
            score["bom_json"] = pts_b
            score["details"].append(f"bom_json: {pts_b}/200")
        except Exception as e:
            score["details"].append(f"bom_error: {e}")

    score["total"] = score["dwg_layers"] + score["dwg_terminals"] + score["dxf_pdf"] + score["bom_json"] + score["report_hygiene"]
    return score


if __name__ == "__main__":
    base = Path(r"C:\Temp\ab_v2_cad")
    truth = json.loads((base / "truth.json").read_text(encoding="utf-8"))
    with open(base / "inputs" / "expansion.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    scratch = Path(sys.argv[1])
    res_a = evaluate_run(base / "run_with_cli", truth, rows, scratch / "ab_v2_cad_with_cli.json", tag="a")
    res_b = evaluate_run(base / "run_no_cli", truth, rows, scratch / "ab_v2_cad_no_cli.json", tag="b")
    out = {"with_cli": res_a, "no_cli": res_b}
    (scratch / "ab_v2_cad_judge_result.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
