"""Validate a BLS candidate: phase fold, per-sector consistency, odd/even test.

The per-sector check runs a narrow BLS (a +/-0.5% window around the global
best period) inside each sector separately, so it does not depend on the
global transit ephemeris propagating accurately across years of data.
"""

import astropy.units as u
import matplotlib

matplotlib.use("Agg")  # headless: no display on the Mini
import matplotlib.pyplot as plt
import numpy as np

from planet_hunt.search import best_result, clean_and_flatten, run_bls


def per_sector_depths(collection, period, duration_days, flatten_window=401):
    """Measure the transit depth in each sector independently.

    A real planet shows a consistent depth in every sector where it was
    observed; an artefact usually does not. Returns a list of dicts, one
    per sector, with the narrow-BLS depth and SNR at that sector's own
    best period near the global one.
    """
    out = []
    for lc in collection:
        sector = lc.meta.get("SECTOR")
        try:
            # clean_and_flatten, not an inline flatten: it carries the
            # robust MAD clip that keeps orbit-edge systematics (notably
            # in QLP Sector 98) from dominating BLS.
            flat = clean_and_flatten(lc, window_length=flatten_window)
            binned = flat.bin(time_bin_size=10 * u.min)
            results = run_bls(
                binned,
                period_min=0.995 * period,
                period_max=1.005 * period,
                durations=(0.5 * duration_days, duration_days, 2.0 * duration_days),
            )
            best = best_result(results)
            out.append(
                {
                    "sector": sector,
                    "period_days": best["period_days"],
                    "depth_ppm": best["depth_ppm"],
                    "snr": best["snr"],
                }
            )
        except Exception as exc:  # noqa: BLE001 - report, don't crash validation
            out.append({"sector": sector, "depth_ppm": None, "snr": None, "error": str(exc)})
    return out


def odd_even_depths(time, flux, period, t0, duration_days):
    """Odd/even transit test.

    An eclipsing binary usually shows different depths for odd- vs
    even-numbered transits (primary vs secondary eclipse folded at half the
    true period). A planet shows the same depth in both. Note this uses the
    global ephemeris, so absolute depths shrink if the period is slightly
    off over a multi-year baseline; the odd-vs-even *comparison* is what
    matters here.
    """
    epoch = np.round((time - t0) / period).astype(int)
    phase = ((time - t0 + 0.5 * period) % period) - 0.5 * period  # days from centre
    inside = np.abs(phase) < duration_days / 2.0
    res = {}
    for label, mask_epoch in (("odd", epoch % 2 == 1), ("even", epoch % 2 == 0)):
        m = inside & mask_epoch
        outside = ~inside & mask_epoch
        if m.sum() < 3 or outside.sum() < 10:
            res[label] = {"depth_ppm": None, "n_in_transit": int(m.sum())}
            continue
        depth = 1.0 - float(np.mean(flux[m])) / float(np.mean(flux[outside]))
        res[label] = {"depth_ppm": depth * 1e6, "n_in_transit": int(m.sum())}
    return res


def phase_fold_plot(flat_lc, period, t0, duration_days, out_path, title):
    """Save a phase-folded, binned light curve plot."""
    folded = flat_lc.fold(period=period, epoch_time=t0)
    binned = folded.bin(time_bin_size=0.02)  # 0.02-day phase bins
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter(folded.phase.value, folded.flux.value, s=1, alpha=0.25, color="gray")
    ax.scatter(binned.phase.value, binned.flux.value, s=18, color="tab:blue")
    ax.set_xlabel("Phase (days from transit centre)")
    ax.set_ylabel("Normalised flux")
    ax.set_title(title)
    ax.set_xlim(-0.25 * period, 0.25 * period)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
