"""Parallel sector verification for Test 2 target selection.

Reuses the sample + pool rows from targets/selection2_checkpoint.json
(written by select_test2.py). Each worker verifies one interleaved slice
of the sample: for each TIC, find TESS sectors with downloadable light
curves (MAST search_lightcurve, 120 s cap) and keep stars with >= 2
sectors spanning >= 14 sector numbers (the multi-epoch rule).

Usage (on the Mini, one process per slice):
  python3 targets/verify_sectors.py --slice K --slices N
Writes targets/verified_part_K.json incrementally (atomic rewrite per star)
and a log to runs/verify_sectors_K.log. A merge step combines the parts.
"""
import argparse
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from planet_hunt.fetch import mast_timeout, select_per_sector
from lightkurve import search_lightcurve

TARGETS_DIR = PROJECT_ROOT / "targets"
MIN_SECTORS = 2
MIN_SECTOR_SPAN = 14


def sectors_for(tic):
    with mast_timeout(120):
        result = search_lightcurve(f"TIC {tic}", mission="TESS")
    if len(result) == 0:
        return []
    picks = select_per_sector(result)
    return sorted(s for s, _ in picks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", type=int, required=True)
    ap.add_argument("--slices", type=int, required=True)
    args = ap.parse_args()
    cp = json.loads((TARGETS_DIR / "selection2_checkpoint.json").read_text())
    sample = cp["sample"]
    pool_rows = {int(k): v for k, v in cp["pool_rows"].items()}
    mine = sample[args.slice :: args.slices]
    out_path = TARGETS_DIR / f"verified_part_{args.slice}.json"
    verified = []
    counters = {"n_no_data": 0, "n_too_few_sectors": 0, "n_span_too_small": 0}
    started = time.time()
    for j, tic in enumerate(mine, start=1):
        try:
            sectors = sectors_for(tic)
        except Exception as exc:  # noqa: BLE001
            print(f"  slice {args.slice} [{j}/{len(mine)}] TIC {tic}: search failed ({exc})", flush=True)
            counters["n_no_data"] += 1
            continue
        if len(sectors) < MIN_SECTORS:
            counters["n_too_few_sectors"] += 1
            continue
        span = max(sectors) - min(sectors)
        if span < MIN_SECTOR_SPAN:
            counters["n_span_too_small"] += 1
            continue
        row = pool_rows.get(tic, {})
        verified.append({
            "tic": tic, "tmag": row.get("tmag"), "ra": row.get("ra"), "dec": row.get("dec"),
            "teff_k": row.get("teff_k"), "logg": row.get("logg"), "rad_rsun": row.get("rad_rsun"),
            "sectors": ";".join(str(s) for s in sectors), "n_sectors": len(sectors),
            "sector_span": span, "note": "test2",
        })
        tmp = out_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(verified, indent=2))
        tmp.replace(out_path)
        print(f"  slice {args.slice} [{j}/{len(mine)}] TIC {tic}: OK sectors={sectors} (verified {len(verified)}, {time.time() - started:.0f}s elapsed)", flush=True)
    print(f"SLICE {args.slice} DONE: {len(verified)} verified of {len(mine)} attempted; counters={counters}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
