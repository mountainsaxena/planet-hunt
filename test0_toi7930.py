"""Test 0: re-find TOI 7930 (TIC 4206066) in public TESS data.

This is the pipeline validation for the planet hunt: before searching
unsearched stars, prove the pipeline recovers a known planet.

Expected (Pavel Rabtsevich, Oct 2026; TESS listed it as TOI 7930 Nov 2026):
  period   ~3.18 days
  depth    ~0.05%  (~500 ppm)
  duration ~2 hours
  signal present in TESS data from 2018, 2020 and 2025.

Success criteria:
  - recovered period within ~1 minute of 3.18 d
  - recovered depth within a factor of ~2 of 500 ppm
  - signal present (positive depth, SNR > 5) in >= 2 sectors
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from planet_hunt.fetch import fetch_lightcurves
from planet_hunt.search import bin_for_search, best_result, clean_and_flatten, run_bls
from planet_hunt.validate import odd_even_depths, per_sector_depths, phase_fold_plot

TIC = 4206066
EXPECTED_PERIOD_D = 3.18
EXPECTED_DEPTH_PPM = 500.0
RUN_DIR = PROJECT_ROOT / "runs" / "test0"


def main():
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    print(f"=== Test 0: TOI 7930 / TIC {TIC} ===", flush=True)

    collection, stitched = fetch_lightcurves(TIC, cache_dir=str(PROJECT_ROOT / "data"))
    sectors = sorted({lc.meta.get("SECTOR") for lc in collection})
    print(f"Sectors: {sectors}  (n_points={len(stitched)})", flush=True)

    flat = clean_and_flatten(stitched)
    binned = bin_for_search(flat, bin_minutes=10.0)
    print(f"Flattened + binned to 10 min: {len(binned)} points", flush=True)

    results = run_bls(binned, period_min=0.5, period_max=10.0)
    best = best_result(results)
    print(
        "BLS best: "
        f"P={best['period_days']:.6f} d, depth={best['depth_ppm']:.0f} ppm, "
        f"duration={best['duration_hours']:.2f} h, SNR={best['snr']:.1f}, "
        f"t0={best['t0']:.4f}",
        flush=True,
    )

    # Validation: per-sector narrow BLS and the odd/even test.
    per_sector = per_sector_depths(
        collection, best["period_days"], best["duration_days"]
    )
    print("Per-sector narrow-BLS (depth ppm / SNR):", flush=True)
    for row in per_sector:
        print(f"  sector {row['sector']}: {row['depth_ppm']} / {row['snr']}", flush=True)

    odd_even = odd_even_depths(
        flat.time.value, flat.flux.value,
        best["period_days"], best["t0"], best["duration_days"],
    )
    print(
        f"Odd/even depths (ppm): odd={odd_even['odd']['depth_ppm']}, "
        f"even={odd_even['even']['depth_ppm']}",
        flush=True,
    )

    plot_path = phase_fold_plot(
        flat, best["period_days"], best["t0"], best["duration_days"],
        RUN_DIR / "toi7930_phase_fold.png",
        f"TOI 7930 (TIC {TIC}) — P={best['period_days']:.4f} d, "
        f"depth={best['depth_ppm']:.0f} ppm",
    )
    print(f"Plot: {plot_path}", flush=True)

    period_err_min = abs(best["period_days"] - EXPECTED_PERIOD_D) * 24 * 60
    depth_ratio = best["depth_ppm"] / EXPECTED_DEPTH_PPM
    n_sectors_positive = sum(
        1 for row in per_sector
        if row["depth_ppm"] is not None and row["depth_ppm"] > 0
        and row["snr"] is not None and row["snr"] > 5
    )
    checks = {
        "period_within_1min": bool(period_err_min < 1.0),
        "depth_within_factor_2": bool(0.5 <= depth_ratio <= 2.0),
        "signal_in_at_least_2_sectors": bool(n_sectors_positive >= 2),
    }
    summary = {
        "tic": TIC,
        "toi": "TOI 7930",
        "sectors": sectors,
        "best": best,
        "expected": {
            "period_days": EXPECTED_PERIOD_D,
            "depth_ppm": EXPECTED_DEPTH_PPM,
            "duration_hours": 2.0,
        },
        "period_error_minutes": period_err_min,
        "depth_ratio_vs_expected": depth_ratio,
        "per_sector": per_sector,
        "odd_even": odd_even,
        "checks": checks,
        "all_checks_passed": bool(all(checks.values())),
        "plot": str(plot_path),
    }
    (RUN_DIR / "test0_summary.json").write_text(json.dumps(summary, indent=2))
    print(
        f"Period error: {period_err_min:.2f} min; depth ratio: {depth_ratio:.2f}x; "
        f"sectors with signal: {n_sectors_positive}/{len(per_sector)}",
        flush=True,
    )
    print(f"Checks: {checks}", flush=True)
    print("TEST 0 " + ("PASSED" if summary["all_checks_passed"] else "FAILED"), flush=True)
    return 0 if summary["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
