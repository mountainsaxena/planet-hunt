"""Select the Test 2 target list: ~500 DWARF-ONLY bright TESS stars with
light curves in 2+ sectors spanning >= 14 sector numbers (multi-epoch),
excluding anything already searched or already known to host a planet.

Dwarf cuts (see planet_hunt/stellar.py, enforced server-side in the TIC
query AND in Python on every row): Teff 4000-7000 K, log g >= 4.0,
R <= 1.5 R_sun. Exclusions: TOI catalog (fresh ExoFOP download),
confirmed planets (NASA Exoplanet Archive ps table, distinct tic_id),
and the 100 Test 1 pilot stars (targets/pilot_100.csv).

Run on the Mini:  python3 targets/select_test2.py [--fresh] [--limit N]
  --limit N  smoke-test mode: stop after N verified stars
  --fresh    ignore any existing selection checkpoint and start over
Writes targets/test2_500.csv (+ _a/_b/_c thirds for the 3 batch workers), targets/selection2_log.json.
Checkpointed in targets/selection2_checkpoint.json (resume-safe).
"""

import csv
import io
import json
import random
import urllib.parse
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

from planet_hunt.fetch import mast_timeout, select_per_sector
from planet_hunt.stellar import DWARF_LOGG_MIN, DWARF_RAD_RSUN_MAX, DWARF_TEFF_K, is_dwarf

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGETS_DIR = PROJECT_ROOT / "targets"
TOI_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
TOI_CSV_URL = "https://exofop.ipac.caltech.edu/tess/download_toi.php?output=csv"

PATCHES = [(ra, dec) for ra in (0, 90, 180, 270) for dec in (-60, -20, 20, 60)]
PATCH_RADIUS_DEG = 2.0
TMAG_MIN, TMAG_MAX = 9.5, 12.0
POOL_SAMPLE = 900
TARGET_N = 500
MIN_SECTORS = 2
MIN_SECTOR_SPAN = 14
RANDOM_SEED = 44

CHECKPOINT_PATH = TARGETS_DIR / "selection2_checkpoint.json"


def fetch_toi_tics(path):
    print("Downloading TOI table from ExoFOP ...", flush=True)
    urllib.request.urlretrieve(TOI_CSV_URL, path)
    tics = set()
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                tics.add(int(row["TIC ID"]))
            except (KeyError, ValueError, TypeError):
                continue
    print(f"TOI table: {len(tics)} unique TICs", flush=True)
    return tics


def fetch_confirmed_tics():
    """All TICs with a confirmed planet in the NASA Exoplanet Archive."""
    print("Querying NASA Exoplanet Archive for confirmed-planet TICs ...", flush=True)
    body = urllib.parse.urlencode(
        {"request": "doQuery", "lang": "ADQL", "format": "csv",
         "query": "SELECT DISTINCT tic_id FROM ps WHERE tic_id IS NOT NULL"}
    ).encode()
    req = urllib.request.Request(TOI_URL, data=body)
    with urllib.request.urlopen(req, timeout=180) as resp:
        text = resp.read().decode("utf-8", "replace")
    tics = set()
    for row in csv.DictReader(io.StringIO(text)):
        # NEA stores tic_id as e.g. "TIC 158923465" (with prefix), not a bare number.
        raw = (row.get("tic_id") or "").strip().upper()
        if raw.startswith("TIC"):
            raw = raw[3:].strip()
        try:
            tics.add(int(float(raw)))
        except (TypeError, ValueError):
            continue
    print(f"Confirmed planets: {len(tics)} unique TICs", flush=True)
    return tics


def query_dwarf_pool():
    """Query the TIC in each sky patch with the dwarf cuts applied."""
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
                Teff=[DWARF_TEFF_K[0], DWARF_TEFF_K[1]],
                logg=[DWARF_LOGG_MIN, 5.5],
                rad=[0.0, DWARF_RAD_RSUN_MAX],
            )
        except Exception as exc:  # noqa: BLE001 - fall back, filter in Python
            print(f"  patch RA={ra} Dec={dec}: filtered query failed ({exc}); retrying unfiltered", flush=True)
            tab = Catalogs.query_criteria(
                catalog="Tic", coordinates=coord, radius=PATCH_RADIUS_DEG * u.deg,
                Tmag=[TMAG_MIN, TMAG_MAX],
            )
        print(f"  patch RA={ra} Dec={dec}: {len(tab)} stars", flush=True)
        tables.append(tab)
    pool = vstack(tables)
    pool = pool[np.argsort(pool["ID"]) ]
    _, first_idx = np.unique(pool["ID"], return_index=True)
    pool = pool[np.sort(first_idx)]
    print(f"Pool: {len(pool)} unique stars", flush=True)
    return pool


