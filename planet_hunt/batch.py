"""Batch search: run the validated Test 0 pipeline over a target list.

The per-star flow mirrors test0_toi7930.py exactly (same functions, same
period grid, same validation steps) so the Test 0 validation still applies:
per-sector clean + bin, BLS powers summed on a shared period grid, narrow
per-sector BLS for depth/SNR, odd/even test on the best sector only, and a
phase-fold plot. Differences from Test 0: no expected values, per-star
try/except so one failure cannot kill the batch, and a validation verdict
plus rank score per star.

Verdicts (a candidate is not a discovery -- see README):
  pass       multi-sector signal (depth > 0, SNR > 5 in >= 2 sectors),
             depths consistent across those sectors (ratio < 3),
             odd/even depths consistent (ratio 0.5-2.0),
             depth 100-10,000 ppm, duration 0.5-8 h.
  watch      most of the above, but one leg is weak: only one sector
             SNR > 5 with >= 2 sectors positive but weaker, or depths
             consistent only within a factor 3-5, or the odd/even test
             could not be measured.
  likely_eb  depth > 10,000 ppm, or odd/even depths inconsistent
             (ratio outside 0.4-2.5 with both measured), or depth
             > 5,000 ppm with an inconsistent or unmeasured odd/even.
  noise      everything else.
"""

import json
import time
from pathlib import Path

import numpy as np

from planet_hunt.fetch import fetch_lightcurves
from planet_hunt.search import (
    best_result,
    bin_for_search,
    clean_and_flatten,
    combined_bls_power,
    run_bls,
)
from planet_hunt.validate import odd_even_depths, per_sector_depths, phase_fold_plot

# Shared coarse period grid, identical to Test 0: frequency-uniform,
# ~10 samples per BLS peak width for a 27-day sector baseline.
FREQS = np.arange(0.1, 2.0 + 1e-9, 1.0 / (27.0 * 10.0))
PERIOD_GRID = np.sort(1.0 / FREQS)

VERDICT_ORDER = {"pass": 0, "watch": 1, "likely_eb": 2, "noise": 3}


def classify(result):
    """Assign a validation verdict to a per-star result dict."""
    best = result.get("best") or {}
    depth = best.get("depth_ppm")
    duration = best.get("duration_hours")
    per_sector = result.get("per_sector") or []
    scored = [r for r in per_sector if r.get("depth_ppm") is not None and r.get("snr") is not None]
    strong = [r for r in scored if r["depth_ppm"] > 0 and r["snr"] > 5]
    positive = [r for r in scored if r["depth_ppm"] > 0 and r["snr"] > 3]
    oe = result.get("odd_even") or {}
    odd = (oe.get("odd") or {}).get("depth_ppm")
    even = (oe.get("even") or {}).get("depth_ppm")
    oe_measured = (
        odd is not None and even is not None and odd > 0 and even > 0
    )
    oe_ratio = (odd / even) if oe_measured else None
    oe_ok = oe_ratio is not None and 0.5 <= oe_ratio <= 2.0

    if depth is None or duration is None:
        return "noise", "no BLS fit"
    depths = [r["depth_ppm"] for r in strong]
    depth_ratio = (max(depths) / min(depths)) if len(depths) >= 2 and min(depths) > 0 else None
    depth_consistent = depth_ratio is not None and depth_ratio < 3.0
    depth_ok = 100.0 <= depth <= 10000.0
    duration_ok = 0.5 <= duration <= 8.0

    if depth > 10000.0:
        return "likely_eb", f"depth {depth:.0f} ppm too deep for a planet"
    if oe_measured and not (0.4 <= oe_ratio <= 2.5):
        return "likely_eb", f"odd/even depths inconsistent (ratio {oe_ratio:.2f})"
    if depth > 5000.0 and not oe_ok:
        return "likely_eb", f"depth {depth:.0f} ppm with unconfirmed odd/even"
    if (
        len(strong) >= 2
        and depth_consistent
        and oe_ok
        and depth_ok
        and duration_ok
    ):
        return "pass", "multi-sector signal, consistent depths, odd/even consistent"
    if len(strong) >= 2 and depth_ratio is not None and depth_ratio < 5.0 and depth_ok and duration_ok:
        return "watch", "multi-sector signal but depths or odd/even only loosely consistent"
    if len(strong) == 1 and len(positive) >= 2 and depth_ok and duration_ok:
        return "watch", "one strong sector, weaker signal in another sector"
    return "noise", "does not meet the validation bar"


