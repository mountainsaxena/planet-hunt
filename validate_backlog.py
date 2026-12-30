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
  from runs/**/triceratops*.json AND runs/**/tri_*.json results with a
  non-null FPP (the Dec 16 backlog shards wrote tri_<tic>.json /
  tri_tic_<tic>.json; missing that glob would re-validate 31 TICs),
  plus the legacy runs/validation/tic_*_results.json format, e.g.
  TIC 67765541.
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
2. Light curves: cached files under data/mastDownload, with any
   sector missing from cache (daily >24h prune) re-downloaded from
   MAST by run_validation_batch092924.ensure_cached (Dec 22 2026 fix
   for 99/160 no-cached-LCs errors). Refined ephemeris
   (run_validation_batch092924.refine_ephemeris:
   period/t0 grid search across sectors, Dec 14 method) + least-squares
   box depth at the refined ephemeris; the LS depth error is rescaled
   by the residual scatter, giving a coherent SNR.  Odd/even, secondary
   (phase 0.5) and per-sector depths / quadrature SNR are recorded.
3. Centroid check via run_centroid_checks.run_one at the REFINED
   ephemeris (as in run_validation_2026_12_16_keep_batchA).
4. Free shape gate (diagnose/shape_gate, Dec 16 lesson from
   TIC 287226313: a broad stellar-modulation dip cleared the formal
   spend trigger with FPP~0): folded-profile FWHM vs the expected
   central-transit T14 from TIC stellar density/radius (flag >2x),
   harmonic amplitudes a1-a12 vs LS box depth (flag any
   a_k/depth >0.35 at >=5 sigma; Dec 20, a9 alias TIC 252760182
   proved a1-a8 insufficient), negative-secondary gate
   (brightening <-0.3x depth at >=5 sigma blocks), and
   per-cycle harmonic-template amplitude stability (flag CV>0.4 with
   chi2/dof>5).  Any flag = stellar-modulation suspect.  The credible
   spend trigger is FPP<0.05 AND NFPP<0.01 AND depth>800 ppm AND radius 1-4.5 Rearth AND no shape
   flag; flagged targets get NO TRICERATOPS run and no FPP is read
   (recorded shape_blocked).  Registry entries marked killed
   (deep-vet alias kills) are never re-validated or resurrected.  Stellar params are fetched (MAST TIC TAP, cached in
   runs/pipeline/stellar_cache.json) only for depth>800 ppm targets.
