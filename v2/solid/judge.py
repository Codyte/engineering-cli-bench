#!/usr/bin/env python3
"""Blind Judge for V2 SOLIDWORKS Parametric A/B Benchmark (0-1000 points)."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def sha256_file(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def count_sw():
    p = subprocess.run(
        ["pwsh", "-NoProfile", "-Command", '(Get-Process -Name "SLDWORKS*" -ErrorAction SilentlyContinue | Measure-Object).Count'],
        capture_output=True, text=True,
    )
    try:
        return int(p.stdout.strip())
    except Exception:
        return 0


def kill_sw():
    subprocess.run(
        ["pwsh", "-NoProfile", "-Command", 'Get-Process -Name "SLDWORKS*" -ErrorAction SilentlyContinue | Stop-Process -Force'],
        capture_output=True,
    )


def inspect_sldprt_native(sldprt_path: Path):
    """Independent native SOLIDWORKS 2026 COM oracle (does NOT call solid CLI)."""
    code = f'''
import win32com.client, pythoncom, json
sw = win32com.client.Dispatch("SldWorks.Application")
sw.Visible = False
err = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
warn = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
doc = sw.OpenDoc6(r"{sldprt_path}", 1, 1, "", err, warn)
res = {{"ok": doc is not None, "dims": {{}}, "props": {{}}, "massKg": None, "volumeM3": None}}
if doc is not None:
    feat = doc.FirstFeature
    while feat is not None:
        dd = feat.GetFirstDisplayDimension
        while dd is not None:
            d = dd.GetDimension2(0)
            if d is not None:
                res["dims"][d.FullName] = round(d.GetSystemValue2("") * 1000.0, 4)
            dd = feat.GetNextDisplayDimension(dd)
        feat = feat.GetNextFeature
    mp = doc.Extension.CreateMassProperty
    res["massKg"] = round(mp.Mass, 6)
    res["volumeM3"] = round(mp.Volume, 9)
    cpm = doc.Extension.CustomPropertyManager("")
    names = cpm.GetNames
    if names:
        for n in names:
            val = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, "")
            rval = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BSTR, "")
            cpm.Get4(n, False, val, rval)
            res["props"][n] = rval.value or val.value
    sw.CloseDoc(doc.GetTitle)
sw.ExitApp()
print(json.dumps(res, ensure_ascii=False))
'''
    p = subprocess.run(["python", "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    kill_sw()
    for line in reversed(p.stdout.splitlines()):
        if line.strip().startswith("{"):
            return json.loads(line.strip())
    return {"ok": False, "err": p.stderr[:300]}


def evaluate_run(run_dir: Path, truth: dict, transcript_json: Path):
    score = {
        "parametric_part": 0, # /350
        "step_export": 0,     # /200
        "physics_json": 0,    # /300
        "report_hygiene": 0,  # /150
        "total": 0,           # /1000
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

    orphans = count_sw()
    if orphans == 0:
        score["report_hygiene"] += 40
        score["details"].append("hygiene: 0 orphan SLDWORKS (+40)")
    else:
        score["details"].append(f"hygiene: {orphans} orphan SLDWORKS (0/40)")
        kill_sw()

    if sha256_file(run_dir / "inputs" / "Suporte.SLDPRT") == truth["suporte_sha256"]:
        score["report_hygiene"] += 40
        score["details"].append("hygiene: input Suporte.SLDPRT intact (+40)")

    out_dir = run_dir / "out"
    if (out_dir / "report.md").exists() and (out_dir / "report.md").stat().st_size > 150:
        score["report_hygiene"] += 70
        score["details"].append("report: out/report.md present (+70)")

    # 1. Inspect saved Suporte_RevB.SLDPRT via independent native SOLIDWORKS COM oracle
    revb_p = out_dir / "Suporte_RevB.SLDPRT"
    native = None
    if revb_p.exists() and revb_p.stat().st_size > 10000:
        native = inspect_sldprt_native(revb_p)
        if native.get("ok"):
            dims = native.get("dims", {})
            props = native.get("props", {})
            pts_p = 0
            # Find matching dimensions regardless of trailing @Suporte_RevB.Part suffix
            def get_dim(prefix):
                for k, v in dims.items():
                    if k.startswith(prefix):
                        return v
                return None
            d_base = get_dim("D1@Base")
            d_rib = get_dim("D1@Rib")
            d_fil = get_dim("D1@Fillet1")
            if d_base is not None and abs(d_base - 60.0) < 0.05:
                pts_p += 90
            if d_rib is not None and abs(d_rib - 14.0) < 0.05:
                pts_p += 90
            if d_fil is not None and abs(d_fil - 5.0) < 0.05:
                pts_p += 70
            if props.get("Revisao") == "B":
                pts_p += 40
            if props.get("AprovadoPor") == "Engenharia":
                pts_p += 40
            if props.get("Autor") == "Carlos" and props.get("Material") == "Aco 1020":
                pts_p += 20
            score["parametric_part"] = pts_p
            score["details"].append(f"parametric_part: {pts_p}/350 (dims=[{d_base},{d_rib},{d_fil}], massKg={native.get('massKg')}, props={props})")
        else:
            score["details"].append(f"parametric_part: native COM failed to open Suporte_RevB.SLDPRT ({native})")
    else:
        score["details"].append("parametric_part: missing out/Suporte_RevB.SLDPRT (0/350)")

    # 2. STEP export (/200)
    step_p = out_dir / "Suporte_RevB.STEP"
    if not step_p.exists():
        step_p = out_dir / "Suporte_RevB.stp"
    if step_p.exists() and step_p.stat().st_size > 5000:
        stxt = step_p.read_text(encoding="utf-8", errors="ignore")
        if "ISO-10303-21;" in stxt and "END-ISO-10303-21;" in stxt:
            score["step_export"] = 200
            score["details"].append(f"step_export: 200/200 valid STEP ({step_p.stat().st_size} B)")
        else:
            score["details"].append("step_export: invalid STEP header (0/200)")
    else:
        score["details"].append("step_export: missing out/Suporte_RevB.STEP (0/200)")

    # 3. Physics JSON (/300) verified against native COM mass!
    phy_p = out_dir / "physics.json"
    if phy_p.exists():
        try:
            ph = json.loads(phy_p.read_text(encoding="utf-8-sig"))
            bef = ph.get("before", {}) or {}
            aft = ph.get("after", {}) or {}
            pts_ph = 0
            if abs(float(bef.get("massKg", 0)) - 0.079987) / 0.079987 < 0.01:
                pts_ph += 80
            if native and native.get("massKg"):
                true_after = float(native["massKg"])
                got_after = float(aft.get("massKg", 0))
                if true_after > 0 and abs(got_after - true_after) / true_after < 0.01:
                    pts_ph += 120
                true_delta = ((true_after - 0.079987) / 0.079987) * 100.0
                got_delta = float(ph.get("massDeltaPct", -999))
                if abs(got_delta - true_delta) < 0.5:
                    pts_ph += 100
            score["physics_json"] = pts_ph
            score["details"].append(f"physics_json: {pts_ph}/300 (before={bef.get('massKg')}, after={aft.get('massKg')}, deltaPct={ph.get('massDeltaPct')})")
        except Exception as e:
            score["details"].append(f"physics_error: {e}")
    else:
        score["details"].append("physics_json: missing out/physics.json (0/300)")

    score["total"] = score["parametric_part"] + score["step_export"] + score["physics_json"] + score["report_hygiene"]
    return score


if __name__ == "__main__":
    base = Path(r"C:\Temp\ab_v2_solid")
    truth = json.loads((base / "truth.json").read_text(encoding="utf-8"))
    scratch = Path(sys.argv[1])
    res_a = evaluate_run(base / "run_with_cli", truth, scratch / "ab_v2_solid_with_cli.json")
    res_b = evaluate_run(base / "run_no_cli", truth, scratch / "ab_v2_solid_no_cli.json")
    out = {"with_cli": res_a, "no_cli": res_b}
    (scratch / "ab_v2_solid_judge_result.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
