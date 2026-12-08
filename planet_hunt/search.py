"""Flatten a light curve and run a Box Least Squares (BLS) transit search."""

import numpy as np
from astropy.timeseries import BoxLeastSquares


def clean_and_flatten(lc, window_length=401, sigma=5.0):
    """Remove NaNs/outliers and flatten stellar variability.

    ``window_length`` is in cadences (401 x 2-min cadence is ~13 h), long
    compared with a ~2 h transit, so the transit survives flattening.
    Returns a flattened LightCurve with flux ~1 outside transits.
    """
    lc = lc.remove_nans().remove_outliers(sigma=sigma)
    return lc.flatten(window_length=window_length)


def bin_for_search(flat_lc, bin_minutes=10.0):
    """Bin to ~10 min cadence to speed up the BLS grid.

    A 2 h transit is still ~12 bins wide, so almost no signal is lost.
    """
    import astropy.units as u

    return flat_lc.bin(time_bin_size=bin_minutes * u.min)


def run_bls(lc, period_min=0.5, period_max=10.0,
            durations=(0.03, 0.05, 0.08, 0.12, 0.2)):
    """Run BLS over a period grid. Returns the astropy BLS results object.

    ``durations`` are trial transit durations in days. With
    objective='snr', ``results.power`` is a signal-to-noise ratio.
    """
    time = lc.time.value
    flux = lc.flux.value
    flux_err = lc.flux_err.value if lc.flux_err is not None else None
    bls = BoxLeastSquares(time, flux, dy=flux_err)
    return bls.autopower(
        duration=durations,
        period_min=period_min,
        period_max=period_max,
        objective="snr",
    )


def best_result(results):
    """Return a dict for the highest-SNR BLS peak."""
    i = int(np.argmax(results.power))
    return {
        "period_days": float(results.period[i].value),
        "depth": float(results.depth[i].value),  # fractional depth
        "depth_ppm": float(results.depth[i].value) * 1e6,
        "duration_days": float(results.duration[i].value),
        "duration_hours": float(results.duration[i].value) * 24.0,
        "snr": float(results.power[i]),
        "t0": float(results.transit_time[i].value),
    }
