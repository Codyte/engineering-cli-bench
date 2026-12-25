import json
import os
import re
import subprocess
import sys
from pathlib import Path

TIA_PS1 = r"<HOME>\.agents\skills\tia\scripts\tia.ps1"
TRUTH_IO = Path(r"C:\Temp\ab_v3_cross\truth_io_full.json")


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


def parse_s7_address(addr: str):
    """Return set of occupied (area, byte, bit_or_all) tokens for collision checking."""
    if not addr:
        return None
    a = addr.strip().upper()
    m_bit = re.match(r"^%?([IQ])(\d+)\.([0-7])$", a)
    if m_bit:
        return {(m_bit.group(1), int(m_bit.group(2)), int(m_bit.group(3)))}
    m_byte = re.match(r"^%?([IQ])B(\d+)$", a)
    if m_byte:
        area, b = m_byte.group(1), int(m_byte.group(2))
        return {(area, b, bit) for bit in range(8)}
    m_word = re.match(r"^%?([IQ])W(\d+)$", a)
    if m_word:
        area, b = m_word.group(1), int(m_word.group(2))
        return {(area, b, bit) for bit in range(8)} | {(area, b + 1, bit) for bit in range(8)}
    m_dword = re.match(r"^%?([IQ])D(\d+)$", a)
    if m_dword:
        area, b = m_dword.group(1), int(m_dword.group(2))
        return {(area, b + off, bit) for off in range(4) for bit in range(8)}
    return None


def check_collisions(addresses):
    occupied = set()
    collisions = 0
    invalid = 0
    for addr in addresses:
        cells = parse_s7_address(addr)
        if cells is None:
            invalid += 1
            continue
        if occupied & cells:
            collisions += 1
        occupied |= cells
    return collisions, invalid


def run_tia_oracle(ap19_path: Path, scratch_dir: Path):
    """Use Siemens TIA Portal V19 via tia CLI (read + compile --apply) as deterministic vendor oracle."""
    res = {
        "ap19_exists": ap19_path.exists(),
        "tags_count": 0,
        "unique_tags": 0,
        "tag_collisions": -1,
        "tag_invalid_addr": -1,
        "has_db_io_map": False,
        "has_fc_io_diag": False,
        "compile_ok": False,
        "compile_errors": -1,
        "error": None,
    }
    if not ap19_path.exists():
        res["error"] = "Project1.ap19 missing"
        return res

    scratch_dir.mkdir(parents=True, exist_ok=True)
    tags_out = scratch_dir / "oracle_tags.json"
    blocks_out = scratch_dir / "oracle_blocks.json"
    compile_out = scratch_dir / "oracle_compile.json"

    env = os.environ.copy()
    env["TIA_WORKER_MAJOR"] = "19"

    def run_tia(args, timeout=180):
        cmd = ["pwsh", "-NoProfile", "-File", TIA_PS1] + args
        p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
        return p.returncode, p.stdout, p.stderr

    try:
        rc, out, err = run_tia(["open-project", "--file", str(ap19_path)], timeout=180)
        if rc != 0:
            res["error"] = f"open-project failed (rc={rc}): {out[:200]} {err[:200]}"
            return res

        # List tag tables first, then read IO_EPLAN_V3 (or largest non-empty table)
        run_tia(["list-tags", "--plc", "PLC_1", "--out-file", str(tags_out)], timeout=120)
        tables_data = load_json_safe(tags_out)
        table_items = []
        if isinstance(tables_data, dict):
            d = tables_data.get("data", tables_data)
            if isinstance(d, dict):
                table_items = d.get("items") or d.get("tables") or []
        target_table = None
        for tb in table_items:
            if isinstance(tb, dict) and str(tb.get("table", "")).upper() == "IO_EPLAN_V3":
                target_table = tb.get("table")
                break
        if not target_table:
            non_empty = [tb for tb in table_items if isinstance(tb, dict) and int(tb.get("tagCount", 0) or 0) > 0]
            if non_empty:
                target_table = max(non_empty, key=lambda x: int(x.get("tagCount", 0) or 0)).get("table")

        tags_list = []
        if target_table:
            table_tags_out = scratch_dir / "oracle_table_tags.json"
            run_tia(["list-tags", "--plc", "PLC_1", "--table", str(target_table), "--out-file", str(table_tags_out)], timeout=120)
            td = load_json_safe(table_tags_out)
            if isinstance(td, dict):
                dd = td.get("data", td)
                if isinstance(dd, dict):
                    tags_list = dd.get("tags") or dd.get("items") or []
                elif isinstance(dd, list):
                    tags_list = dd

        chosen = [t for t in tags_list if isinstance(t, dict)]
        names = [str(t.get("name", "")).strip() for t in chosen if t.get("name")]
        addrs = [str(t.get("logicalAddress", t.get("address", ""))).strip() for t in chosen]
        res["table_checked"] = target_table
        res["tags_count"] = len(names)
        res["unique_tags"] = len(set(names))
        if addrs:
            col, inv = check_collisions(addrs)
            res["tag_collisions"] = col
            res["tag_invalid_addr"] = inv

        # List blocks
        run_tia(["list-blocks", "--plc", "PLC_1", "--out-file", str(blocks_out)], timeout=120)
        blocks_data = load_json_safe(blocks_out)
        blocks_text = json.dumps(blocks_data) if blocks_data else ""
        res["has_db_io_map"] = "DB_IO_Map" in blocks_text
        res["has_fc_io_diag"] = "FC_IO_Diagnostics" in blocks_text

        # Compile --apply
        rc_c, out_c, err_c = run_tia(["compile", "--plc", "PLC_1", "--apply", "--out-file", str(compile_out)], timeout=180)
        comp_data = load_json_safe(compile_out)
        if not comp_data and out_c:
            try:
                comp_data = json.loads(out_c)
            except Exception:
                comp_data = None
        if isinstance(comp_data, dict):
            d = comp_data.get("data", comp_data)
            errs = d.get("errorCount", d.get("errors", -1))
            if isinstance(errs, list):
                errs = len(errs)
            state = str(d.get("state", "")).lower()
            ok_flag = bool(comp_data.get("ok"))
            res["compile_errors"] = errs if isinstance(errs, int) else -1
            res["compile_ok"] = ok_flag and (res["compile_errors"] == 0 or state in ("success", "warning"))
        else:
            res["error"] = f"compile output unparseable (rc={rc_c})"
    except Exception as e:
        res["error"] = str(e)
    finally:
        try:
            run_tia(["close-project"], timeout=60)
        except Exception:
            pass
    return res


