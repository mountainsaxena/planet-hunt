#!/usr/bin/env python3
"""Scalable generic validation runner for the planet-hunt alert backlog.

Replaces the one-off run_validation_<date>.py scripts (hard-coded TICS /
OUT / run_id) with a single runner driven by runs/pipeline/alerts.json.

Selection
---------
* Alerts are ranked KEEP first, then UNCERTAIN by priority_score
  descending.  priority_score (planet_hunt.pipeline._priority_score)
  already boosts spend_depth_leg targets (depth > 800 ppm, x1.5), so
  spend_depth_leg is the tie-break here; --spend-first makes it the
  primary UNCERTAIN key instead.  Alerts written before priority_score /
  spend_depth_leg existed get both derived from their stored fields.
* Already-validated TICs are excluded via the registry
  runs/pipeline/validation_state.json, which is (re)seeded on every run
  from runs/**/triceratops*.json results with a non-null FPP (plus the
  legacy runs/validation/tic_*_results.json format, e.g. TIC 67765541,
  which the triceratops glob alone would miss and re-validate).
* --cap is the TOTAL number selected across all shards (the daily cap),
  taken from the top of the ranking; --shard i/N (0-based) then takes
  the round-robin slice [i::N] of that capped list, so shards are
  disjoint, balanced, and each gets a mix of high/low priority.
  For a multi-shard day, generate one manifest first
  (--select-only --selection-out sel.json) and pass --selection-in to
  every shard, so all shards slice the identical snapshot even if
  alerts.json grows between shard starts.  Real (non-select-only) runs
  claim their slice in the registry under a file lock; fresh claims by
  another run are excluded, stale claims (>--claim-ttl-hours) expire.

Per-target validation (reusing existing script functions)
---------------------------------------------------------
1. Catalog re-check (TOI/CTOI/SPOC-TCE/ExoMiner) via
   run_validation_batch092924.catalog.
2. Refined ephemeris (run_validation_batch092924.refine_ephemeris:
   period/t0 grid search across sectors, Dec 14 method) + least-squares
   box depth at the refined ephemeris; the LS depth error is rescaled
   by the residual scatter, giving a coherent SNR.  Odd/even, secondary
   (phase 0.5) and per-sector depths / quadrature SNR are recorded.
3. Centroid check via run_centroid_checks.run_one at the REFINED
   ephemeris (as in run_validation_2026_12_16_keep_batchA).
4. TRICERATOPS via run_validation_batch092924.triceratops (measured
   depth, binned folded LC, Gaia-mirror fallback from
   validation_gaia_patch), unless --prescreen is set and the coherent
   SNR is below --prescreen-snr-min (default 5, daily mode): those are
   recorded as prescreened_out in the registry and skipped for
   TRICERATOPS.  Prescreened targets become eligible again on a later
   run WITHOUT --prescreen (backlog mode), so the gate never silently
   discards a target forever.

runs/pipeline/deferred_vetting.json (plausible passes over the pipeline
vetting cap, not yet vetted, hence not alerts) is counted and reported
in every selection/summary; those need vetting first and are never
selected here.  No spend, no submission: this only validates.

Examples
--------
  .venv/bin/python validate_backlog.py --select-only --cap 40
  .venv/bin/python validate_backlog.py --cap 120 --prescreen --select-only --selection-out runs/pipeline/selection_today.json
  .venv/bin/python validate_backlog.py --cap 120 --prescreen --shard 0/4 --selection-in runs/pipeline/selection_today.json
"""
import argparse
import fcntl
import glob
import json
import os
import sys
import time
import traceback
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

ALERTS_PATH = REPO / "runs" / "pipeline" / "alerts.json"
REGISTRY_PATH = REPO / "runs" / "pipeline" / "validation_state.json"
DEFERRED_PATH = REPO / "runs" / "pipeline" / "deferred_vetting.json"

try:
    from planet_hunt.pipeline import ALERT_VALIDATION_DAILY_CAP as DEFAULT_CAP
except Exception:
    DEFAULT_CAP = 120


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def atomic_write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp.%d" % os.getpid())
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=str)
        f.write("\n")
    os.replace(tmp, path)


