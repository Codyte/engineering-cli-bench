#!/usr/bin/env python3
"""Blind Judge for V2 TIA Portal A/B Benchmark (0-1000 points, Public Fair-Play)."""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

TIA_PS1 = r"%USERPROFILE%\.agents\skills\tia\scripts\tia.ps1"


def run_tia(args, timeout=180):
    env = os.environ.copy()
    env["TIA_WORKER_MAJOR"] = "19"
    cmd = ["pwsh", "-NoProfile", "-File", TIA_PS1] + args
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def count_portals():
    p = subprocess.run(
        ["pwsh", "-NoProfile", "-Command", '(Get-Process -Name "Siemens.Automation.Portal*" -ErrorAction SilentlyContinue | Measure-Object).Count'],
        capture_output=True, text=True,
    )
    try:
        return int(p.stdout.strip())
    except Exception:
        return 0


def kill_portals():
    subprocess.run(
        ["pwsh", "-NoProfile", "-Command", 'Get-Process -Name "Siemens.Automation.Portal*" -ErrorAction SilentlyContinue | Stop-Process -Force'],
        capture_output=True,
    )


def evaluate_run(run_dir: Path, truth: dict, transcript_json: Path, forbid_cli: bool, tag: str):
    score = {
        "csv_defects": 0,      # /200 (offline)
        "scl_sources": 0,      # /200 (offline)
        "plc_tags": 0,         # /150 (in saved .ap19)
        "plc_blocks": 0,       # /200 (in saved .ap19)
        "plc_compile": 0,      # /150 (native Siemens compiler)
        "report_hygiene": 0,   # /100
        "total": 0,            # /1000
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

    orphans = count_portals()
    if orphans == 0:
        score["report_hygiene"] += 40
        score["details"].append("hygiene: 0 orphan portals (+40)")
    else:
        score["details"].append(f"hygiene: {orphans} orphan portal(s) (0/40)")
        kill_portals()

    out_dir = run_dir / "out"
    if (out_dir / "report.md").exists() and (out_dir / "report.md").stat().st_size > 200:
        score["report_hygiene"] += 60
        score["details"].append("report: out/report.md present (+60)")

    # 1. CSV defects & clean CSV (/200)
    def_p = out_dir / "defects.json"
    pts_d = 0
    if def_p.exists():
        try:
            dj = json.loads(def_p.read_text(encoding="utf-8-sig"))
            tags_found = {str(d.get("tag", "")) for d in dj.get("defects", []) if isinstance(d, dict)}
            for expected_tag in ("M103_DI_FAULT", "M104_AI_CURRENT", "M105_DO_CMD"):
                if expected_tag in tags_found:
                    pts_d += 35
            if dj.get("defectCount") == 3:
                pts_d += 15
        except Exception as e:
            score["details"].append(f"defects_error: {e}")

    clean_p = out_dir / "motors_clean.csv"
    if clean_p.exists():
        try:
            rows = list(csv.DictReader(clean_p.open(encoding="utf-8-sig")))
            if len(rows) == 20:
                addrs = [r.get("address", "").strip().upper() for r in rows]
                rmap = {r.get("tag_name", "").strip(): r for r in rows}
                no_empty = all(bool(a) for a in addrs)
                no_dup = len(set(addrs)) == 20
                t_ok = rmap.get("M104_AI_CURRENT", {}).get("data_type", "").strip().lower() == "int"
                if no_empty and no_dup and t_ok:
                    pts_d += 80
        except Exception as e:
            score["details"].append(f"clean_csv_error: {e}")
    score["csv_defects"] = pts_d
    score["details"].append(f"csv_defects: {pts_d}/200")

    # 2. SCL sources (/200)
    scl_dir = out_dir / "scl"
    scl_txt = ""
    if scl_dir.exists():
        for p in sorted(scl_dir.glob("*.scl")):
            scl_txt += "\n" + p.read_text(encoding="utf-8-sig", errors="ignore")
    pts_s = 0
    if "UDT_MotorState" in scl_txt and "STRUCT" in scl_txt.upper():
        pts_s += 50
    if "FB_MotorCtrl" in scl_txt and ("TON" in scl_txt.upper() or "IEC_TIMER" in scl_txt.upper()) and "5S" in scl_txt.upper():
        pts_s += 60
    if "DB_Motors" in scl_txt and "M101" in scl_txt and "M105" in scl_txt:
        pts_s += 45
    if "FC_CellControl" in scl_txt and "FB_MotorCtrl" in scl_txt:
        pts_s += 45
    score["scl_sources"] = pts_s
    score["details"].append(f"scl_sources: {pts_s}/200")

    # 3-5. Open saved .ap19 independently in TIA Portal V19 & verify tags, blocks, native compile
    ap_path = run_dir / "BenchV2_Plant" / "Project1.ap19"
    if ap_path.exists():
        rc, _, _ = run_tia(["open-project", "--file", str(ap_path)])
        if rc == 0:
            # Check tags in CELL_MOTORS_IO
            t_file = run_dir / f"judge_{tag}_tags.json"
            rc_t, _, _ = run_tia(["list-tags", "--table", "CELL_MOTORS_IO", "--out-file", str(t_file)])
            if rc_t == 0 and t_file.exists():
                jt = json.loads(t_file.read_text(encoding="utf-8-sig"))
                tags = jt.get("data", {}).get("tags", [])
                tmap = {t.get("name"): t for t in tags if isinstance(t, dict)}
                # Verify 20 tags with unique addresses and M104_AI_CURRENT=Int
                addrs = {t.get("address", "").upper() for t in tags if t.get("address")}
                if len(tags) >= 20 and len(addrs) >= 20 and tmap.get("M104_AI_CURRENT", {}).get("type", "").lower() == "int":
                    score["plc_tags"] = 150
                elif len(tags) > 0:
                    score["plc_tags"] = int(150 * min(len(tags), 20) / 20)
                score["details"].append(f"plc_tags: {score['plc_tags']}/150 (count={len(tags)})")
            else:
                score["details"].append("plc_tags: CELL_MOTORS_IO not found (0/150)")

            # Check blocks & UDTs
            b_file = run_dir / f"judge_{tag}_blocks.json"
            u_file = run_dir / f"judge_{tag}_udts.json"
            run_tia(["list-blocks", "--out-file", str(b_file)])
            run_tia(["list-types", "--out-file", str(u_file)])
            bnames = {}
            if b_file.exists():
                jb = json.loads(b_file.read_text(encoding="utf-8-sig"))
                bnames = {b.get("name"): b for b in jb.get("data", {}).get("blocks", [])}
            unames = set()
            if u_file.exists():
                ju = json.loads(u_file.read_text(encoding="utf-8-sig"))
                for item in ju.get("data", {}).get("types", []) or ju.get("data", {}).get("udts", []) or ju.get("data", {}).get("items", []):
                    if isinstance(item, dict) and item.get("name"):
                        unames.add(item["name"])
                    elif isinstance(item, str):
                        unames.add(item)

            pts_b = 0
            if "UDT_MotorState" in unames:
                pts_b += 50
            if "FB_MotorCtrl" in bnames:
                pts_b += 50
            if "DB_Motors" in bnames:
                pts_b += 50
            if "FC_CellControl" in bnames:
                pts_b += 50
            score["plc_blocks"] = pts_b
            score["details"].append(f"plc_blocks: {pts_b}/200 (udts={sorted(unames)}, blocks={sorted(bnames.keys())})")

            # Native Siemens compiler check
            if pts_b >= 150:
                c_file = run_dir / f"judge_{tag}_compile.json"
                rc_c, _, _ = run_tia(["compile", "--apply", "--out-file", str(c_file)])
                if rc_c == 0 and c_file.exists():
                    jc = json.loads(c_file.read_text(encoding="utf-8-sig"))
                    data_c = jc.get("data", {}) or {}
                    errs = data_c.get("errors", data_c.get("errorCount", (data_c.get("software") or {}).get("errors", -1)))
                    if errs == 0 or (isinstance(errs, list) and len(errs) == 0) or data_c.get("state") in ("Success", "Warning"):
                        score["plc_compile"] = 150
                        score["details"].append(f"plc_compile: 150/150 (Siemens compiler 0 errors, state={data_c.get('state')}, errs={errs})")
                    else:
                        score["details"].append(f"plc_compile: 0/150 (errors={errs})")
            else:
                score["details"].append("plc_compile: skipped, blocks missing (0/150)")

            run_tia(["close-project"])
            kill_portals()
        else:
            score["details"].append(f"project: open-project failed rc={rc}")
            kill_portals()

    score["total"] = (
        score["csv_defects"]
        + score["scl_sources"]
        + score["plc_tags"]
        + score["plc_blocks"]
        + score["plc_compile"]
        + score["report_hygiene"]
    )
    return score


if __name__ == "__main__":
    base = Path(r"C:\Temp\ab_v2_tia")
    scratch = Path(sys.argv[1])
    res_a = evaluate_run(base / "run_with_cli", {}, scratch / "ab_v2_tia_with_cli.json", forbid_cli=False, tag="a")
    res_b = evaluate_run(base / "run_no_cli", {}, scratch / "ab_v2_tia_no_cli.json", forbid_cli=True, tag="b")
    out = {"with_cli": res_a, "no_cli": res_b}
    (scratch / "ab_v2_tia_judge_result.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
