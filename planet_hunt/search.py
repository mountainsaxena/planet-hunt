"""Flatten a light curve and run a Box Least Squares (BLS) transit search."""

import numpy as np
from astropy.timeseries import BoxLeastSquares


def clean_and_flatten(lc, window_length=401, sigma=5.0):
    """Remove NaNs/outliers and flatten stellar variability.

    ``window_length`` is in cadences (401 x 2-min cadence is ~13 h), long
    compared with a ~2 h transit, so the transit survives flattening.
    Returns a flattened LightCurve with flux ~1 outside transits.
    """
    lc = lc.remove_nans()
    # A sector whose usable data is nearly all NaN (QLP sector 10 of TIC
    # 380121738) is unusable for a transit search and must be skipped,
    # not allowed to crash the star. Also guards lightkurve's
    # remove_outliers, which fails with a scalar-mask error
    # ("Illegal type <class 'numpy.bool_'>") on a degenerate curve.
    if len(lc) < 50:
        raise ValueError(f"only {len(lc)} points after removing NaNs (need >= 50)")
    try:
        lc = lc.remove_outliers(sigma=sigma)
    except ValueError as exc:
        raise ValueError(f"remove_outliers failed on a degenerate light curve: {exc}")
    if len(lc) < 50:
        raise ValueError(f"only {len(lc)} points after outlier clipping (need >= 50)")
    flat = lc.flatten(window_length=window_length)
    # Robust MAD clip after flattening: a small fraction of points (orbit
    # edges, scattered light) can sit many MADs out and dominate BLS, while
    # the std-based clip above is blind to them because they inflate the
    # std. A real ~500 ppm transit is far inside a 5*MAD cut (MAD here is
    # ~250-500 ppm), so transits survive.
    flux = flat.flux.value
    med = np.nanmedian(flux)
    mad = np.nanmedian(np.abs(flux - med))
    if np.isfinite(mad) and mad > 0:
        flat = flat[np.abs(flux - med) < 5 * 1.4826 * mad]
    # Writable-copy guard: lightkurve can hand back a flux array that is
    # a read-only view (seen for QLP sector 103 of TIC 123292647), and
    # astropy's aggregate_downsample writes in place when binning, so a
    # read-only flux dies later in bin() with "output array is read-only".
    # Rebuild with fresh writable arrays. Time is passed as plain floats
    # (the same numeric scale as flat.time.value, i.e. BTJD), so t0 and
    # period semantics are unchanged; passing the Time object itself
    # breaks lightkurve's bin() (astropy TimeSeries index error).
    from lightkurve import LightCurve

    return LightCurve(
        time=np.array(flat.time.value, dtype=float),
        flux=np.array(flat.flux.value, dtype=float),
        flux_err=(
            np.array(flat.flux_err.value, dtype=float)
            if flat.flux_err is not None
            else None
        ),
        meta=flat.meta,
    )


def bin_for_search(flat_lc, bin_minutes=10.0):
    """Bin to ~10 min cadence to speed up the BLS grid.

    A 2 h transit is still ~12 bins wide, so almost no signal is lost.
    """
    import astropy.units as u
    from lightkurve import LightCurve

    # Same writable-copy guard as in clean_and_flatten: astropy's
    # aggregate_downsample writes in place, so bin a light curve whose
    # flux is a fresh writable array (defensive if a caller passes a
    # curve that did not go through clean_and_flatten). Time as plain
    # floats (same numeric scale as flat_lc.time.value).
    safe = LightCurve(
        time=np.array(flat_lc.time.value, dtype=float),
        flux=np.array(flat_lc.flux.value, dtype=float),
        flux_err=(
            np.array(flat_lc.flux_err.value, dtype=float)
            if flat_lc.flux_err is not None
            else None
        ),
        meta=flat_lc.meta,
    )
    return safe.bin(time_bin_size=bin_minutes * u.min)


def _clean_arrays(time, flux, flux_err, min_points=50):
    """Drop points unusable by BLS: non-finite time/flux, or a flux error
    that is non-finite or <= 0.

    QLP light curves can carry flux errors that are all NaN (sectors 102
    and 103 of TIC 307052077) or zero; astropy BLS divides by dy**2, so a
    zero error makes the whole sector's power -inf and poisons the combined
    power (10 pilot stars came back with period NaN and combined SNR -inf
    before this fix). Raises ValueError if too few usable points remain.
    """
    finite = np.isfinite(time) & np.isfinite(flux)
    if flux_err is not None:
        finite &= np.isfinite(flux_err) & (flux_err > 0)
    time, flux = time[finite], flux[finite]
    flux_err = flux_err[finite] if flux_err is not None else None
    if len(time) < min_points:
        raise ValueError(f"only {len(time)} usable points (need >= {min_points})")
    return time, flux, flux_err


