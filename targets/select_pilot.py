"""Select the Test 1 pilot target list: ~100 bright TESS stars with light
curves in 2+ sectors, excluding anything already in the TOI catalog.

Selection criteria (also documented in targets/README.md):
  - TESS magnitude 9.5 <= Tmag <= 12.0
  - >= 2 TESS sectors with downloadable light curves, with the sectors
    spanning >= 14 sector numbers (i.e. observed in at least two different
    TESS cycles / years -- the multi-epoch requirement)
  - TIC not in the TOI catalog (any disposition), current as of the run date
  - Sky spread: sampled from 16 patches across both hemispheres

Eclipsing binaries: no dedicated EB catalog was easily reachable (the
Villanova TESS EB page returned no usable catalog file; the Vizier copy of
the Prsa et al. 2022 catalog was not found under its expected identifier).
TOI-table dispositions already flag many vetted EBs, and every star with a
TOI entry is excluded here regardless of disposition. Remaining EB risk is
handled at validation time (depth > 10,000 ppm or inconsistent odd/even
depths -> flagged likely-EB). A dedicated EB-catalog cross-match is a
future improvement, noted in targets/README.md.

Run on the Mini:  python3 targets/select_pilot.py
Writes targets/pilot_100.csv and targets/selection_log.json.
"""

import csv
import json
import random
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
from astropy.coordinates import SkyCoord
from astropy.table import Table, vstack
from astroquery.mast import Catalogs
from lightkurve import search_lightcurve

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from planet_hunt.fetch import select_per_sector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGETS_DIR = PROJECT_ROOT / "targets"
TOI_URL = "https://exofop.ipac.caltech.edu/tess/download_toi.php?output=csv"

# 16 sky patches: RA every 90 deg x Dec -60/-20/+20/+60.
PATCHES = [(ra, dec) for ra in (0, 90, 180, 270) for dec in (-60, -20, 20, 60)]
PATCH_RADIUS_DEG = 2.0
TMAG_MIN, TMAG_MAX = 9.5, 12.0
POOL_SAMPLE = 300
PILOT_SIZE = 100
MIN_SECTORS = 2
MIN_SECTOR_SPAN = 14
RANDOM_SEED = 42


def fetch_toi_tics(path):
    """Download the ExoFOP TOI table and return the set of TIC ids."""
    print(f"Downloading TOI table from ExoFOP ...", flush=True)
    urllib.request.urlretrieve(TOI_URL, path)
    tics = set()
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            try:
                tics.add(int(row["TIC ID"]))
            except (KeyError, ValueError, TypeError):
                continue
    print(f"TOI table: {len(tics)} unique TICs", flush=True)
    return tics


def query_tic_pool():
    """Query the TIC in each sky patch; return a deduped Table."""
    import astropy.units as u

    tables = []
    for ra, dec in PATCHES:
        coord = SkyCoord(ra, dec, unit="deg")
        try:
            tab = Catalogs.query_criteria(
                catalog="Tic",
                coordinates=coord,
                radius=PATCH_RADIUS_DEG * u.deg,
                Tmag=[TMAG_MIN, TMAG_MAX],
            )
        except Exception as exc:  # noqa: BLE001 - fall back to unfiltered
            print(f"  patch RA={ra} Dec={dec}: Tmag-filtered query failed ({exc}); retrying unfiltered", flush=True)
            tab = Catalogs.query_criteria(
                catalog="Tic",
                coordinates=coord,
                radius=PATCH_RADIUS_DEG * u.deg,
            )
            tab = tab[(tab["Tmag"] >= TMAG_MIN) & (tab["Tmag"] <= TMAG_MAX)]
        print(f"  patch RA={ra} Dec={dec}: {len(tab)} stars", flush=True)
        tables.append(tab)
    pool = vstack(tables)
    pool = pool[np.argsort(pool["ID"])]
    # Dedupe by TIC id (patches do not overlap, but be safe).
    _, first_idx = np.unique(pool["ID"], return_index=True)
    pool = pool[np.sort(first_idx)]
    print(f"Pool: {len(pool)} unique stars", flush=True)
    return pool


