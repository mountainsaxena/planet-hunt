"""Batch search: run the validated Test 0 pipeline over a target list.

The per-star flow mirrors test0_toi7930.py exactly (same functions, same
period grid, same validation steps) so the Test 0 validation still applies:
per-sector clean + bin, BLS SNRs combined in quadrature on a shared period grid, narrow
per-sector BLS for depth/SNR, odd/even test on the best sector only, and a
phase-fold plot. Differences from Test 0: no expected values, per-star
try/except so one failure cannot kill the batch, and a validation verdict
plus rank score per star.

Verdicts (a candidate is not a discovery -- see README). Gates adopted
from TEST1_PLAN.md section 4, adapted to this pipeline (which combines
per-sector BLS SNR in quadrature on a shared grid, rather than
running a global BLS on the stitched multi-year light curve -- the
global BLS is what Test 0 rejected: ~50k frequencies and no phase
coherence across years):
  pass       ALL gates: combined SNR >= 7; depth 100-5,000 ppm;
             duration 0.5-6 h; signal (depth > 0, SNR > 5) in >= 2
             sectors; per-sector depths consistent (max/min <= 2.0);
             odd/even depths consistent (ratio <= 2.0, both > 0);
             no single sector's depth > 3x the median per-sector depth;
             NOT scattered-light suspect.
  watch      most of the above, but one leg is weak: only one sector
             SNR > 5 with >= 2 sectors positive but weaker, or depths
             consistent only within a factor 2-5, or the odd/even test
             could not be measured, or depth 5,000-10,000 ppm.
  suspect    scattered-light suspect: some sector's depth > 3x the
             median per-sector depth, or the only sectors with signal
             are sector 93+ (2025 and later -- the era of the Test 0
             scattered-light fake). Never a candidate, whatever the
             other gates say; needs a human to look at the raw light
             curve of the offending sector.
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

# Candidate gates (TEST1_PLAN.md section 4).
GATE_COMBINED_SNR_MIN = 7.0
GATE_DEPTH_PPM_MIN = 100.0
GATE_DEPTH_PPM_MAX = 5000.0
GATE_DURATION_H_MIN = 0.5
GATE_DURATION_H_MAX = 6.0
GATE_SECTORS_WITH_SIGNAL_MIN = 2
GATE_PER_SECTOR_SNR_MIN = 5.0
GATE_DEPTH_CONSISTENCY_MAX = 2.0
GATE_ODD_EVEN_RATIO_MAX = 2.0
GATE_SINGLE_SECTOR_DOMINANCE_MAX = 3.0
SCATTERED_LIGHT_SECTOR_MIN = 93  # 2025 and later

VERDICT_ORDER = {"pass": 0, "watch": 1, "suspect": 2, "likely_eb": 3, "noise": 4}


def classify(result):
    """Assign a validation verdict to a per-star result dict.

    Also sets result['flags'] (scattered-light indicators) and the
    diagnostic ratios used by the verdict, so the CSV carries the
    reasoning, not just the label.
    """
    best = result.get("best") or {}
    depth = best.get("depth_ppm")
    duration = best.get("duration_hours")
    combined_snr = result.get("coarse_combined_snr")
    per_sector = result.get("per_sector") or []
    scored = [r for r in per_sector if r.get("depth_ppm") is not None and r.get("snr") is not None]
    strong = [r for r in scored if r["depth_ppm"] > 0 and r["snr"] > GATE_PER_SECTOR_SNR_MIN]
    positive = [r for r in scored if r["depth_ppm"] > 0 and r["snr"] > 3]
    oe = result.get("odd_even") or {}
    odd = (oe.get("odd") or {}).get("depth_ppm")
    even = (oe.get("even") or {}).get("depth_ppm")
    oe_measured = (
        odd is not None and even is not None and odd > 0 and even > 0
    )
    oe_ratio = (max(odd, even) / min(odd, even)) if oe_measured else None
    oe_ok = oe_ratio is not None and oe_ratio <= GATE_ODD_EVEN_RATIO_MAX

    flags = []
    depths = sorted(r["depth_ppm"] for r in strong)
    median_depth = depths[len(depths) // 2] if depths else None
    depth_ratio = (depths[-1] / depths[0]) if len(depths) >= 2 and depths[0] > 0 else None
    max_vs_median = (
        (depths[-1] / median_depth)
        if median_depth and median_depth > 0 else None
    )
    if max_vs_median is not None and max_vs_median > GATE_SINGLE_SECTOR_DOMINANCE_MAX:
        flags.append("single_sector_dominant")
    signal_sectors = [r["sector"] for r in strong]
    if signal_sectors and all(s is not None and s >= SCATTERED_LIGHT_SECTOR_MIN for s in signal_sectors):
        flags.append("signal_2025plus_only")
    scattered_suspect = bool(flags)
    result["flags"] = flags
    result["per_sector_depth_ratio"] = depth_ratio
    result["odd_even_ratio"] = oe_ratio
    result["max_single_sector_vs_median_depth"] = max_vs_median
    result["scattered_light_suspect"] = scattered_suspect

    if depth is None or duration is None:
        return "noise", "no BLS fit"
    # A non-finite fit is not a signal of any kind -- it means the search
    # itself failed (e.g. a degenerate error column). Never let it reach
    # a pass/watch/likely_eb verdict on the strength of a NaN depth.
    for v in (depth, duration, combined_snr):
        if v is not None and not np.isfinite(v):
            return "noise", "non-finite BLS fit (invalid search result)"
    depth_consistent = depth_ratio is not None and depth_ratio <= GATE_DEPTH_CONSISTENCY_MAX
    depth_ok = GATE_DEPTH_PPM_MIN <= depth <= GATE_DEPTH_PPM_MAX
    duration_ok = GATE_DURATION_H_MIN <= duration <= GATE_DURATION_H_MAX
    snr_ok = combined_snr is not None and combined_snr >= GATE_COMBINED_SNR_MIN

    if scattered_suspect:
        return "suspect", "scattered-light suspect: " + ", ".join(flags)
    if depth > 10000.0:
        return "likely_eb", f"depth {depth:.0f} ppm too deep for a planet"
    if oe_measured and oe_ratio > 2.5:
        return "likely_eb", f"odd/even depths inconsistent (ratio {oe_ratio:.2f})"
    if depth > 5000.0 and not oe_ok:
        return "likely_eb", f"depth {depth:.0f} ppm with unconfirmed odd/even"
    if (
        len(strong) >= GATE_SECTORS_WITH_SIGNAL_MIN
        and depth_consistent
        and oe_ok
        and depth_ok
        and duration_ok
        and snr_ok
    ):
        return "pass", "all candidate gates pass"
    if len(strong) >= 2 and depth_ratio is not None and depth_ratio < 5.0 and depth_ok and duration_ok:
        return "watch", "multi-sector signal but depths or odd/even only loosely consistent"
    if len(strong) == 1 and len(positive) >= 2 and depth_ok and duration_ok:
        return "watch", "one strong sector, weaker signal in another sector"
    if depth_ok and duration_ok and snr_ok and len(strong) >= 2 and not depth_consistent:
        return "watch", f"multi-sector signal but depths inconsistent (ratio {depth_ratio:.2f})"
    if 5000.0 < depth <= 10000.0 and len(strong) >= 2 and oe_ok and duration_ok:
        return "watch", f"depth {depth:.0f} ppm above the 5,000 ppm candidate range"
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
        # Flatten and bin each sector separately (mirrors Test 0). A
        # sector that cannot be cleaned (e.g. nearly all-NaN QLP data)
        # is skipped, not allowed to fail the whole star.
        flat_by_sector = {}
        binned_by_sector = {}
        skipped_sectors = []
        for lc in collection:
            sector = lc.meta.get("SECTOR")
            try:
                flat = clean_and_flatten(lc)
                binned = bin_for_search(flat, bin_minutes=10.0)
            except Exception as exc:  # noqa: BLE001 - skip the bad sector
                print(f"  sector {sector}: clean/flatten failed ({exc}); skipping sector")
                skipped_sectors.append(sector)
                continue
            flat_by_sector[sector] = flat
            binned_by_sector[sector] = binned
        if skipped_sectors:
            result["skipped_sectors"] = skipped_sectors
        if not binned_by_sector:
            raise RuntimeError("no sector could be cleaned/flattened")
        sectors = sorted(binned_by_sector)
        result["sectors"] = sectors  # only the sectors actually searched
        grid, combined, _per_sector = combined_bls_power(
            [binned_by_sector[s] for s in sectors], PERIOD_GRID
        )
        coarse_idx = int(np.argmax(combined))
        coarse_period = float(grid[coarse_idx])
        coarse_snr = float(combined[coarse_idx])
        if not (np.isfinite(coarse_period) and np.isfinite(coarse_snr)):
            raise RuntimeError("no finite combined BLS power")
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
        if not all(np.isfinite(v) for v in (
            best["period_days"], best["depth_ppm"],
            best["duration_hours"], best["snr"],
        )):
            raise RuntimeError("non-finite narrow BLS fit")
        sector_period = best["period_days"]
        sector_t0 = best["t0"]
        scored_periods = [
            r for r in per_sector
            if r.get("snr") is not None and r.get("period_days") is not None
            and np.isfinite(r["snr"]) and np.isfinite(r["period_days"])
        ]
        if not scored_periods:
            raise RuntimeError("no sector with a finite period measurement")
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
                "odd_even_ratio": r.get("odd_even_ratio"),
                "per_sector_depth_ratio": r.get("per_sector_depth_ratio"),
                "max_single_sector_vs_median_depth": r.get("max_single_sector_vs_median_depth"),
                "flags": ";".join(r.get("flags") or []),
                "scattered_light_suspect": r.get("scattered_light_suspect"),
                "status": r.get("status", ""),
                "error": r.get("error", ""),
                "elapsed_s": r.get("elapsed_s"),
            }
        )
    return rows
