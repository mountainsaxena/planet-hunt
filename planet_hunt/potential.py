"""Potential Exoplanet Identified category (Sonam, Dec 17 2026).

Entry only when ALL hold (tightened Dec 30 2026, late-K/M pilot):
FPP < 0.05, NFPP < 0.01, depth > 800 ppm, radius 1.0-4.5 Rearth,
a1-a12+negsec shape pass (current marker), centroid ON-TARGET.
Missing fields never qualify.
Missing/unmeasured fields
never qualify (inconclusive/untestable centroid is not in).
Currently zero. Entry triggers automatic deep testing (free,
local/catalog only); spend/submission still needs Sonam.
"""
import json
from pathlib import Path

CRITERIA = {"fpp_max": 0.05, "nfpp_max": 0.01, "depth_min_ppm": 800,
            "radius_rearth": [1.0, 4.5], "shape_gate": "a1-a12+negsec pass",
            "centroid": "ON-TARGET"}
HARMONIC_GATE_VERSION = "a1-a12+negsec-v1"


def implied_radius_rearth(depth_ppm, rad_rsun):
    if not depth_ppm or not rad_rsun:
        return None
    return 109.076 * rad_rsun * (depth_ppm / 1e6) ** 0.5


def is_potential(fpp, depth_ppm, shape_flag, centroid_verdict,
                 nfpp=None, radius_rearth=None):
    return bool(fpp is not None and fpp < CRITERIA["fpp_max"]
                and depth_ppm is not None
                and depth_ppm > CRITERIA["depth_min_ppm"]
                and nfpp is not None and nfpp < CRITERIA["nfpp_max"]
                and radius_rearth is not None
                and CRITERIA["radius_rearth"][0] <= radius_rearth
                <= CRITERIA["radius_rearth"][1]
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
        if r.get("status") == "killed" or r.get("killed"):
            continue
        if r.get("harmonic_gate") != HARMONIC_GATE_VERSION:
            continue
        if is_potential(r.get("fpp"), r.get("depth_measured_ppm"),
                        r.get("shape_flag"), r.get("centroid_verdict"),
                        nfpp=r.get("nfpp"), radius_rearth=r.get("radius_rearth")):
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
                   "pass": bool(sec_ratio is not None
                                and -0.3 < sec_ratio < 0.5)})
    sectors = [s for s in (diag.get("per_sector_refined") or [])
               if s.get("depth_ppm") and s["depth_ppm"] > 0]
    checks.append({"name": "per_sector_depths_positive",
                   "value": len(sectors), "pass": len(sectors) >= 2})
    rows = [(s["depth_ppm"], s["err_ppm"])
            for s in (diag.get("per_sector_refined") or [])
            if s.get("depth_ppm") is not None and s.get("err_ppm")]
    chi2_dof = None
    if len(rows) >= 2:
        wsum = sum(1.0 / e ** 2 for _, e in rows)
        mean = sum(d / e ** 2 for d, e in rows) / wsum
        chi2_dof = sum(((d - mean) / e) ** 2 for d, e in rows) / (len(rows) - 1)
    checks.append({"name": "per_sector_depth_consistency_chi2_dof",
                   "value": chi2_dof,
                   "pass": bool(chi2_dof is not None and chi2_dof <= 10.0)})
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
