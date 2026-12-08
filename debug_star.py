"""Debug: reproduce the 'output array is read-only' failure for TIC 123292647
step by step, per sector, using the cached light curves (no re-download).
"""
import sys
import traceback

sys.path.insert(0, "/Users/sonamsaxena/ml/planet-hunt")

from planet_hunt.fetch import fetch_lightcurves
from planet_hunt.search import bin_for_search, clean_and_flatten

collection, stitched = fetch_lightcurves(
    123292647, cache_dir="/Users/sonamsaxena/ml/planet-hunt/data"
)
for lc in collection:
    sector = lc.meta.get("SECTOR")
    flux = lc.flux.value
    print(
        f"sector {sector}: n={len(lc)} flux writable={flux.flags.writeable} "
        f"time writable={lc.time.value.flags.writeable}",
        flush=True,
    )
    try:
        flat = clean_and_flatten(lc)
        print(f"  flatten ok n={len(flat)}", flush=True)
    except Exception:
        print(f"  flatten FAILED sector {sector}:", flush=True)
        traceback.print_exc()
        continue
    try:
        binned = bin_for_search(flat, bin_minutes=10.0)
        print(f"  bin ok n={len(binned)}", flush=True)
    except Exception:
        print(f"  bin FAILED sector {sector}:", flush=True)
        traceback.print_exc()
print("done")