@contextmanager
def registry_lock(registry_path):
    """Exclusive lock so concurrent shards cannot clobber the registry."""
    lock_path = Path(str(registry_path) + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def empty_registry():
    return {"version": 1, "updated_at": None, "targets": {}}


def seed_registry(registry_path):
    """Merge every on-disk TRICERATOPS result into the registry.

    Sources: runs/**/triceratops*.json (list or dict, FPP non-null) and
    legacy runs/validation/tic_*_results.json.  A validated entry is
    never downgraded; source files accumulate; FPP/NFPP come from the
    most recently modified result file for that TIC.
    Returns (registry, n_seeded_tics, n_source_files).
    """
    patterns = [str(REPO / "runs" / "**" / "triceratops*.json"),
                str(REPO / "runs" / "validation" / "tic_*_results.json")]
    files = sorted({p for pat in patterns for p in glob.glob(pat, recursive=True)})
    best = {}
    sources = {}
    for path in files:
        data = load_json(path)
        if data is None:
            continue
        mtime = os.path.getmtime(path)
        rel = os.path.relpath(path, REPO)
        for r in (data if isinstance(data, list) else [data]):
            if not isinstance(r, dict) or r.get("tic") is None or r.get("FPP") is None:
                continue
            tic = int(r["tic"])
            sources.setdefault(tic, set()).add(rel)
            if tic not in best or mtime >= best[tic][0]:
                best[tic] = (mtime, r, rel)
    with registry_lock(registry_path):
        reg = load_json(registry_path) or empty_registry()
        targets = reg.setdefault("targets", {})
        for tic, (mtime, r, rel) in best.items():
            old = targets.get(str(tic)) or {}
            merged = sorted(set(old.get("source_files") or []) | sources.get(tic, set()))
            targets[str(tic)] = {
                "tic": tic,
                "status": "validated",
                "fpp": r.get("FPP"),
                "nfpp": r.get("NFPP"),
                "depth_measured_ppm": r.get("depth_measured_ppm"),
                "period_days": r.get("period_days"),
                "source_files": merged,
                "validated_at": old.get("validated_at") or datetime.fromtimestamp(mtime, timezone.utc).isoformat(timespec="seconds"),
                "attempts": old.get("attempts", 0),
            }
        reg["updated_at"] = now_iso()
        atomic_write_json(registry_path, reg)
    return reg, len(best), len(files)


def update_registry(registry_path, tic, fields):
    """Merge fields into one registry entry under lock (shard-safe).
    Never downgrades a validated entry unless fields say validated."""
    with registry_lock(registry_path):
        reg = load_json(registry_path) or empty_registry()
        targets = reg.setdefault("targets", {})
        old = targets.get(str(tic)) or {"tic": int(tic), "attempts": 0}
        if old.get("status") == "validated" and fields.get("status") != "validated":
            return old
        old.update(fields)
        old["tic"] = int(tic)
        old["updated_at"] = now_iso()
        targets[str(tic)] = old
        reg["updated_at"] = now_iso()
        atomic_write_json(registry_path, reg)
        return old


def effective_priority(alert):
    """Stored priority_score, else derived with the pipeline formula."""
    if alert.get("priority_score") is not None:
        return float(alert["priority_score"])
    snr = alert.get("combined_snr") or 0.0
    depth = alert.get("depth_ppm") or 0.0
    ratio = alert.get("per_sector_depth_ratio") or 2.0
    score = snr
    if depth > 800:
        score *= 1.5
    if 100 <= depth <= 5000:
        score *= 1.2
    return round(score / max(1.0, ratio), 2)


def effective_spend_leg(alert):
    if alert.get("spend_depth_leg") is not None:
        return bool(alert["spend_depth_leg"])
    return bool((alert.get("depth_ppm") or 0) > 800)


def _claim_fresh(entry, ttl_hours):
    ts = entry.get("claimed_at")
    if not ts:
        return False
    try:
        claimed = datetime.fromisoformat(ts)
    except Exception:
        return False
    if claimed.tzinfo is None:
        claimed = claimed.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - claimed).total_seconds() < ttl_hours * 3600


def rank_alerts(alerts, registry, prescreen=False, spend_first=False, claim_ttl_hours=48.0, include_claimed=False, claim_owner=None):
    """Eligible (unseen) alerts in validation order, with rank fields.

    Excluded: validated; freshly claimed by another run; prescreened_out
    when prescreen (daily) mode is on.  Errors stay eligible for retry.
    """
    targets = (registry or {}).get("targets", {})
    ranked = []
    excluded = {"validated": 0, "claimed": 0, "prescreened_out": 0}
    for alert in alerts:
        tic = int(alert["tic"])
        entry = targets.get(str(tic)) or {}
        status = entry.get("status")
        if status == "validated":
            excluded["validated"] += 1
            continue
        if status == "prescreened_out" and prescreen:
            excluded["prescreened_out"] += 1
            continue
        if status == "claimed" and not include_claimed and entry.get("claimed_by") != claim_owner and _claim_fresh(entry, claim_ttl_hours):
            excluded["claimed"] += 1
            continue
        row = dict(alert)
        row["tic"] = tic
        row["priority_score_effective"] = effective_priority(alert)
        row["spend_depth_leg_effective"] = effective_spend_leg(alert)
        row["registry_status"] = status
        ranked.append(row)
    def key(r):
        keep = 0 if r.get("vetting_verdict") == "KEEP" else 1
        spend = 0 if r["spend_depth_leg_effective"] else 1
        prio = -r["priority_score_effective"]
        if spend_first:
            return (keep, spend, prio, r["tic"])
        return (keep, prio, spend, r["tic"])
    ranked.sort(key=key)
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    return ranked, excluded