def run_star(tic, tmag, project_root):
    """Run the full pipeline for one TIC. Never raises: failures are
    reported in the returned dict with status != 'ok'."""
    started = time.time()
    result = {"tic": int(tic), "tmag": float(tmag), "status": "ok"}
    try:
        collection, stitched = fetch_lightcurves(tic, cache_dir=str(project_root / "data"))
    except Exception as exc:  # noqa: BLE001 - per-star failure, not a batch failure
        result.update({"status": "fetch_failed", "error": str(exc), "elapsed_s": time.time() - started})
        return result
    try:
        sectors = sorted({lc.meta.get("SECTOR") for lc in collection})
        result["sectors"] = sectors
        result["n_points"] = int(len(stitched))
        flat_by_sector = {}
        binned_by_sector = {}
        for lc in collection:
            sector = lc.meta.get("SECTOR")
            flat = clean_and_flatten(lc)
            flat_by_sector[sector] = flat
            binned_by_sector[sector] = bin_for_search(flat, bin_minutes=10.0)
        grid, combined, _per_sector = combined_bls_power(
            [binned_by_sector[s] for s in sectors], PERIOD_GRID
        )
        coarse_idx = int(np.argmax(combined))
        coarse_period = float(grid[coarse_idx])
        coarse_snr = float(combined[coarse_idx])
        result["coarse_period_days"] = coarse_period
        result["coarse_combined_snr"] = coarse_snr

        per_sector = per_sector_depths(collection, coarse_period, 0.08)
        result["per_sector"] = per_sector
        scored = [r for r in per_sector if r.get("snr") is not None]
        if not scored:
            result.update({"status": "no_signal", "elapsed_s": time.time() - started})
            verdict, reason = classify(result)
            result["verdict"], result["verdict_reason"] = verdict, reason
            return result
        best_sector = max(scored, key=lambda r: r["snr"])["sector"]
        result["best_sector"] = best_sector
        narrow = run_bls(
            binned_by_sector[best_sector],
            period_min=0.995 * coarse_period,
            period_max=1.005 * coarse_period,
            durations=(0.04, 0.08, 0.16),
        )
        best = best_result(narrow)
        # Keep the best sector's own fit for the odd/even test: it must
        # run on that sector's own data, where its own period/t0 are
        # coherent (mirrors test0_toi7930.py).
        sector_period = best["period_days"]
        sector_t0 = best["t0"]
        scored_periods = [
            r for r in per_sector
            if r.get("snr") is not None and r.get("period_days") is not None
        ]
        consensus = float(np.average(
            [r["period_days"] for r in scored_periods],
            weights=[r["snr"] for r in scored_periods],
        ))
        best["period_days"] = consensus
        result["best"] = best
        # Odd/even on the best sector only, with that sector's own fit
        # (the stitched baseline is not phase-coherent across years).
        sector_flat = flat_by_sector[best_sector]
        odd_even = odd_even_depths(
            sector_flat.time.value, sector_flat.flux.value,
            sector_period, sector_t0, best["duration_days"],
        )
        result["odd_even"] = odd_even
        verdict, reason = classify(result)
        result["verdict"] = verdict
        result["verdict_reason"] = reason
    except Exception as exc:  # noqa: BLE001 - per-star failure, not a batch failure
        result.update({"status": "failed", "error": str(exc)})
    result["elapsed_s"] = time.time() - started
    return result


def rank_key(result):
    """Sort key: verdict tier first, then combined SNR descending."""
    verdict = result.get("verdict", "noise")
    snr = result.get("coarse_combined_snr") or 0.0
    return (VERDICT_ORDER.get(verdict, 3), -snr)


def make_fold_plot(tic, result, out_path, project_root):
    """Regenerate the phase-fold plot for a ranked candidate from cached
    data (light curves are cached under data/, so this is a fast re-read)."""
    from planet_hunt.fetch import fetch_lightcurves as _fetch

    collection, _stitched = _fetch(tic, cache_dir=str(project_root / "data"))
    best_sector = result["best_sector"]
    flat = None
    for lc in collection:
        if lc.meta.get("SECTOR") == best_sector:
            flat = clean_and_flatten(lc)
            break
    if flat is None:
        raise RuntimeError(f"sector {best_sector} not found for TIC {tic}")
    best = result["best"]
    return phase_fold_plot(
        flat, best["period_days"], best["t0"], best["duration_days"],
        out_path,
        f"TIC {tic}, sector {best_sector} -- P={best['period_days']:.4f} d, "
        f"depth={best['depth_ppm']:.0f} ppm",
    )


def results_table(results):
    """Flatten ranked results into CSV-ready rows."""
    rows = []
    for rank, r in enumerate(sorted(results, key=rank_key), start=1):
        best = r.get("best") or {}
        oe = r.get("odd_even") or {}
        rows.append(
            {
                "rank": rank,
                "tic": r.get("tic"),
                "tmag": r.get("tmag"),
                "verdict": r.get("verdict", ""),
                "verdict_reason": r.get("verdict_reason", ""),
                "period_days": best.get("period_days"),
                "depth_ppm": best.get("depth_ppm"),
                "duration_hours": best.get("duration_hours"),
                "coarse_combined_snr": r.get("coarse_combined_snr"),
                "best_sector": r.get("best_sector"),
                "n_sectors": len(r.get("sectors") or []),
                "sectors": ";".join(str(s) for s in (r.get("sectors") or [])),
                "per_sector_snr": ";".join(
                    f"{row.get('sector')}:{row.get('snr') if row.get('snr') is not None else 'NA'}"
                    for row in (r.get("per_sector") or [])
                ),
                "per_sector_depth_ppm": ";".join(
                    f"{row.get('sector')}:{row.get('depth_ppm') if row.get('depth_ppm') is not None else 'NA'}"
                    for row in (r.get("per_sector") or [])
                ),
                "odd_depth_ppm": (oe.get("odd") or {}).get("depth_ppm"),
                "even_depth_ppm": (oe.get("even") or {}).get("depth_ppm"),
                "status": r.get("status", ""),
                "error": r.get("error", ""),
                "elapsed_s": r.get("elapsed_s"),
            }
        )
    return rows
