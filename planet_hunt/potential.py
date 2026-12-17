"""Potential Exoplanet Identified category (Sonam, Dec 17 2026).

Entry only when ALL hold: FPP < 0.15, measured depth > 800 ppm,
shape gate pass, centroid ON-TARGET. Missing/unmeasured fields
never qualify (inconclusive/untestable centroid is not in).
Currently zero. Entry triggers automatic deep testing (free,
local/catalog only); spend/submission still needs Sonam.
"""
import json
from pathlib import Path

CRITERIA = {"fpp_max": 0.15, "depth_min_ppm": 800,
            "shape_gate": "pass", "centroid": "ON-TARGET"}


def is_potential(fpp, depth_ppm, shape_flag, centroid_verdict):
    return bool(fpp is not None and fpp < CRITERIA["fpp_max"]
                and depth_ppm is not None
                and depth_ppm > CRITERIA["depth_min_ppm"]
                and shape_flag is False
                and str(centroid_verdict or "").upper() == "ON-TARGET")


def potential_from_registry(registry_path):
    try:
        reg = json.loads(Path(registry_path).read_text())
    except Exception:
        return []
    out = []
    for tic, r in (reg.get("targets") or {}).items():
        if not isinstance(r, dict):
            continue
        if is_potential(r.get("fpp"), r.get("depth_measured_ppm"),
                        r.get("shape_flag"), r.get("centroid_verdict")):
            out.append({"tic": int(r.get("tic") or tic),
                        "fpp": r.get("fpp"), "nfpp": r.get("nfpp"),
                        "depth_ppm": r.get("depth_measured_ppm"),
                        "period_days": r.get("period_days"),
                        "centroid_verdict": r.get("centroid_verdict"),
                        "shape_flag": False,
                        "auto_deep_check": r.get("auto_deep_check"),
                        "validated_at": r.get("validated_at")})
    return sorted(out, key=lambda x: x["fpp"])


def deep_check(tic, diag, centroid, catalog):
    """Automatic free deep check on category entry, from already
    computed diagnostics + centroid + catalog. No spend/submit."""
    diag = diag or {}
    centroid = centroid or {}
    catalog = catalog or {}
    checks = []
    oe = diag.get("odd_even_ratio_refined")
    checks.append({"name": "odd_even", "value": oe,
                   "pass": bool(oe is not None and 0.7 <= oe <= 1.43)})
    sec = diag.get("secondary") or {}
    main = diag.get("ls_depth") or {}
    sec_ratio = None
    if sec.get("depth_ppm") is not None and main.get("depth_ppm"):
        sec_ratio = sec["depth_ppm"] / main["depth_ppm"]
    checks.append({"name": "secondary_eclipse_ratio", "value": sec_ratio,
                   "pass": bool(sec_ratio is not None and sec_ratio < 0.5)})
    sectors = [s for s in (diag.get("per_sector_refined") or [])
               if s.get("depth_ppm") and s["depth_ppm"] > 0]
    checks.append({"name": "per_sector_depths_positive",
                   "value": len(sectors), "pass": len(sectors) >= 2})
    checks.append({"name": "shape_gate", "value": diag.get("shape_flag"),
                   "pass": diag.get("shape_flag") is False})
    checks.append({"name": "centroid", "value": centroid.get("verdict"),
                   "pass": str(centroid.get("verdict") or "").upper()
                   == "ON-TARGET"})
    hits = catalog.get("hits") if isinstance(catalog, dict) else None
    checks.append({"name": "catalog_toi_ctoi_spoc", "value": hits,
                   "pass": hits is not None})
    return {"tic": int(tic), "status": "completed", "checks": checks,
            "all_pass": all(c["pass"] for c in checks),
            "note": "Automatic free deep check; no spend or external "
                    "submission without Sonam."}