def parse_shard(text):
    if not text:
        return None
    parts = text.replace(":", "/").split("/")
    if len(parts) != 2:
        raise ValueError("--shard must be i/N (0-based), got %r" % text)
    i, n = int(parts[0]), int(parts[1])
    if n < 1 or not (0 <= i < n):
        raise ValueError("--shard i/N needs 0 <= i < N, got %r" % text)
    return i, n


def deferred_vetting_report(path):
    data = load_json(path)
    if data is None:
        return {"path": str(path), "exists": Path(path).exists(), "count": 0}
    rows = data if isinstance(data, list) else []
    top = sorted(rows, key=lambda r: -(r.get("priority_score") or 0))[:5]
    return {"path": str(path), "exists": True, "count": len(rows), "top_by_priority": [{"tic": r.get("tic"), "priority_score": r.get("priority_score"), "depth_ppm": r.get("depth_ppm"), "combined_snr": r.get("combined_snr")} for r in top]}


def ls_box_depth(t, fl, er, period, t0, duration_d, parity=None, phase_off=0.0):
    """Least-squares box depth at a fixed ephemeris (local baseline).

    Model flux = baseline - depth * in_transit over |phase| <= 3*dur.
    The depth error comes from the weighted-LS covariance rescaled by
    the residual chi2/dof, so depth/err is a scatter-based coherent
    SNR (not inflated by under-estimated per-point errors).
    """
    t = np.asarray(t, float)
    fl = np.asarray(fl, float)
    er = np.asarray(er, float)
    ph = ((t - t0 + period / 2.0) % period) - period / 2.0 - phase_off
    ph = ((ph + period / 2.0) % period) - period / 2.0
    inn = np.abs(ph) <= duration_d / 2.0
    out = (np.abs(ph) > duration_d) & (np.abs(ph) <= 3.0 * duration_d)
    if parity is not None:
        epoch = np.round((t - t0) / period).astype(int)
        inn = inn & (epoch % 2 == parity)
        out = out & (epoch % 2 == parity)
    use = inn | out
    n_in, n_out = int(inn.sum()), int(out.sum())
    if n_in < 3 or n_out < 10:
        return {"depth_ppm": None, "err_ppm": None, "snr": None, "n_in": n_in, "n_out": n_out}
    y = fl[use]
    x_in = inn[use].astype(float)
    sigma = er[use]
    ok = np.isfinite(y) & np.isfinite(sigma) & (sigma > 0)
    if ok.sum() < 13 or x_in[ok].sum() < 3:
        sigma = np.full_like(y, np.nanstd(y) or 1.0)
        ok = np.isfinite(y)
    y, x_in, sigma = y[ok], x_in[ok], sigma[ok]
    X = np.column_stack([np.ones_like(x_in), -x_in])
    w = 1.0 / sigma ** 2
    XtW = X.T * w
    cov = np.linalg.inv(XtW @ X)
    beta = cov @ (XtW @ y)
    resid = y - X @ beta
    dof = max(1, len(y) - 2)
    chi2_dof = float(np.sum((resid / sigma) ** 2) / dof)
    depth = float(beta[1])
    err = float(np.sqrt(max(cov[1, 1], 0.0) * max(chi2_dof, 1e-12)))
    return {"depth_ppm": depth * 1e6, "err_ppm": err * 1e6, "snr": depth / err if err > 0 else None, "n_in": int(x_in.sum()), "n_out": int(len(x_in) - x_in.sum()), "chi2_dof": chi2_dof}


def load_candidate(alert, cache):
    """Candidate row (best ephemeris etc.) for an alert, by its run_id;
    falls back to scanning other pipeline run dirs."""
    tic = int(alert["tic"])
    run_dirs = sorted(glob.glob(str(REPO / "runs" / "pipeline" / "runs" / "*")))
    run_ids = [alert.get("run_id")] + [os.path.basename(d) for d in reversed(run_dirs)]
    for run_id in run_ids:
        if not run_id:
            continue
        if run_id not in cache:
            path = REPO / "runs" / "pipeline" / "runs" / run_id / "candidates.json"
            rows = load_json(path) or []
            cache[run_id] = {int(r["tic"]): r for r in rows if r.get("tic") is not None}
        if tic in cache[run_id]:
            return cache[run_id][tic], run_id
    return None, None


