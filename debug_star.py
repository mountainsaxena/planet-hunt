"""Debug (offline): reproduce the 'output array is read-only' failure for
TIC 123292647 by reading the cached FITS files directly -- no MAST search.
"""
import sys
import traceback
from pathlib import Path

import lightkurve as lk

sys.path.insert(0, "/Users/sonamsaxena/ml/planet-hunt")

from planet_hunt.search import bin_for_search, clean_and_flatten

DATA = Path("/Users/sonamsaxena/ml/planet-hunt/data/mastDownload")
files = sorted(DATA.rglob("*123292647*_lc.fits")) + sorted(
    DATA.rglob("*123292647*_llc.fits")
)
print(f"found {len(files)} cached files", flush=True)
for path in files:
    try:
        lc = lk.read(path)
    except Exception:
        print(f"{path.name}: lk.read FAILED", flush=True)
        traceback.print_exc()
        continue
    sector = lc.meta.get("SECTOR")
    flux = lc.flux.value
    print(
        f"{path.name}: sector {sector} n={len(lc)} "
        f"flux writable={flux.flags.writeable} "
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