def sectors_for(tic):
    """Sectors with downloadable TESS light curves for a TIC, via MAST."""
    with mast_timeout(120):
        result = search_lightcurve(f"TIC {tic}", mission="TESS")
    if len(result) == 0:
        return []
    picks = select_per_sector(result)
    return sorted(s for s, _ in picks)


def write_checkpoint(sample, verified, attempted_index, counters):
    data = {}
    if CHECKPOINT_PATH.exists():
        try:
            data = json.loads(CHECKPOINT_PATH.read_text())
        except Exception:
            data = {}
    data.update({
        "sample": sample,
        "verified": verified,
        "attempted_index": attempted_index,
        "counters": counters,
    })
    CHECKPOINT_PATH.write_text(json.dumps(data, indent=2))


def main():
    import argparse

    ap = argparse.ArgumentParser(description="Select the Test 2 target list")
    ap.add_argument("--fresh", action="store_true", help="ignore existing checkpoint and start over")
    ap.add_argument("--limit", type=int, default=None, help="smoke-test mode: stop after N verified stars")
    args = ap.parse_args()

    TARGETS_DIR.mkdir(parents=True, exist_ok=True)
    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)
    target_n = args.limit if args.limit else TARGET_N

    counters = {"n_no_data": 0, "n_too_few_sectors": 0, "n_span_too_small": 0}
    log_fields = {}
    if CHECKPOINT_PATH.exists() and not args.fresh:
        cp = json.loads(CHECKPOINT_PATH.read_text())
        sample = cp["sample"]
        verified = cp["verified"]
        start_i = cp["attempted_index"] + 1
        counters = cp["counters"]
        log_fields = cp.get("log_fields", {})
        print(f"Resuming from checkpoint: {len(verified)} verified, next star is #{start_i} of {len(sample)}", flush=True)
    else:
        toi_path = TARGETS_DIR / f"toi-{date.today().isoformat()}.csv"
        toi_tics = fetch_toi_tics(toi_path)
        confirmed_tics = fetch_confirmed_tics()
        with open(TARGETS_DIR / "pilot_100.csv", newline="") as fh:
            pilot_tics = {int(r["tic"]) for r in csv.DictReader(fh)}
        print(f"Pilot stars to exclude: {len(pilot_tics)}", flush=True)

        pool = query_dwarf_pool()
        pool_tics = [int(t) for t in pool["ID"]]
        pool_rows = {}
        for row in pool:
            tic = int(row["ID"])
            pool_rows[tic] = {
                "tmag": float(row["Tmag"]),
                "ra": float(row["ra"]),
                "dec": float(row["dec"]),
                "teff_k": float(row["Teff"]) if np.isfinite(row["Teff"]) else None,
                "logg": float(row["logg"]) if np.isfinite(row["logg"]) else None,
                "rad_rsun": float(row["rad"]) if np.isfinite(row["rad"]) else None,
            }
        # Python-side re-check of the dwarf cuts (defense in depth: the
        # server-side filters are re-applied here so the list is
        # reproducible from the code alone).
        n_not_dwarf = sum(1 for t in pool_tics if not is_dwarf(pool_rows[t]["teff_k"], pool_rows[t]["logg"], pool_rows[t]["rad_rsun"]))
        print(f"Python-side dwarf re-check: {n_not_dwarf} pool stars fail is_dwarf (excluded)", flush=True)
        candidates = [
            t for t in pool_tics
            if is_dwarf(pool_rows[t]["teff_k"], pool_rows[t]["logg"], pool_rows[t]["rad_rsun"])
            and t not in toi_tics
            and t not in confirmed_tics
            and t not in pilot_tics
        ]
        print(f"Pool after dwarf + TOI + confirmed + pilot exclusions: {len(candidates)} stars", flush=True)
        sample = random.sample(candidates, min(POOL_SAMPLE, len(candidates)))
        print(f"Sampled {len(sample)} stars for sector verification", flush=True)
        verified = []
        start_i = 1
        log_fields = {
            "toi_csv": str(toi_path.name),
            "toi_tics": len(toi_tics),
            "confirmed_tics": len(confirmed_tics),
            "pilot_tics": len(pilot_tics),
            "pool_size": len(pool),
            "pool_after_exclusions": len(candidates),
            "sampled": len(sample),
            "dwarf_cuts": {
                "teff_k": list(DWARF_TEFF_K),
                "logg_min": DWARF_LOGG_MIN,
                "rad_rsun_max": DWARF_RAD_RSUN_MAX,
            },
            "tmag_range": [TMAG_MIN, TMAG_MAX],
            "random_seed": RANDOM_SEED,
        }
        write_checkpoint(sample, verified, 0, counters)
        cp = json.loads(CHECKPOINT_PATH.read_text())
        cp["log_fields"] = log_fields
        cp["pool_rows"] = {str(k): v for k, v in pool_rows.items()}
        CHECKPOINT_PATH.write_text(json.dumps(cp, indent=2))

    cp = json.loads(CHECKPOINT_PATH.read_text())
    pool_rows = {int(k): v for k, v in cp.get("pool_rows", {}).items()}

    for i in range(start_i, len(sample) + 1):
        tic = sample[i - 1]
        try:
            sectors = sectors_for(tic)
        except Exception as exc:  # noqa: BLE001 - log and move on
            print(f"  [{i}/{len(sample)}] TIC {tic}: search failed ({exc})", flush=True)
            counters["n_no_data"] += 1
            write_checkpoint(sample, verified, i, counters)
            continue
        if len(sectors) < MIN_SECTORS:
            counters["n_too_few_sectors"] += 1
            write_checkpoint(sample, verified, i, counters)
            continue
        span = max(sectors) - min(sectors)
        if span < MIN_SECTOR_SPAN:
            counters["n_span_too_small"] += 1
            write_checkpoint(sample, verified, i, counters)
            continue
        row = pool_rows.get(tic, {})
        verified.append({
            "tic": tic,
            "tmag": row.get("tmag"),
            "ra": row.get("ra"),
            "dec": row.get("dec"),
            "teff_k": row.get("teff_k"),
            "logg": row.get("logg"),
            "rad_rsun": row.get("rad_rsun"),
            "sectors": ";".join(str(s) for s in sectors),
            "n_sectors": len(sectors),
            "sector_span": span,
            "note": "test2",
        })
        print(f"  [{i}/{len(sample)}] TIC {tic}: OK sectors={sectors} (verified {len(verified)}/{target_n})", flush=True)
        write_checkpoint(sample, verified, i, counters)
        if len(verified) >= target_n:
            break

    out_path = TARGETS_DIR / ("test2_smoke.csv" if args.limit else "test2_500.csv")
    with open(out_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["tic", "tmag", "ra", "dec", "teff_k", "logg", "rad_rsun", "sectors", "n_sectors", "sector_span", "note"])
        writer.writeheader()
        writer.writerows(verified)
    if not args.limit and len(verified) >= TARGET_N:
        n = len(verified)
        thirds = [verified[: n // 3], verified[n // 3 : 2 * n // 3], verified[2 * n // 3 :]]
        for suffix, chunk in zip(("a", "b", "c"), thirds):
            p = TARGETS_DIR / f"test2_500_{suffix}.csv"
            with open(p, "w", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=["tic", "tmag", "ra", "dec", "teff_k", "logg", "rad_rsun", "sectors", "n_sectors", "sector_span", "note"])
                writer.writeheader()
                writer.writerows(chunk)
            print(f"Wrote {p} ({len(chunk)} stars)", flush=True)
    log = {
        "date": date.today().isoformat(),
        **log_fields,
        "verified": len(verified),
        "rejected_no_data_or_search_failed": counters["n_no_data"],
        "rejected_too_few_sectors": counters["n_too_few_sectors"],
        "rejected_sector_span_too_small": counters["n_span_too_small"],
        "output": str(out_path.name),
    }
    (TARGETS_DIR / ("selection2_smoke_log.json" if args.limit else "selection2_log.json")).write_text(json.dumps(log, indent=2))
    print(f"Wrote {out_path} ({len(verified)} stars)", flush=True)
    print(json.dumps(log, indent=2), flush=True)
    return 0 if len(verified) >= target_n else 1


if __name__ == "__main__":
    raise SystemExit(main())