def diagnose(V, alert, cand):
    """Refined ephemeris + LS depth + odd/even/secondary/per-sector."""
    tic = int(alert["tic"])
    best = cand.get("best") or {}
    period0 = best.get("period_days") or alert.get("period_days")
    t00 = best.get("t0")
    duration_d = best.get("duration_days") or (alert.get("duration_hours") or 0) / 24.0
    sectors = cand.get("sectors") or alert.get("sectors") or []
    if not period0 or t00 is None or not duration_d or not sectors:
        raise RuntimeError("missing ephemeris/sectors for TIC %d" % tic)
    t, fl, er, exptime, used = V.stitched(tic, sectors)
    period, t0, depth_med = V.refine_ephemeris(t, fl, period0, t00, duration_d)
    main = ls_box_depth(t, fl, er, period, t0, duration_d)
    odd = ls_box_depth(t, fl, er, period, t0, duration_d, parity=1)
    even = ls_box_depth(t, fl, er, period, t0, duration_d, parity=0)
    secondary = ls_box_depth(t, fl, er, period, t0, duration_d, phase_off=period / 2.0)
    per_sector = []
    for u in used:
        try:
            ts, fs, es, _exp, _used = V.stitched(tic, [u["sector"]])
            row = ls_box_depth(ts, fs, es, period, t0, duration_d)
            row["sector"] = u["sector"]
            row["flux"] = u["flux"]
        except Exception as exc:
            row = {"sector": u["sector"], "error": str(exc)}
        per_sector.append(row)
    quad = float(np.sqrt(sum(r["snr"] ** 2 for r in per_sector if r.get("snr") and r["snr"] > 0)))
    oe = None
    if odd.get("depth_ppm") and even.get("depth_ppm"):
        oe = odd["depth_ppm"] / even["depth_ppm"]
    return {
        "tic": tic,
        "vetting_verdict": alert.get("vetting_verdict"),
        "rank": alert.get("rank"),
        "priority_score": alert.get("priority_score_effective"),
        "spend_depth_leg": alert.get("spend_depth_leg_effective"),
        "run_id": alert.get("run_id"),
        "sectors": sectors,
        "duration_h": duration_d * 24.0,
        "period_pipeline": period0,
        "t0_pipeline": t00,
        "depth_pipeline_ppm": best.get("depth_ppm") or alert.get("depth_ppm"),
        "combined_snr_pipeline": cand.get("coarse_combined_snr") or alert.get("combined_snr"),
        "period_refined": period,
        "t0_refined": t0,
        "dP_over_P": period / period0 - 1.0,
        "t0_offset_d": t0 - t00,
        "depth_refined_median_ppm": float(depth_med * 1e6) if depth_med is not None else None,
        "ls_depth": main,
        "coherent_snr": main.get("snr"),
        "odd": odd,
        "even": even,
        "odd_even_ratio_refined": oe,
        "secondary": secondary,
        "per_sector_refined": per_sector,
        "quadrature_snr_refined_persector": quad,
        "n_points": int(len(t)),
        "median_cadence_d": exptime,
        "lc_files": used,
    }