def run_bls(lc, period_min=0.5, period_max=10.0,
            durations=(0.03, 0.05, 0.08, 0.12, 0.2)):
    """Run BLS over a period grid. Returns the astropy BLS results object.

    ``durations`` are trial transit durations in days. With
    objective='snr', ``results.power`` is a signal-to-noise ratio.
    """
    time = lc.time.value
    flux = lc.flux.value
    flux_err = lc.flux_err.value if lc.flux_err is not None else None
    # BLS cannot handle NaNs (binning leaves empty bins, e.g. across the
    # TESS downlink gap) or zero errors (see _clean_arrays); drop those
    # points here so every caller is safe.
    time, flux, flux_err = _clean_arrays(time, flux, flux_err)
    bls = BoxLeastSquares(time, flux, dy=flux_err)
    return bls.autopower(
        duration=durations,
        minimum_period=period_min,
        maximum_period=period_max,
        objective="snr",
    )


def _as_float(x):
    """Quantity or plain float -> float. BLS results carry units only when
    the input time array did; run_bls passes plain floats (days), so the
    results are plain floats."""
    return float(x.value) if hasattr(x, "value") else float(x)


def best_result(results):
    """Return a dict for the highest-SNR BLS peak."""
    power = np.asarray(results.power, dtype=float)
    if not np.isfinite(power).any():
        raise ValueError("BLS power is not finite (no usable signal)")
    i = int(np.argmax(results.power))
    depth = _as_float(results.depth[i])  # fractional depth
    duration_days = _as_float(results.duration[i])
    return {
        "period_days": _as_float(results.period[i]),
        "depth": depth,
        "depth_ppm": depth * 1e6,
        "duration_days": duration_days,
        "duration_hours": duration_days * 24.0,
        "snr": float(results.power[i]),
        "t0": _as_float(results.transit_time[i]),
    }

def combine_sector_snrs(per_sector):
    """Combine independent per-sector SNRs in quadrature.

    SNRs add in quadrature, not linearly: summing N equal sector SNRs
    inflates the combined SNR by sqrt(N) (Dec 15 2026 bug: TIC 319086376
    5.20 + 5.32 = 10.2 summed vs 7.4 in quadrature, and even that assumes
    phase coherence the per-sector maxima do not guarantee). Negative
    per-sector SNRs are clipped to zero first so squaring cannot turn a
    negative fluctuation into positive evidence."""
    arr = np.asarray(per_sector, dtype=float)
    return np.sqrt(np.sum(np.maximum(arr, 0.0) ** 2, axis=0))


def combined_bls_power(binned_lcs, period_grid, durations=(0.03, 0.05, 0.08, 0.12, 0.2)):
    """Evaluate BLS SNR for each sector on a shared period grid and combine.

    Each sector's power is its max-over-durations SNR at each trial period.
    Combining in quadrature (see combine_sector_snrs) stacks the evidence
    without requiring the transit ephemeris to stay coherent across years
    of data. Returns (period_grid, combined_power, per_sector_powers).

    A sector that yields no usable BLS power (too few clean points, or a
    degenerate error column) contributes zeros -- neutral evidence -- so
    one bad sector cannot veto the others by dragging the sum to -inf.
    Raises RuntimeError if no sector yields usable power.
    """
    per_sector = []
    n_usable = 0
    for lc in binned_lcs:
        time = lc.time.value
        flux = lc.flux.value
        flux_err = lc.flux_err.value if lc.flux_err is not None else None
        try:
            time, flux, flux_err = _clean_arrays(time, flux, flux_err)
        except ValueError:
            per_sector.append(np.zeros(len(period_grid)))
            continue
        bls = BoxLeastSquares(time, flux, dy=flux_err)
        best_over_dur = None
        for dur in durations:
            res = bls.power(period_grid, dur, objective="snr")
            raw = res.power
            p = raw.value if hasattr(raw, "value") else raw
            p = np.asarray(p, dtype=float)
            if p.ndim == 2:
                p = p.max(axis=1)
            elif p.size != len(period_grid):
                p = p.reshape(len(period_grid), -1).max(axis=1)
            # Neutralise non-finite power (NaN/-inf from a degenerate fit)
            # so one bad duration cannot poison the max or the sum.
            p = np.nan_to_num(p, nan=0.0, posinf=0.0, neginf=0.0)
            best_over_dur = p if best_over_dur is None else np.maximum(best_over_dur, p)
        if best_over_dur is None or not np.isfinite(best_over_dur).any():
            per_sector.append(np.zeros(len(period_grid)))
            continue
        n_usable += 1
        per_sector.append(best_over_dur)
    if n_usable == 0:
        raise RuntimeError("no sector produced usable BLS power")
    combined = combine_sector_snrs(per_sector)
    return period_grid, combined, per_sector