5. TRICERATOPS via run_validation_batch092924.triceratops (measured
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

# Dec 17 2026: astropy/lightkurve MAST download progress (in a worker
# thread) can close sys.stdout; the next print then raised
# ValueError: I/O operation on closed file and killed validation
# shards 2/3. Shadow print with a self-healing version that reopens
# fd 1 (the log file) if stdout was closed under us.
def print(*args, **kwargs):
    import builtins, sys
    try:
        builtins.print(*args, **kwargs)
    except ValueError:
        try:
            sys.stdout = os.fdopen(os.dup(1), "w", buffering=1)
            builtins.print(*args, **kwargs)
        except Exception:
            pass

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

    Sources: runs/**/triceratops*.json and runs/**/tri_*.json (list or
    dict, FPP non-null; the Dec 16 backlog shards wrote tri_<tic>.json
    and tri_tic_<tic>.json, 31 TICs the triceratops glob alone missed)
    and legacy runs/validation/tic_*_results.json.  A validated entry
    is never downgraded; source files accumulate; FPP/NFPP come from
    the most recently modified result file for that TIC.
    Returns (registry, n_seeded_tics, n_source_files).
    """
    patterns = [str(REPO / "runs" / "**" / "triceratops*.json"),
                str(REPO / "runs" / "**" / "tri_*.json"),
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
            entry = dict(old)
            if old.get("status") == "killed" or old.get("killed"):
                entry.update({"status": "killed", "killed": True,
                              "shape_flag": True, "spend_trigger": False,
                              "potential_exoplanet": False,
                              "source_files": merged})
            else:
                entry.update({
                    "tic": tic, "status": "validated",
                    "fpp": r.get("FPP"), "nfpp": r.get("NFPP"),
                    "depth_measured_ppm": r.get("depth_measured_ppm") or old.get("depth_measured_ppm"),
                    "period_days": r.get("period_days") or old.get("period_days"),
                    "source_files": merged,
                    "validated_at": old.get("validated_at") or datetime.fromtimestamp(mtime, timezone.utc).isoformat(timespec="seconds"),
                    "attempts": old.get("attempts", 0),
                })
            targets[str(tic)] = entry
        reg["updated_at"] = now_iso()
        atomic_write_json(registry_path, reg)
    return reg, len(best), len(files)


def update_registry(registry_path, tic, fields):
    """Merge fields into one registry entry under lock (shard-safe).
    Never downgrades a validated entry unless fields say validated
    or killed; a killed entry is never overwritten except by
    another killed update."""
    with registry_lock(registry_path):
        reg = load_json(registry_path) or empty_registry()
        targets = reg.setdefault("targets", {})
        old = targets.get(str(tic)) or {"tic": int(tic), "attempts": 0}
        if (old.get("status") == "killed" or old.get("killed")) \
                and fields.get("status") != "killed":
            return old
        if old.get("status") == "validated" \
                and fields.get("status") not in ("validated", "killed"):
            return old
        old.update(fields)
        if fields.get("status") == "killed":
            old["killed"] = True
            old["shape_flag"] = True
            old["spend_trigger"] = False
            old["potential_exoplanet"] = False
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
    excluded = {"validated": 0, "claimed": 0, "prescreened_out": 0, "killed": 0}
    for alert in alerts:
        tic = int(alert["tic"])
        entry = targets.get(str(tic)) or {}
        status = entry.get("status")
        if status == "killed" or entry.get("killed"):
            excluded["killed"] += 1
            continue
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


STELLAR_CACHE_PATH = REPO / "runs" / "pipeline" / "stellar_cache.json"


def _stellar_params_cached(tic):
    """TIC stellar params via planet_hunt.vet, cached on disk.

    Only called for depth>800 ppm (spend-leg) targets, so the daily
    run makes at most a handful of free MAST TAP queries, and repeats
    are cache hits.  Returns None on any failure (gate then relies on
    the harmonic/stability legs and records T14 as unknown).
    """
    cache = load_json(STELLAR_CACHE_PATH) or {}
    if str(tic) in cache:
        return cache[str(tic)]
    try:
        from planet_hunt import vet
        params = vet.stellar_params(int(tic))
    except Exception:
        return None
    cache[str(tic)] = params
    try:
        atomic_write_json(STELLAR_CACHE_PATH, cache)
    except Exception:
        pass
    return params


def expected_t14_days(period_days, depth_ppm, stellar):
    """Expected central-transit T14 (days) from stellar density.

    rho from mass/radius when both exist, else from logg+radius
    (rho = 3g / (4 pi G R)); a/R = (G rho P^2 / (3 pi))^(1/3);
    T14 ~= (P/pi) * (R/a) * (1+k), k = sqrt(depth).  Central (b=0)
    is the LONGEST duration, so FWHM > 2x this cannot be a transit
    on this star at this period (short of e>~0.8 apastron geometry).
    """
    if not stellar or not period_days:
        return None
    rad = stellar.get("rad_rsun")
    mass = stellar.get("mass_msun")
    logg = stellar.get("logg")
    rho_sun = None
    if rad and mass and rad > 0 and mass > 0:
        rho_sun = mass / rad ** 3
    elif rad and logg is not None and rad > 0:
        # g = 10^logg cm/s^2; rho/rho_sun = (g/g_sun) / (R/R_sun), g_sun logg=4.438
        rho_sun = (10.0 ** (logg - 4.438)) / rad
    if not rho_sun or rho_sun <= 0:
        return None
    # a/R from density: (a/R)^3 = G rho P^2 / (3 pi); in solar units
    # G*rho_sun = 3 pi / (P^2) * (a/R)^3 with P in years for a/R=215 (1 AU/R_sun):
    # use rho_sun=1.41 g/cc, G=6.674e-8 cgs, P in seconds.
    p_s = period_days * 86400.0
    a_over_r = (6.674e-8 * (rho_sun * 1.41) * p_s ** 2 / (3.0 * np.pi)) ** (1.0 / 3.0)
    if not np.isfinite(a_over_r) or a_over_r <= 1.0:
        return None
    k = np.sqrt(max(depth_ppm or 0.0, 0.0) * 1e-6)
    return float(period_days / np.pi / a_over_r * (1.0 + k))


HARMONIC_GATE_VERSION = "a1-a12+negsec-v1"


def shape_gate(t, fl, er, period, t0, duration_d, depth_ppm, tic=None,
               stellar=None, fetch_stellar=True, secondary=None):
    """Free stellar-modulation shape gate (Dec 16, TIC 287226313).

    Metrics on the stitched LC at the refined ephemeris:
    * folded-profile FWHM vs expected central T14 (flag ratio > 2)
    * harmonic amplitudes a1-a12 vs LS box depth (flag any
      a_k/depth > 0.35 at >=5 sigma; a narrow box transit has
      a_k/depth <= 2/(k*pi) <= 0.32 for k>=2, while a pulsator
      alias folded at k x P_true has one dominant a_k ~ depth;
      Dec 19-20 kills at a3/a5/a5/a9)
    * negative secondary: secondary brightening < -0.3 x depth at
      >=5 sigma (alias peak at phase 0.5)
    * per-cycle harmonic-template amplitude stability (flag CV > 0.4
      with chi2/dof > 5 over >= 8 well-measured cycles)
    Any flag => shape_flag True (stellar-modulation suspect); the
    credible spend trigger requires no flag.  Metrics that cannot be
    measured are None and never flag on their own.
    """
    t = np.asarray(t, float)
    fl = np.asarray(fl, float)
    er = np.asarray(er, float)
    ok = np.isfinite(t) & np.isfinite(fl) & np.isfinite(er) & (er > 0)
    t, fl, er = t[ok], fl[ok], er[ok]
    out = {"gate_version": HARMONIC_GATE_VERSION,
           "fwhm_h": None, "expected_t14_h": None, "fwhm_over_t14": None,
           "harmonic_a1_ppm": None, "harmonic_a2_ppm": None,
           "a1_over_depth": None,
           "harmonic_amplitudes_ppm": {}, "harmonic_over_depth": {},
           "harmonic_sigma": {}, "max_harmonic_k": None,
           "max_harmonic_over_depth": None,
           "secondary_over_depth": None, "secondary_snr": None,
           "amplitude_cv": None,
           "amplitude_chi2_dof": None, "n_cycles_measured": 0,
           "stellar": stellar, "flags": [], "shape_flag": False}
    if secondary and secondary.get("depth_ppm") is not None and depth_ppm:
        out["secondary_over_depth"] = float(secondary["depth_ppm"] / depth_ppm)
        out["secondary_snr"] = secondary.get("snr")
    if len(t) < 100 or not period or period <= 0 or not depth_ppm or depth_ppm <= 0:
        out["flags"] = ["shape_unmeasured"]
        return out
    ph = ((t - t0 + period / 2.0) % period) - period / 2.0
    # --- folded-profile FWHM ---
    bw = max(period / 500.0, (duration_d or period / 50.0) / 8.0)
    edges = np.arange(-period / 2.0, period / 2.0 + bw, bw)
    if len(edges) > 3:
        idx = np.clip(np.digitize(ph, edges) - 1, 0, len(edges) - 2)
        centers = 0.5 * (edges[:-1] + edges[1:])
        prof = np.full(len(centers), np.nan)
        for i in range(len(centers)):
            m = idx == i
            if m.sum() >= 3:
                prof[i] = np.median(fl[m])
        far = np.abs(centers) > max(3.0 * (duration_d or 0), 0.2 * period)
        near = np.abs(centers) <= max(duration_d or 0, 0.1 * period)
        if np.isfinite(prof[far]).sum() >= 5 and np.isfinite(prof[near]).any():
            baseline = float(np.nanmedian(prof[far]))
            j = int(np.nanargmin(np.where(near, prof, np.inf)))
            prof_depth = baseline - float(prof[j])
            if prof_depth > 0:
                half = baseline - prof_depth / 2.0
                lo = j
                while lo > 0 and np.isfinite(prof[lo - 1]) and prof[lo - 1] < half:
                    lo -= 1
                hi = j
                while hi < len(prof) - 1 and np.isfinite(prof[hi + 1]) and prof[hi + 1] < half:
                    hi += 1
                out["fwhm_h"] = float((hi - lo + 1) * bw * 24.0)
                out["profile_depth_ppm"] = float(prof_depth * 1e6)
    # --- harmonic fit a1-a12 (joint), one 5-sigma clip pass ---
    w_phase = 2.0 * np.pi * (t - t0) / period
    cols = [np.ones_like(t)]
    for h in range(1, 13):
        cols += [np.cos(h * w_phase), np.sin(h * w_phase)]
    X = np.column_stack(cols)
    sigma = np.maximum(er, np.nanmedian(er) * 0.2)
    keep = np.ones(len(t), bool)
    beta = None
    cov = None
    for _ in range(2):
        Xk, yk, sk = X[keep], fl[keep], sigma[keep]
        w = 1.0 / sk ** 2
        try:
            cov = np.linalg.pinv((Xk.T * w) @ Xk)
            beta = cov @ ((Xk.T * w) @ yk)
        except np.linalg.LinAlgError:
            beta = None
            cov = None
            break
        resid = fl - X @ beta
        scat = 1.4826 * np.median(np.abs(resid - np.median(resid)))
        if not scat or not np.isfinite(scat):
            break
        keep = np.abs(resid - np.median(resid)) < 5.0 * scat
    if beta is not None:
        resid_k = fl[keep] - X[keep] @ beta
        chi2_dof_h = float(np.sum((resid_k / sigma[keep]) ** 2)
                           / max(1, int(keep.sum()) - X.shape[1]))
        err_scale = max(1.0, chi2_dof_h)
        for k in range(1, 13):
            amp = float(np.hypot(beta[2 * k - 1], beta[2 * k]) * 1e6)
            var = max(cov[2 * k - 1, 2 * k - 1] + cov[2 * k, 2 * k], 0.0) \
                if cov is not None else 0.0
            amp_err = float(np.sqrt(var * err_scale) * 1e6)
            out["harmonic_amplitudes_ppm"]["a%d" % k] = amp
            out["harmonic_over_depth"]["a%d" % k] = float(amp / depth_ppm)
            out["harmonic_sigma"]["a%d" % k] = \
                float(amp / amp_err) if amp_err > 0 else None
        out["harmonic_a1_ppm"] = out["harmonic_amplitudes_ppm"]["a1"]
        out["harmonic_a2_ppm"] = out["harmonic_amplitudes_ppm"]["a2"]
        out["a1_over_depth"] = out["harmonic_over_depth"]["a1"]
        kmax = max(range(1, 13), key=lambda k: out["harmonic_over_depth"]["a%d" % k])
        out["max_harmonic_k"] = kmax
        out["max_harmonic_over_depth"] = out["harmonic_over_depth"]["a%d" % kmax]
        # --- per-cycle amplitude stability vs harmonic template ---
        template = X[:, 1:7] @ beta[1:7]  # a1-a3 template, as before
        epoch = np.round((t - t0) / period).astype(int)
        scales, errs = [], []
        for e in np.unique(epoch):
            m = (epoch == e) & keep
            if m.sum() < 20:
                continue
            ww = 1.0 / sigma[m] ** 2
            denom = float(np.sum(ww * template[m] ** 2))
            if denom <= 0:
                continue
            scale = float(np.sum(ww * template[m] * (fl[m] - beta[0])) / denom)
            err = float(1.0 / np.sqrt(denom))
            if np.isfinite(scale) and err < 0.5:
                scales.append(scale)
                errs.append(err)
        out["n_cycles_measured"] = len(scales)
        if len(scales) >= 8:
            scales = np.array(scales)
            errs = np.array(errs)
            wmean = float(np.sum(scales / errs ** 2) / np.sum(1.0 / errs ** 2))
            chi2_dof = float(np.sum(((scales - wmean) / errs) ** 2) / max(1, len(scales) - 1))
            out["amplitude_chi2_dof"] = chi2_dof
            if abs(wmean) > 0.3:
                out["amplitude_cv"] = float(np.std(scales) / abs(wmean))
    # --- expected T14 (stellar fetch only on the spend leg) ---
    if stellar is None and fetch_stellar and tic is not None and depth_ppm > 800:
        stellar = _stellar_params_cached(tic)
        out["stellar"] = stellar
    t14 = expected_t14_days(period, depth_ppm, stellar)
    if t14:
        out["expected_t14_h"] = float(t14 * 24.0)
        if out["fwhm_h"]:
            out["fwhm_over_t14"] = float(out["fwhm_h"] / out["expected_t14_h"])
    flags = []
    if out["fwhm_over_t14"] is not None and out["fwhm_over_t14"] > 2.0:
        flags.append("fwhm_%.1fx_expected_t14" % out["fwhm_over_t14"])
    for k in range(1, 13):
        ratio = out["harmonic_over_depth"].get("a%d" % k)
        sig = out["harmonic_sigma"].get("a%d" % k)
        # a2 box-transit max is 2/(2*pi)=0.32, close to 0.35;
        # use 0.45 there (alias/ellipsoidal a2 is ~0.7-1.7).
        thresh = 0.45 if k == 2 else 0.35
        if ratio is not None and ratio > thresh and sig is not None and sig >= 5.0:
            flags.append("harmonic_a%d_%.2f_of_depth" % (k, ratio))
    if (out["secondary_over_depth"] is not None
            and out["secondary_over_depth"] < -0.3
            and out["secondary_snr"] is not None
            and out["secondary_snr"] <= -5.0):
        flags.append("negative_secondary_%.2f_of_depth" % out["secondary_over_depth"])
    if (out["amplitude_cv"] is not None and out["amplitude_cv"] > 0.4
            and (out["amplitude_chi2_dof"] or 0) > 5.0
            and (out["a1_over_depth"] or 0) > 0.2):
        flags.append("amplitude_unstable_cv_%.2f" % out["amplitude_cv"])
    out["flags"] = flags
    out["shape_flag"] = bool(flags)
    return out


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
    try:
        shape = shape_gate(t, fl, er, period, t0, duration_d,
                           main.get("depth_ppm"), tic=tic,
                           secondary=secondary)
    except Exception:
        shape = {"shape_flag": False, "flags": ["shape_gate_error"],
                 "error": traceback.format_exc()[-500:]}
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
        "shape_gate": shape,
        "shape_flag": bool(shape.get("shape_flag")),
        "per_sector_refined": per_sector,
        "quadrature_snr_refined_persector": quad,
        "n_points": int(len(t)),
        "median_cadence_d": exptime,
        "lc_files": used,
    }


def cheap_kill_flags(d):
    """Cheap kills before TRICERATOPS (Dec 30 2026 audit): odd/even,
    per-sector depth consistency, EB-like secondary. Harmonic a1-a12
    + negative-secondary already run inside diagnose/shape_gate, and
    centroid runs before TRICERATOPS below. Thresholds mirror the
    Potential deep_check so a target that could never pass deep vet
    does not burn TRICERATOPS time. Missing measurements never kill."""
    flags = []
    oe = d.get("odd_even_ratio_refined")
    if oe is not None and not (0.5 <= oe <= 2.0):
        flags.append("odd_even_ratio_%.2f" % oe)
    sec = (d.get("secondary") or {}).get("depth_ppm")
    main = (d.get("ls_depth") or {}).get("depth_ppm")
    if sec is not None and main and sec / main >= 0.5:
        flags.append("secondary_ratio_%.2f" % (sec / main))
    rows = [(s["depth_ppm"], s["err_ppm"])
            for s in (d.get("per_sector_refined") or [])
            if s.get("depth_ppm") is not None and s.get("err_ppm")]
    if len(rows) >= 3:
        wsum = sum(1.0 / e ** 2 for _, e in rows)
        mean = sum(x / e ** 2 for x, e in rows) / wsum
        chi2 = sum(((x - mean) / e) ** 2 for x, e in rows) / (len(rows) - 1)
        if chi2 > 25.0:
            flags.append("per_sector_chi2_dof_%.1f" % chi2)
    return flags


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
    eligible, prescreened, shape_blocked = [], [], []
    for alert in selected:
        tic = int(alert["tic"])
        if tic in errors or str(tic) not in diagnostics:
            continue
        d = diagnostics[str(tic)]
        if "shape_gate_error" in ((d.get("shape_gate") or {}).get("flags") or []):
            errors[tic] = "shape_gate_error: %s" % (d.get("shape_gate") or {}).get("error")
            continue
        snr = d.get("coherent_snr")
        if args.prescreen and (snr is None or snr < args.prescreen_snr_min):
            prescreened.append(tic)
            update_registry(args.registry, tic, {"status": "prescreened_out", "coherent_snr": snr, "ls_depth_ppm": (d.get("ls_depth") or {}).get("depth_ppm"), "prescreen_snr_min": args.prescreen_snr_min, "prescreened_at": now_iso(), "out_dir": str(out_dir), "claimed_by": claim_owner})
            print("PRESCREEN SKIP TRICERATOPS TIC %d coherentSNR %s < %.1f" % (tic, snr, args.prescreen_snr_min), flush=True)
        elif cheap_kill_flags(d):
            flags = cheap_kill_flags(d)
            shape_blocked.append(tic)
            update_registry(args.registry, tic, {"status": "validated", "gate_blocked": True, "cheap_kill_flags": flags, "harmonic_gate": HARMONIC_GATE_VERSION, "shape_flag": False, "fpp": None, "nfpp": None, "formal_spend_trigger": None, "spend_trigger": False, "potential_exoplanet": False, "depth_measured_ppm": (d.get("ls_depth") or {}).get("depth_ppm"), "period_days": d.get("period_refined"), "coherent_snr": snr, "centroid_verdict": None, "validated_at": now_iso(), "out_dir": str(out_dir), "claimed_by": claim_owner})
            print("CHEAP-KILL TIC %d flags=%s (no TRICERATOPS)" % (tic, flags), flush=True)
        elif d.get("shape_flag"):
            shape_blocked.append(tic)
            update_registry(args.registry, tic, {"status": "validated", "gate_blocked": True, "harmonic_gate": HARMONIC_GATE_VERSION, "shape_flag": True, "shape_flags": (d.get("shape_gate") or {}).get("flags"), "fpp": None, "nfpp": None, "formal_spend_trigger": None, "spend_trigger": False, "potential_exoplanet": False, "depth_measured_ppm": (d.get("ls_depth") or {}).get("depth_ppm"), "period_days": d.get("period_refined"), "coherent_snr": snr, "centroid_verdict": None, "validated_at": now_iso(), "out_dir": str(out_dir), "claimed_by": claim_owner})
            print("SHAPE BLOCKED TIC %d flags=%s (no TRICERATOPS)" % (tic, (d.get("shape_gate") or {}).get("flags")), flush=True)
        else:
            eligible.append(tic)
    centroids = {}
    if not args.skip_centroid:
        import run_centroid_checks as rc
        for tic in eligible:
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
        atomic_write_json(out_dir / "centroid_refined_results.json", [centroids[t] for t in eligible if t in centroids])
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
            r["shape_gate"] = d.get("shape_gate")
            r["shape_flag"] = bool(d.get("shape_flag"))
            depth_for_trigger = r.get("depth_measured_ppm") or r["ls_depth_ppm"] or 0
            from planet_hunt.potential import implied_radius_rearth
            stellar = (d.get("shape_gate") or {}).get("stellar") or {}
            if not stellar.get("rad_rsun") and depth_for_trigger > 800:
                stellar = _stellar_params_cached(tic) or {}
            r["radius_rearth"] = implied_radius_rearth(
                depth_for_trigger, stellar.get("rad_rsun"))
            # Tightened Dec 30 2026: FPP<0.05, NFPP<0.01, radius sanity.
            r["formal_spend_trigger"] = bool(
                r.get("FPP") is not None and r["FPP"] < 0.05
                and r.get("NFPP") is not None and r["NFPP"] < 0.01
                and depth_for_trigger > 800
                and r["radius_rearth"] is not None
                and 1.0 <= r["radius_rearth"] <= 4.5)
            # Credible trigger: formal legs AND free shape gate passes.
            r["spend_trigger"] = bool(r["formal_spend_trigger"] and not r["shape_flag"])
            from planet_hunt.potential import deep_check, is_potential
            r["potential_exoplanet"] = is_potential(
                r.get("FPP"), depth_for_trigger, r["shape_flag"],
                r["centroid_verdict"], nfpp=r.get("NFPP"),
                radius_rearth=r.get("radius_rearth"))
            r["auto_deep_check"] = None
            if r["potential_exoplanet"]:
                # Automatic deep testing on threshold entry (Sonam
                # Dec 17): free/local/catalog only, no spend/submit.
                r["auto_deep_check"] = deep_check(
                    tic, d, centroids.get(tic), catalog_meta)
                atomic_write_json(
                    out_dir / ("deep_check_tic_%d.json" % tic),
                    r["auto_deep_check"])
                print("POTENTIAL EXOPLANET TIC %d auto deep check %s"
                      % (tic, r["auto_deep_check"]["all_pass"]), flush=True)
            if r.get("FPP") is not None:
                update_registry(args.registry, tic, {"status": "validated", "fpp": r.get("FPP"), "nfpp": r.get("NFPP"), "depth_measured_ppm": r.get("depth_measured_ppm"), "period_days": r.get("period_days"), "coherent_snr": d.get("coherent_snr"), "centroid_verdict": r["centroid_verdict"], "radius_rearth": r.get("radius_rearth"), "shape_flag": r["shape_flag"], "shape_flags": (d.get("shape_gate") or {}).get("flags"), "harmonic_gate": HARMONIC_GATE_VERSION, "gate_blocked": False, "formal_spend_trigger": r["formal_spend_trigger"], "spend_trigger": r["spend_trigger"], "potential_exoplanet": r["potential_exoplanet"], "auto_deep_check": r["auto_deep_check"], "source_files": [os.path.relpath(str(out_dir / "triceratops_results.json"), REPO)], "validated_at": now_iso(), "out_dir": str(out_dir), "claimed_by": claim_owner})
            else:
                update_registry(args.registry, tic, {"status": "error", "error": r.get("error"), "coherent_snr": d.get("coherent_snr"), "out_dir": str(out_dir), "claimed_by": claim_owner})
        atomic_write_json(out_dir / "triceratops_results.json", tri_results)
    elif eligible and args.skip_triceratops:
        print("TRICERATOPS skipped by flag for %d eligible targets" % len(eligible), flush=True)
    for tic, err in errors.items():
        update_registry(args.registry, tic, {"status": "error", "error": err, "out_dir": str(out_dir), "claimed_by": claim_owner})
    return {"catalog": catalog_meta, "diagnostics": diagnostics, "centroids": {str(k): v for k, v in centroids.items()}, "eligible_for_triceratops": eligible, "prescreened_out": prescreened, "shape_blocked": shape_blocked, "triceratops": tri_results, "errors": {str(k): v for k, v in errors.items()}}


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
            if old.get("status") in ("validated", "killed") or old.get("killed"):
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
    lines = ["# Validation backlog run", "", "- Generated: %s" % summary["generated_at"], "- Cap (total across shards): %s; shard: %s; prescreen: %s" % (summary["cap_total_across_shards"], summary["shard"], summary["prescreen"]), "- Alerts: %d; eligible unseen: %d; selected this shard: %d; backlog after cap: %d" % (summary["alerts_total"], summary["eligible_unseen"], summary["selected_this_shard"], summary["backlog_remaining_after_cap"]), "- Deferred vetting (not yet vetted, not selected): %d" % summary["deferred_vetting"]["count"], "- Prescreened out (no TRICERATOPS): %s" % (result.get("prescreened_out") or []), "- Shape-blocked a1-a12/negative-secondary (no TRICERATOPS, no FPP read): %s" % (result.get("shape_blocked") or []), "- Errors: %s" % list((result.get("errors") or {}).keys()), "- Credible spend triggers (FPP<0.05, NFPP<0.01, depth>800ppm, radius 1-4.5 Rearth, shape pass): %s" % [r["tic"] for r in (result.get("triceratops") or []) if r.get("spend_trigger")], "- Formal triggers blocked by shape gate: %s" % [r["tic"] for r in (result.get("triceratops") or []) if r.get("formal_spend_trigger") and not r.get("spend_trigger")], "", "| rank | TIC | verdict | priority | spend leg | LS depth ppm | coherent SNR | shape flag | centroid | FPP |", "|---:|---:|---|---:|---|---:|---:|---|---|---:|"]
    for row in summary["selected"]:
        tic = row["tic"]
        d = diag.get(str(tic)) or {}
        ls = (d.get("ls_depth") or {}).get("depth_ppm")
        lines.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (row["rank"], tic, row["vetting_verdict"], row["priority_score"], row["spend_depth_leg"], ("%.0f" % ls) if ls is not None else "-", ("%.2f" % d["coherent_snr"]) if d.get("coherent_snr") is not None else "-", ((d.get("shape_gate") or {}).get("flags") or "-"), (cent.get(str(tic)) or {}).get("verdict") or "-", ("%.4f" % tri[tic]["FPP"]) if tic in tri and tri[tic].get("FPP") is not None else "-"))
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
        # Slice FIRST, then re-filter only this shard's slice against
        # the live registry. Filtering the whole capped list before
        # slicing breaks disjointness when shards start concurrently:
        # targets claimed by a sibling shard vanish from the list, the
        # round-robin indices shift, and later shards get wrong/zero
        # targets (cap8 test Dec 16: shard 3/4 selected 0).
        selected = capped[shard[0]::shard[1]] if shard else list(capped)
        live, _ex = rank_alerts(selected, registry, prescreen=args.prescreen, spend_first=args.spend_first, claim_ttl_hours=args.claim_ttl_hours, include_claimed=args.include_claimed, claim_owner=claim_owner)
        live_tics = {int(r["tic"]) for r in live}
        selected = [r for r in selected if int(r["tic"]) in live_tics]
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
    summary["shape_blocked"] = result.get("shape_blocked") or []
    summary["eligible_for_triceratops"] = result["eligible_for_triceratops"]
    summary["errors"] = result["errors"]
    summary["triceratops"] = [{"tic": r.get("tic"), "FPP": r.get("FPP"), "NFPP": r.get("NFPP"), "shape_flag": r.get("shape_flag"), "formal_spend_trigger": r.get("formal_spend_trigger"), "spend_trigger": r.get("spend_trigger")} for r in result["triceratops"]]
    summary["spend_triggers"] = [r["tic"] for r in result["triceratops"] if r.get("spend_trigger")]
    summary["formal_triggers_shape_blocked"] = [r["tic"] for r in result["triceratops"] if r.get("formal_spend_trigger") and not r.get("spend_trigger")]
    summary["potential_exoplanets"] = [r["tic"] for r in result["triceratops"] if r.get("potential_exoplanet")]
    summary["deferred_vetting"] = deferred_vetting_report(args.deferred)
    atomic_write_json(out_dir / "summary.json", summary)
    write_report(out_dir, summary, result)
    print(json.dumps({k: summary[k] for k in ("alerts_total", "eligible_unseen", "selected_this_shard", "backlog_remaining_after_cap", "prescreened_out", "shape_blocked", "eligible_for_triceratops", "triceratops", "elapsed_min")}, indent=1, default=str))
    print("deferred_vetting=%d out=%s" % (summary["deferred_vetting"]["count"], out_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