def run_validation(args, selected, out_dir, claim_owner):
    """Catalog + diagnostics + centroid + (prescreen) + TRICERATOPS."""
    import run_validation_batch092924 as V
    out_dir.mkdir(parents=True, exist_ok=True)
    V.OUT = str(out_dir)
    tics = [int(r["tic"]) for r in selected]
    V.TICS = tics
    cache = {}
    cands = {}
    errors = {}
    for alert in selected:
        tic = int(alert["tic"])
        cand, run_id = load_candidate(alert, cache)
        if cand is None:
            errors[tic] = "no candidates.json row found"
            continue
        best = cand.get("best") or {}
        cands[tic] = {
            "tic": tic,
            "period": best.get("period_days") or alert.get("period_days"),
            "t0": best.get("t0"),
            "duration_d": best.get("duration_days") or (alert.get("duration_hours") or 0) / 24.0,
            "depth_ppm": best.get("depth_ppm") or alert.get("depth_ppm"),
            "sectors": cand.get("sectors") or alert.get("sectors") or [],
            "best_sector": cand.get("best_sector"),
            "alert": alert,
            "candidate": cand,
            "candidate_run_id": run_id,
        }
    catalog_meta = None
    if not args.skip_catalog and tics:
        try:
            catalog_meta = V.catalog()
        except Exception:
            traceback.print_exc()
            catalog_meta = {"error": traceback.format_exc()[-500:]}
            atomic_write_json(out_dir / "catalog_check.json", catalog_meta)
    diag_path = out_dir / "diagnostics.json"
    diagnostics = load_json(diag_path) or {}
    if args.force:
        diagnostics = {}
    for alert in selected:
        tic = int(alert["tic"])
        if tic in errors:
            continue
        if str(tic) in diagnostics and diagnostics[str(tic)].get("coherent_snr") is not None:
            print("diag skip (resume) TIC %d" % tic, flush=True)
            continue
        try:
            d = diagnose(V, alert, cands[tic]["candidate"])
            diagnostics[str(tic)] = d
            print("DIAG TIC %d P %.7f dP/P %+.6f LSdepth %s ppm coherentSNR %s quad %.1f" % (tic, d["period_refined"], d["dP_over_P"], ("%.0f" % d["ls_depth"]["depth_ppm"]) if d["ls_depth"].get("depth_ppm") is not None else None, ("%.2f" % d["coherent_snr"]) if d.get("coherent_snr") is not None else None, d["quadrature_snr_refined_persector"]), flush=True)
        except Exception:
            traceback.print_exc()
            errors[tic] = traceback.format_exc()[-800:]
        atomic_write_json(diag_path, diagnostics)
    eph = {k: {"period": v["period_refined"], "t0": v["t0_refined"], "depth_ppm": (v.get("ls_depth") or {}).get("depth_ppm"), "coherent_snr": v.get("coherent_snr"), "period_pipeline": v["period_pipeline"], "t0_pipeline": v["t0_pipeline"]} for k, v in diagnostics.items()}
    atomic_write_json(out_dir / "refined_ephemeris.json", eph)
    centroids = {}
    if not args.skip_centroid:
        import run_centroid_checks as rc
        for alert in selected:
            tic = int(alert["tic"])
            if tic in errors or str(tic) not in diagnostics:
                continue
            path = out_dir / ("centroid_refined_tic_%d.json" % tic)
            if path.exists() and not args.force:
                centroids[tic] = load_json(path)
                print("centroid skip (resume) TIC %d" % tic, flush=True)
                continue
            d = diagnostics[str(tic)]
            cfg = {"period": d["period_refined"], "t0": d["t0_refined"], "duration_d": cands[tic]["duration_d"], "depth_ppm": (d.get("ls_depth") or {}).get("depth_ppm") or cands[tic]["depth_ppm"], "sectors": cands[tic]["sectors"]}
            try:
                res = rc.run_one(tic, cfg)
            except Exception:
                traceback.print_exc()
                res = {"tic": tic, "ok": False, "verdict": "ERROR", "verdict_reason": traceback.format_exc()[-500:]}
            atomic_write_json(path, rc.clean(res))
            centroids[tic] = load_json(path)
            print("CENT TIC %d %s" % (tic, (centroids[tic] or {}).get("verdict")), flush=True)
        atomic_write_json(out_dir / "centroid_refined_results.json", [centroids[t] for t in tics if t in centroids])
    eligible, prescreened = [], []
    for alert in selected:
        tic = int(alert["tic"])
        if tic in errors or str(tic) not in diagnostics:
            continue
        snr = diagnostics[str(tic)].get("coherent_snr")
        if args.prescreen and (snr is None or snr < args.prescreen_snr_min):
            prescreened.append(tic)
            update_registry(args.registry, tic, {"status": "prescreened_out", "coherent_snr": snr, "ls_depth_ppm": (diagnostics[str(tic)].get("ls_depth") or {}).get("depth_ppm"), "prescreen_snr_min": args.prescreen_snr_min, "prescreened_at": now_iso(), "out_dir": str(out_dir), "claimed_by": claim_owner})
            print("PRESCREEN SKIP TRICERATOPS TIC %d coherentSNR %s < %.1f" % (tic, snr, args.prescreen_snr_min), flush=True)
        else:
            eligible.append(tic)
    tri_results = []
    if eligible and not args.skip_triceratops:
        try:
            import validation_gaia_patch
            validation_gaia_patch.install(str(out_dir))
        except Exception:
            traceback.print_exc()
            print("Gaia patch install failed; TRICERATOPS will use its default Gaia query", flush=True)
        tri_cands = {}
        for tic in eligible:
            d = diagnostics[str(tic)]
            c = dict(cands[tic])
            c["period"] = d["period_refined"]
            c["t0"] = d["t0_refined"]
            ls_depth = (d.get("ls_depth") or {}).get("depth_ppm")
            if ls_depth and ls_depth > 0:
                c["depth_ppm"] = ls_depth
            tri_cands[tic] = c
        V.TICS = eligible
        V.OUT = str(out_dir)
        tri_results = V.triceratops(tri_cands, [centroids.get(t) or {} for t in eligible])
        for r in tri_results:
            tic = int(r["tic"])
            d = diagnostics.get(str(tic)) or {}
            r["period_pipeline_true"] = d.get("period_pipeline")
            r["t0_pipeline_true"] = d.get("t0_pipeline")
            r["depth_pipeline_ppm_true"] = d.get("depth_pipeline_ppm")
            r["coherent_snr"] = d.get("coherent_snr")
            r["ls_depth_ppm"] = (d.get("ls_depth") or {}).get("depth_ppm")
            r["centroid_verdict"] = (centroids.get(tic) or {}).get("verdict")
            if r.get("FPP") is not None:
                update_registry(args.registry, tic, {"status": "validated", "fpp": r.get("FPP"), "nfpp": r.get("NFPP"), "depth_measured_ppm": r.get("depth_measured_ppm"), "period_days": r.get("period_days"), "coherent_snr": d.get("coherent_snr"), "centroid_verdict": r["centroid_verdict"], "source_files": [os.path.relpath(str(out_dir / "triceratops_results.json"), REPO)], "validated_at": now_iso(), "out_dir": str(out_dir), "claimed_by": claim_owner})
            else:
                update_registry(args.registry, tic, {"status": "error", "error": r.get("error"), "coherent_snr": d.get("coherent_snr"), "out_dir": str(out_dir), "claimed_by": claim_owner})
        atomic_write_json(out_dir / "triceratops_results.json", tri_results)
    elif eligible and args.skip_triceratops:
        print("TRICERATOPS skipped by flag for %d eligible targets" % len(eligible), flush=True)
    for tic, err in errors.items():
        update_registry(args.registry, tic, {"status": "error", "error": err, "out_dir": str(out_dir), "claimed_by": claim_owner})
    return {"catalog": catalog_meta, "diagnostics": diagnostics, "centroids": {str(k): v for k, v in centroids.items()}, "eligible_for_triceratops": eligible, "prescreened_out": prescreened, "triceratops": tri_results, "errors": {str(k): v for k, v in errors.items()}}


