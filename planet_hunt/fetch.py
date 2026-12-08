"""Download and cache TESS light curves for a TIC from MAST via lightkurve.

All downloads are public data from the Mikulski Archive for Space Telescopes
(MAST). Files are cached under ``data/`` so repeat runs do not re-download.
"""

from lightkurve import search_lightcurve


def search_tic(tic, mission="TESS", author="SPOC"):
    """Search MAST for light curves of a TIC. Returns a lightkurve SearchResult."""
    result = search_lightcurve(f"TIC {tic}", mission=mission, author=author)
    if len(result) == 0:
        # Fall back to any pipeline (e.g. QLP) if SPOC has nothing.
        result = search_lightcurve(f"TIC {tic}", mission=mission)
    return result


def fetch_lightcurves(tic, cache_dir="data", mission="TESS", author="SPOC"):
    """Download all sectors for a TIC and return (collection, stitched_lc).

    The stitched light curve is the per-sector light curves concatenated in
    time order, using the PDCSAP flux column (systematics-corrected by the
    SPOC pipeline). The raw per-sector files are cached under ``cache_dir``.
    """
    result = search_tic(tic, mission=mission, author=author)
    if len(result) == 0:
        raise RuntimeError(f"No TESS light curves found for TIC {tic}")
    print(f"Found {len(result)} light curve(s) for TIC {tic}:")
    print(result)
    collection = result.download_all(
        download_dir=cache_dir, flux_column="pdcsap_flux"
    )
    stitched = collection.stitch()
    return collection, stitched