def sectors_for(tic):
    """Sectors with downloadable TESS light curves for a TIC, via MAST.

    Returns a sorted list of sector numbers (possibly empty).
    """
    result = search_lightcurve(f"TIC {tic}", mission="TESS")
    if len(result) == 0:
        return []
    picks = select_per_sector(result)
    return sorted(s for s, _ in picks)


def main():
    TARGETS_DIR.mkdir(parents=True, exist_ok=True)
    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)

    toi_path = TARGETS_DIR / f"toi-{date.today().isoformat()}.csv"
    toi_tics = fetch_toi_tics(toi_path)

    pool = query_tic_pool()
    pool_tics = [int(t) for t in pool["ID"]]
    pool_tmag = {int(row["ID"]): float(row["Tmag"]) for row in pool}
    pool_ra = {int(row["ID"]): float(row["ra"]) for row in pool}
    pool_dec = {int(row["ID"]): float(row["dec"]) for row in pool}
    # Exclude TOI stars from the pool before sampling.
    candidates = [t for t in pool_tics if t not in toi_tics]
    print(f"Pool after TOI exclusion: {len(candidates)} stars", flush=True)
    sample = random.sample(candidates, min(POOL_SAMPLE, len(candidates)))
    print(f"Sampled {len(sample)} stars for sector verification", flush=True)

    verified = []
    n_no_data = 0
    n_too_few_sectors = 0
    n_span_too_small = 0
    for i, tic in enumerate(sample, start=1):
        try:
            sectors = sectors_for(tic)
        except Exception as exc:  # noqa: BLE001 - log and move on
            print(f"  [{i}/{len(sample)}] TIC {tic}: search failed ({exc})", flush=True)
            n_no_data += 1
            continue
        if len(sectors) < MIN_SECTORS:
            n_no_data += 1
            continue
        span = max(sectors) - min(sectors)
        if span < MIN_SECTOR_SPAN:
            n_span_too_small += 1
            continue
        verified.append(
            {
                "tic": tic,
                "tmag": pool_tmag[tic],
                "ra": pool_ra[tic],
                "dec": pool_dec[tic],
                "sectors": ";".join(str(s) for s in sectors),
                "n_sectors": len(sectors),
                "sector_span": span,
                "note": "pilot",
            }
        )
        print(
            f"  [{i}/{len(sample)}] TIC {tic}: OK sectors={sectors} "
            f"(verified {len(verified)}/{PILOT_SIZE})",
            flush=True,
        )
        if len(verified) >= PILOT_SIZE:
            break

    out_path = TARGETS_DIR / "pilot_100.csv"
    with open(out_path, "w", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["tic", "tmag", "ra", "dec", "sectors", "n_sectors", "sector_span", "note"],
        )
        writer.writeheader()
        writer.writerows(verified)

    log = {
        "date": date.today().isoformat(),
        "toi_csv": str(toi_path.name),
        "toi_tics": len(toi_tics),
        "patches": PATCHES,
        "patch_radius_deg": PATCH_RADIUS_DEG,
        "tmag_range": [TMAG_MIN, TMAG_MAX],
        "pool_size": len(pool),
        "pool_after_toi_exclusion": len(candidates),
        "sampled": len(sample),
        "verified": len(verified),
        "rejected_no_data_or_too_few_sectors": n_no_data,
        "rejected_sector_span_too_small": n_span_too_small,
        "random_seed": RANDOM_SEED,
        "output": str(out_path.name),
    }
    (TARGETS_DIR / "selection_log.json").write_text(json.dumps(log, indent=2))
    print(f"Wrote {out_path} ({len(verified)} stars)", flush=True)
    print(json.dumps(log, indent=2), flush=True)
    return 0 if len(verified) >= PILOT_SIZE else 1


if __name__ == "__main__":
    raise SystemExit(main())