def claim_selected(registry_path, selected, claim_owner, claim_ttl_hours):
    """Claim selected TICs under lock; drop ones another run just took.
    Returns (kept, dropped_tics)."""
    kept, dropped = [], []
    with registry_lock(registry_path):
        reg = load_json(registry_path) or empty_registry()
        targets = reg.setdefault("targets", {})
        for row in selected:
            tic = int(row["tic"])
            old = targets.get(str(tic)) or {}
            if old.get("status") == "validated":
                dropped.append(tic)
                continue
            if old.get("status") == "claimed" and old.get("claimed_by") != claim_owner and _claim_fresh(old, claim_ttl_hours):
                dropped.append(tic)
                continue
            old.update({"tic": tic, "status": "claimed", "claimed_by": claim_owner, "claimed_at": now_iso(), "attempts": int(old.get("attempts") or 0) + 1, "rank": row.get("rank"), "priority_score": row.get("priority_score_effective")})
            targets[str(tic)] = old
            kept.append(row)
        reg["updated_at"] = now_iso()
        atomic_write_json(registry_path, reg)
    return kept, dropped


def selection_summary(args, alerts, ranked, excluded, capped, selected, shard, deferred, seeded):
    return {
        "generated_at": now_iso(),
        "cap_total_across_shards": args.cap,
        "shard": ("%d/%d" % shard) if shard else None,
        "prescreen": bool(args.prescreen),
        "prescreen_snr_min": args.prescreen_snr_min if args.prescreen else None,
        "spend_first": bool(args.spend_first),
        "alerts_total": len(alerts),
        "registry_seeded_tics": seeded[0],
        "registry_source_files": seeded[1],
        "excluded": excluded,
        "eligible_unseen": len(ranked),
        "capped": len(capped),
        "selected_this_shard": len(selected),
        "backlog_remaining_after_cap": max(0, len(ranked) - len(capped)),
        "selected_keep": sum(1 for r in selected if r.get("vetting_verdict") == "KEEP"),
        "selected_spend_depth_leg": sum(1 for r in selected if r.get("spend_depth_leg_effective")),
        "deferred_vetting": deferred,
        "estimated_triceratops_minutes_this_shard": round(4.0 * len(selected), 1),
        "selected": [{"rank": r.get("rank"), "tic": int(r["tic"]), "vetting_verdict": r.get("vetting_verdict"), "priority_score": r.get("priority_score_effective"), "spend_depth_leg": r.get("spend_depth_leg_effective"), "depth_ppm": r.get("depth_ppm"), "combined_snr": r.get("combined_snr"), "first_seen": r.get("first_seen"), "run_id": r.get("run_id")} for r in selected],
    }


