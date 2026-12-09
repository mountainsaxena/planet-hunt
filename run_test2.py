"""Test 2: run the validated transit pipeline over the dwarf-only target list.

Usage (on the Mini):
    python run_test2.py --targets targets/test2_500_a.csv --out runs/test2-a [--limit N] [--resume]

  --limit N   smoke-test mode: only the first N targets
  --resume    skip TICs already present in runs/test1/candidates.json

Writes <out>/candidates.json incrementally after every star (so a
crash or kill loses nothing), <out>/candidates.csv at the end,
phase-fold plots for the top 10 ranked candidates in <out>/plots/,
and a run summary in <out>/<outname>_summary.json. Progress is printed
with per-star timings; run it under nohup for the full pilot.
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from planet_hunt.batch import make_fold_plot, rank_key, results_table, run_star
from planet_hunt.stellar import is_dwarf

RUN_DIR = PROJECT_ROOT / "runs" / "test2"  # default; overridden by --out
N_PLOTS = 10


def load_targets(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def load_existing(path):
    if path.exists():
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            return []
    return []


def save_json_atomic(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--targets", default=str(PROJECT_ROOT / "targets" / "pilot_100.csv"))
    parser.add_argument("--out", default=str(RUN_DIR))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "candidates.json"
    targets = load_targets(args.targets)
    if args.limit:
        targets = targets[: args.limit]
    done = {}
    results = []
    if args.resume:
        results = load_existing(json_path)
        done = {r["tic"] for r in results}
        print(f"Resuming: {len(results)} stars already done", flush=True)
    print(f"Test 1: {len(targets)} targets, {len(done)} already done", flush=True)

    started = time.time()
    for i, row in enumerate(targets, start=1):
        tic = int(row["tic"])
        tmag = float(row["tmag"])
        if tic in done:
            continue
        # Dwarf-only enforcement at run time (the list was built dwarf-only,
        # but the filter is re-checked here so a bad row can never be searched).
        if not is_dwarf(row.get("teff_k"), row.get("logg"), row.get("rad_rsun")):
            print(f"[{i}/{len(targets)}] TIC {tic}: SKIPPED (not a dwarf by Teff/logg/rad)", flush=True)
            results.append({"tic": tic, "tmag": tmag, "status": "skipped_not_dwarf",
                            "verdict": "skipped", "target_sectors": row.get("sectors", ""),
                            "teff_k": row.get("teff_k"), "logg": row.get("logg"),
                            "rad_rsun": row.get("rad_rsun"), "elapsed_s": 0.0})
            save_json_atomic(json_path, results)
            continue
        print(f"[{i}/{len(targets)}] TIC {tic} (Tmag {tmag}) ...", flush=True)
        result = run_star(tic, tmag, PROJECT_ROOT)
        result["target_sectors"] = row.get("sectors", "")
        results.append(result)
        save_json_atomic(json_path, results)
        elapsed = time.time() - started
        print(
            f"  -> {result.get('status')} verdict={result.get('verdict', '-')} "
            f"P={((result.get('best') or {}).get('period_days') or 0):.4f} d "
            f"depth={((result.get('best') or {}).get('depth_ppm') or 0):.0f} ppm "
            f"combined_SNR={result.get('coarse_combined_snr') or 0:.1f} "
            f"({result.get('elapsed_s', 0):.0f}s; total {elapsed / 60:.1f} min)",
            flush=True,
        )

    ranked = sorted(results, key=rank_key)
    rows = results_table(results)
    csv_path = out_dir / "candidates.csv"
    _fn = []
    for _r in rows:
        for _k in _r.keys():
            if _k not in _fn:
                _fn.append(_k)
    fieldnames = _fn if rows else [
        "rank", "tic", "tmag", "verdict", "verdict_reason", "period_days",
        "depth_ppm", "duration_hours", "coarse_combined_snr", "best_sector",
        "n_sectors", "sectors", "per_sector_snr", "per_sector_depth_ppm",
        "odd_depth_ppm", "even_depth_ppm", "status", "error", "elapsed_s",
    ]
    with open(csv_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Phase-fold plots for the top N ranked candidates that have a fit.
    plots_dir = out_dir / "plots"
    plots_dir.mkdir(exist_ok=True)
    plots = []
    for r in ranked:
        if len(plots) >= N_PLOTS:
            break
        if r.get("status") != "ok" or not r.get("best"):
            continue
        try:
            out_path = plots_dir / f"tic_{r['tic']}_fold.png"
            make_fold_plot(r["tic"], r, out_path, PROJECT_ROOT)
            plots.append(str(out_path))
            print(f"Plot: {out_path}", flush=True)
        except Exception as exc:  # noqa: BLE001 - a failed plot must not fail the run
            print(f"Plot failed for TIC {r['tic']}: {exc}", flush=True)

    verdict_counts = {}
    for r in results:
        verdict_counts[r.get("verdict", r.get("status", "unknown"))] = (
            verdict_counts.get(r.get("verdict", r.get("status", "unknown")), 0) + 1
        )
    summary = {
        "n_targets": len(targets),
        "n_searched": len(results),
        "n_ok": sum(1 for r in results if r.get("status") == "ok"),
        "verdict_counts": verdict_counts,
        "total_elapsed_min": (time.time() - started) / 60.0,
        "top_10_tics": [r["tic"] for r in ranked[:10]],
        "plots": plots,
        "candidates_csv": str(csv_path),
    }
    (out_dir / f"{out_dir.name}_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)
    print(f"TEST 2 DONE ({out_dir.name})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
