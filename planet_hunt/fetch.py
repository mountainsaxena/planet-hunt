"""Download and cache TESS light curves for a TIC from MAST via lightkurve.

All downloads are public data from the Mikulski Archive for Space Telescopes
(MAST). Files are cached under ``data/`` so repeat runs do not re-download.

One product is kept per sector, picking the best available pipeline:
SPOC 2-min light curves first, then TESS-SPOC (the SPOC pipeline run on
full-frame images), then QLP, then anything else. This matters because a
star can have SPOC coverage in one sector and only FFI-based coverage in
others -- for TIC 4206066 that is exactly how the 2018 (Sector 6), 2020
(Sector 32) and 2025 (Sector 98) observations are covered.
"""

import re
import signal
import threading
from contextlib import contextmanager

from lightkurve import LightCurveCollection, search_lightcurve


@contextmanager
def mast_timeout(seconds):
    """Hard timeout around a MAST call (SIGALRM, main thread only).

    astroquery's own timeout does not always fire -- a MAST search can
    hang for 20+ minutes (observed Dec 8, 2026, stalling target
    selection). The alarm guarantees the caller gets an exception
    instead of a hung batch. No-op off the main thread.
    """
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    def _handler(signum, frame):
        raise TimeoutError(f"MAST call timed out after {seconds}s")

    old = signal.signal(signal.SIGALRM, _handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)

# Preferred flux column per pipeline. QLP has no PDCSAP flux; its detrended
# column is KSPSAP.
FLUX_COLUMN = {
    "SPOC": "pdcsap_flux",
    "TESS-SPOC": "pdcsap_flux",
    "QLP": "kspsap_flux",
}

PIPELINE_PREFERENCE = ["SPOC", "TESS-SPOC", "QLP"]


def _pipeline_rank(author):
    try:
        return PIPELINE_PREFERENCE.index(author)
    except ValueError:
        return len(PIPELINE_PREFERENCE)


def _sector_of(mission):
    match = re.search(r"Sector\s+(\d+)", str(mission))
    return int(match.group(1)) if match else -1


def select_per_sector(result):
    """Pick one SearchResult row per sector, best pipeline first.

    Returns a list of (sector, row_index) sorted by sector.
    """
    table = result.table
    best = {}
    for i, row in enumerate(table):
        sector = _sector_of(row["mission"])
        rank = _pipeline_rank(str(row["author"]))
        if sector not in best or rank < best[sector][0]:
            best[sector] = (rank, i)
    return [(sector, best[sector][1]) for sector in sorted(best)]


def _download_one(result_row, cache_dir):
    """Download one single-row SearchResult with its pipeline flux column."""
    author = str(result_row.table[0]["author"])
    flux_column = FLUX_COLUMN.get(author)
    try:
        with mast_timeout(300):
            return result_row.download(download_dir=cache_dir, flux_column=flux_column)
    except Exception:
        # Fall back to lightkurve's default flux column choice.
        with mast_timeout(300):
            return result_row.download(download_dir=cache_dir)


def fetch_lightcurves(tic, cache_dir="data", mission="TESS"):
    """Download one light curve per sector for a TIC.

    Returns (collection, stitched_lc): the per-sector light curves in time
    order, and the same data concatenated. Fluxes are PDCSAP where the
    pipeline provides it, else the pipeline's detrended flux (KSPSAP for
    QLP). The raw per-sector files are cached under ``cache_dir``.
    """
    import time as _time
    last = None
    for attempt in range(3):
        try:
            with mast_timeout(300):
                result = search_lightcurve(f"TIC {tic}", mission=mission)
            break
        except Exception as exc:
            last = exc
            _time.sleep(10 * (2 ** attempt))
    else:
        raise last
    if len(result) == 0:
        raise RuntimeError(f"No TESS light curves found for TIC {tic}")
    picks = select_per_sector(result)
    print(f"Found {len(result)} light curve(s) for TIC {tic}; keeping one per sector:")
    for sector, idx in picks:
        row = result.table[idx]
        print(f"  sector {sector}: {row['author']} ({row['exptime']} s)")
    # A sector whose product cannot be downloaded or read (e.g. an exotic
    # HLSP product like TARS, seen for TIC 375058105 sector 61) must not
    # fail the whole star -- skip it and keep the readable sectors.
    lightcurves = []
    for sector, idx in picks:
        try:
            lightcurves.append(_download_one(result[idx], cache_dir))
        except Exception as exc:  # noqa: BLE001 - skip the unreadable sector
            print(f"  sector {sector}: download/read failed ({exc}); skipping sector")
    if not lightcurves:
        raise RuntimeError(f"No readable TESS light curves for TIC {tic}")
    collection = LightCurveCollection(lightcurves)
    stitched = collection.stitch()
    return collection, stitched