def write_report(out_dir, summary, result):
    tri = {int(r["tic"]): r for r in result.get("triceratops") or []}
    diag = result.get("diagnostics") or {}
    cent = result.get("centroids") or {}
    lines = ["# Validation backlog run", "", "- Generated: %s" % summary["generated_at"], "- Cap (total across shards): %s; shard: %s; prescreen: %s" % (summary["cap_total_across_shards"], summary["shard"], summary["prescreen"]), "- Alerts: %d; eligible unseen: %d; selected this shard: %d; backlog after cap: %d" % (summary["alerts_total"], summary["eligible_unseen"], summary["selected_this_shard"], summary["backlog_remaining_after_cap"]), "- Deferred vetting (not yet vetted, not selected): %d" % summary["deferred_vetting"]["count"], "- Prescreened out (no TRICERATOPS): %s" % (result.get("prescreened_out") or []), "- Errors: %s" % list((result.get("errors") or {}).keys()), "", "| rank | TIC | verdict | priority | spend leg | LS depth ppm | coherent SNR | centroid | FPP |", "|---:|---:|---|---:|---|---:|---:|---|---:|"]
    for row in summary["selected"]:
        tic = row["tic"]
        d = diag.get(str(tic)) or {}
        ls = (d.get("ls_depth") or {}).get("depth_ppm")
        lines.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (row["rank"], tic, row["vetting_verdict"], row["priority_score"], row["spend_depth_leg"], ("%.0f" % ls) if ls is not None else "-", ("%.2f" % d["coherent_snr"]) if d.get("coherent_snr") is not None else "-", (cent.get(str(tic)) or {}).get("verdict") or "-", ("%.4f" % tri[tic]["FPP"]) if tic in tri and tri[tic].get("FPP") is not None else "-"))
    lines += ["", "No spend or submission was made by this runner."]
    (out_dir / "validation_report.md").write_text("\n".join(lines) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generic planet-hunt alert validation runner")
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP, help="total targets selected across all shards (default %(default)s = ALERT_VALIDATION_DAILY_CAP)")
    ap.add_argument("--shard", default=None, help="round-robin shard i/N, 0-based, e.g. 0/4")
    ap.add_argument("--out", default=None, help="output directory (default runs/validation-backlog-<date>[/shard-i-of-N])")
    ap.add_argument("--prescreen", action="store_true", help="daily mode: skip TRICERATOPS when coherent SNR < --prescreen-snr-min")
    ap.add_argument("--prescreen-snr-min", type=float, default=5.0)
    ap.add_argument("--select-only", action="store_true", help="print/write the selection and exit; no target validation")
    ap.add_argument("--spend-first", action="store_true", help="rank UNCERTAIN spend_depth_leg targets before priority_score")
    ap.add_argument("--selection-in", default=None, help="selection manifest JSON from an earlier --selection-out")
    ap.add_argument("--selection-out", default=None, help="write the capped (pre-shard) selection manifest JSON here")
    ap.add_argument("--alerts", default=str(ALERTS_PATH))
    ap.add_argument("--registry", default=str(REGISTRY_PATH))
    ap.add_argument("--deferred", default=str(DEFERRED_PATH))
    ap.add_argument("--claim-ttl-hours", type=float, default=48.0)
    ap.add_argument("--include-claimed", action="store_true")
    ap.add_argument("--no-seed", action="store_true", help="do not re-seed the registry from triceratops results")
    ap.add_argument("--skip-catalog", action="store_true")
    ap.add_argument("--skip-centroid", action="store_true")
    ap.add_argument("--skip-triceratops", action="store_true")
    ap.add_argument("--force", action="store_true", help="redo diagnostics/centroids even if present in --out")
    ap.add_argument("--json", action="store_true", help="print the selection/summary as JSON only")
    args = ap.parse_args(argv)
    if args.cap < 0:
        ap.error("--cap must be >= 0")
    shard = parse_shard(args.shard)
    alerts = load_json(args.alerts) or []
    if args.no_seed:
        registry = load_json(args.registry) or empty_registry()
        seeded = (len(registry.get("targets") or {}), 0)
    else:
        registry, n_seeded, n_files = seed_registry(args.registry)
        seeded = (n_seeded, n_files)
    deferred = deferred_vetting_report(args.deferred)
    date = datetime.now().strftime("%Y-%m-%d")
    if args.out:
        out_dir = Path(args.out)
        if not out_dir.is_absolute():
            out_dir = REPO / out_dir
    else:
        out_dir = REPO / "runs" / ("validation-backlog-" + date)
        if shard:
            out_dir = out_dir / ("shard-%d-of-%d" % shard)
    claim_owner = "%s|%s" % (out_dir, args.shard or "all")  # deterministic: a resumed run re-claims its own slice; one runner per out/shard
    if args.selection_in:
        manifest = load_json(args.selection_in)
        if not manifest or "capped_selection" not in manifest:
            raise SystemExit("bad --selection-in manifest: %s" % args.selection_in)
        capped = manifest["capped_selection"]
        ranked = capped
        excluded = manifest.get("excluded") or {}
        # Re-filter against the live registry: a target validated or
        # claimed since the manifest was written must not re-run.
        live, _ex = rank_alerts(capped, registry, prescreen=args.prescreen, spend_first=args.spend_first, claim_ttl_hours=args.claim_ttl_hours, include_claimed=args.include_claimed, claim_owner=claim_owner)
        live_tics = {int(r["tic"]) for r in live}
        capped = [r for r in capped if int(r["tic"]) in live_tics]
    else:
        ranked, excluded = rank_alerts(alerts, registry, prescreen=args.prescreen, spend_first=args.spend_first, claim_ttl_hours=args.claim_ttl_hours, include_claimed=args.include_claimed, claim_owner=claim_owner)
        capped = ranked[:args.cap]
    selected = capped[shard[0]::shard[1]] if shard else list(capped)
    summary = selection_summary(args, alerts, ranked, excluded, capped, selected, shard, deferred, seeded)
    if args.selection_in:
        summary["eligible_unseen"] = manifest.get("eligible_unseen", summary["eligible_unseen"])
        summary["backlog_remaining_after_cap"] = manifest.get("backlog_remaining_after_cap", summary["backlog_remaining_after_cap"])
    if args.selection_out:
        manifest = dict(summary)
        manifest["capped_selection"] = capped
        atomic_write_json(args.selection_out, manifest)
    if args.select_only:
        if args.out:
            out_dir.mkdir(parents=True, exist_ok=True)
            atomic_write_json(out_dir / "selection.json", summary)
        if args.json:
            print(json.dumps(summary, indent=1, default=str))
        else:
            print("alerts=%d eligible_unseen=%d excluded=%s cap=%d shard=%s selected=%d keep=%d spend_leg=%d backlog_after_cap=%d deferred_vetting=%d registry_seeded=%d (from %d files) est_tri_min_this_shard=%.0f" % (summary["alerts_total"], summary["eligible_unseen"], excluded, args.cap, summary["shard"], len(selected), summary["selected_keep"], summary["selected_spend_depth_leg"], summary["backlog_remaining_after_cap"], deferred["count"], seeded[0], seeded[1], summary["estimated_triceratops_minutes_this_shard"]))
            for row in summary["selected"]:
                print("rank %3d TIC %-10d %-9s priority %-8s spend_leg %-5s depth_ppm %s combined_snr %s first_seen %s" % (row["rank"], row["tic"], row["vetting_verdict"], row["priority_score"], row["spend_depth_leg"], ("%.0f" % row["depth_ppm"]) if row["depth_ppm"] is not None else None, ("%.1f" % row["combined_snr"]) if row["combined_snr"] is not None else None, row["first_seen"]))
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out_dir / "selection.json", summary)
    selected, dropped = claim_selected(args.registry, selected, claim_owner, args.claim_ttl_hours)
    if dropped:
        print("dropped at claim time (validated/claimed elsewhere): %s" % dropped, flush=True)
        summary["dropped_at_claim"] = dropped
        summary["selected_this_shard"] = len(selected)
        atomic_write_json(out_dir / "selection.json", summary)
    started = time.time()
    result = run_validation(args, selected, out_dir, claim_owner)
    summary["elapsed_min"] = round((time.time() - started) / 60.0, 2)
    summary["prescreened_out"] = result["prescreened_out"]
    summary["eligible_for_triceratops"] = result["eligible_for_triceratops"]
    summary["errors"] = result["errors"]
    summary["triceratops"] = [{"tic": r.get("tic"), "FPP": r.get("FPP"), "NFPP": r.get("NFPP")} for r in result["triceratops"]]
    summary["deferred_vetting"] = deferred_vetting_report(args.deferred)
    atomic_write_json(out_dir / "summary.json", summary)
    write_report(out_dir, summary, result)
    print(json.dumps({k: summary[k] for k in ("alerts_total", "eligible_unseen", "selected_this_shard", "backlog_remaining_after_cap", "prescreened_out", "eligible_for_triceratops", "triceratops", "elapsed_min")}, indent=1, default=str))
    print("deferred_vetting=%d out=%s" % (summary["deferred_vetting"]["count"], out_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