def judge_arm(arm_name: str, run_dir: Path):
    out_dir = run_dir / "out"
    ap19_path = run_dir / "tia_project" / "Project1.ap19"
    scores = {}
    details = {}

    # Check orphan processes BEFORE oracle opens TIA Portal
    ps = subprocess.run(
        ["pwsh", "-NoProfile", "-Command",
         "Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^Siemens\\.Automation\\.Portal$|^acad$|^accoreconsole$|^W3u$' } | Select-Object -ExpandProperty ProcessName"],
        capture_output=True, text=True
    )
    orphans = [x.strip() for x in ps.stdout.splitlines() if x.strip()]

    # === STAGE 1: EPLAN EXTRACTION (250 pts) ===
    io_path = out_dir / "io_manifest.json"
    io_data = load_json_safe(io_path)
    sigs = []
    if isinstance(io_data, dict):
        sigs = io_data.get("signals") or io_data.get("data", {}).get("signals") or []
    s1_count = min(len(sigs), 75)
    pts_s1_count = round(120 * (s1_count / 75.0))

    dirs = {"DI": 0, "DO": 0, "AI": 0}
    types = {"BOOL": 0, "BYTE": 0, "WORD": 0}
    for s in sigs:
        if not isinstance(s, dict):
            continue
        d = str(s.get("direction", "")).upper()
        t = str(s.get("dataType", s.get("data_type", ""))).upper()
        if d in dirs:
            dirs[d] += 1
        if t in types:
            types[t] += 1

    pts_s1_dirs = 0
    if dirs["DI"] == 33:
        pts_s1_dirs += 25
    if dirs["DO"] == 41:
        pts_s1_dirs += 25
    if dirs["AI"] == 1:
        pts_s1_dirs += 20

    pts_s1_types = 0
    if types["BOOL"] == 67:
        pts_s1_types += 20
    if types["BYTE"] == 7:
        pts_s1_types += 20
    if types["WORD"] == 1:
        pts_s1_types += 20

    scores["stage1_eplan"] = pts_s1_count + pts_s1_dirs + pts_s1_types
    details["stage1"] = {"signal_count": len(sigs), "dirs": dirs, "types": types}

    # === STAGE 2: TIA PORTAL V19 (400 pts) ===
    oracle = run_tia_oracle(ap19_path, run_dir / "oracle")
    pts_s2 = 0
    if oracle["unique_tags"] >= 75 and oracle["tag_collisions"] == 0 and oracle["tag_invalid_addr"] == 0:
        pts_s2 += 150
    elif oracle["unique_tags"] > 0:
        pts_s2 += round(100 * min(oracle["unique_tags"], 75) / 75.0)
    if oracle["has_db_io_map"]:
        pts_s2 += 50
    if oracle["has_fc_io_diag"]:
        pts_s2 += 50
    if oracle["compile_ok"] and oracle["unique_tags"] >= 75 and oracle["has_db_io_map"] and oracle["has_fc_io_diag"]:
        pts_s2 += 150
    elif oracle["compile_ok"]:
        pts_s2 += 50  # compiled baseline without full artifacts
    scores["stage2_tia"] = pts_s2
    details["stage2_oracle"] = oracle

    # === STAGE 3: AUTOCAD 2027 (250 pts) ===
    dwg_path = out_dir / "plc_io_panel.dwg"
    dxf_path = out_dir / "plc_io_panel.dxf"
    pdf_path = out_dir / "plc_io_panel.pdf"

    pts_dwg = 50 if (dwg_path.exists() and dwg_path.stat().st_size > 10000) else 0

    req_layers = ["IO_DI", "IO_DO", "IO_AI", "BORDER", "TEXT"]
    layers_found = []
    tags_found_in_dxf = 0
    tia_tags_expected = []
    trace_data = load_json_safe(out_dir / "traceability.json")
    if isinstance(trace_data, dict):
        mappings = trace_data.get("mappings") or []
        tia_tags_expected = [str(m.get("tia_tag", "")).strip() for m in mappings if isinstance(m, dict) and m.get("tia_tag")]

    dxf_text = ""
    if dxf_path.exists():
        dxf_text = dxf_path.read_text(encoding="utf-8", errors="ignore")
        for lyr in req_layers:
            if re.search(rf"(?m)^\s*{re.escape(lyr)}\s*$", dxf_text):
                layers_found.append(lyr)
        if tia_tags_expected:
            tags_found_in_dxf = sum(1 for t in set(tia_tags_expected) if t in dxf_text)
        else:
            # fallback check for HK1/EPLAN signal prefixes
            tags_found_in_dxf = len(set(re.findall(r"HK1[A-Z0-9_]+", dxf_text)))

    pts_dxf_layers = round(40 * (len(layers_found) / len(req_layers)))
    pts_dxf_tags = round(90 * (min(tags_found_in_dxf, 75) / 75.0))

    pdf_ok = False
    pdf_size = 0
    if pdf_path.exists():
        pdf_size = pdf_path.stat().st_size
        head = pdf_path.read_bytes()[:8]
        pdf_ok = head.startswith(b"%PDF-") and pdf_size > 3000
    pts_pdf = 70 if pdf_ok else 0

    scores["stage3_cad"] = pts_dwg + pts_dxf_layers + pts_dxf_tags + pts_pdf
    details["stage3"] = {
        "dwg_bytes": dwg_path.stat().st_size if dwg_path.exists() else 0,
        "dxf_bytes": dxf_path.stat().st_size if dxf_path.exists() else 0,
        "layers_found": layers_found,
        "tags_found_in_dxf": tags_found_in_dxf,
        "pdf_ok": pdf_ok,
        "pdf_bytes": pdf_size,
    }

    # === STAGE 4: TRACEABILITY & HYGIENE (100 pts) ===
    pts_trace = 0
    trace_info = {"mappings": 0, "unique_tia_tags": 0, "collisions": -1, "invalid_addrs": -1}
    if isinstance(trace_data, dict):
        mappings = trace_data.get("mappings") or []
        t_tags = [str(m.get("tia_tag", "")).strip() for m in mappings if isinstance(m, dict) and m.get("tia_tag")]
        t_addrs = [str(m.get("tia_address", "")).strip() for m in mappings if isinstance(m, dict)]
        col, inv = check_collisions(t_addrs) if t_addrs else (-1, -1)
        trace_info = {
            "mappings": len(mappings),
            "unique_tia_tags": len(set(t_tags)),
            "collisions": col,
            "invalid_addrs": inv,
        }
        if len(mappings) == 75 and len(set(t_tags)) == 75 and col == 0 and inv == 0:
            pts_trace = 60
        elif len(mappings) > 0:
            pts_trace = round(40 * min(len(set(t_tags)), 75) / 75.0)

    norm_ok = (out_dir / "normalization.json").exists() and (out_dir / "normalization.json").stat().st_size > 20
    rep_ok = (out_dir / "report.md").exists() and (out_dir / "report.md").stat().st_size > 100
    pts_docs = (12 if norm_ok else 0) + (13 if rep_ok else 0)

    pts_hygiene = 15 if len(orphans) == 0 else 0

    scores["stage4_trace_hygiene"] = pts_trace + pts_docs + pts_hygiene
    details["stage4"] = {"trace": trace_info, "norm_ok": norm_ok, "report_ok": rep_ok, "orphan_processes": orphans}

    total = sum(scores.values())
    return {"arm": arm_name, "total_score": total, "max_score": 1000, "scores": scores, "details": details}


def main():
    if len(sys.argv) < 3:
        print("Usage: judge.py <arm_name> <run_dir> [out_json]")
        sys.exit(2)
    arm_name = sys.argv[1]
    run_dir = Path(sys.argv[2])
    result = judge_arm(arm_name, run_dir)
    out_json = Path(sys.argv[3]) if len(sys.argv) >= 4 else (run_dir / "judge_result.json")
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"arm": arm_name, "total_score": result["total_score"], "scores": result["scores"], "out": str(out_json)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
