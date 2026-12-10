"""TRICERATOPS statistical validation for TIC 67765541 (pipeline first KEEP).

Method: Giacalone et al. 2021, triceratops 1.1.0. Uses the pipeline cached
TESS-SPOC light curves (sectors 18/58/85, PDCSAP flux), phase-folded on the
pipeline ephemeris with the centroid fold-check t0 correction. Computes FPP
and NFPP. Validation thresholds used (Giacalone et al. 2021): validated
planet if FPP < 0.015 and NFPP < 0.001; likely planet if FPP < 0.5 and
NFPP < 0.001; likely false positive if FPP > 0.5.
"""
import glob
import json
import time as _time

import numpy as np
from lightkurve import read

TIC = 67765541
PERIOD = 6.435029875517927    # days, pipeline best (sector 18)
T0_PIPE = 1794.8030198697318  # BTJD, pipeline
T0 = 1794.8330               # BTJD, centroid fold-check corrected (+0.030 d)
DEPTH = 0.0008188465529030015 # fractional, pipeline best sector 18
SECTORS = [18, 58, 85]


def load_stitched():
    files = sorted(glob.glob(
        "data/mastDownload/HLSP/*67765541*/hlsp_tess-spoc*lc.fits"))
    assert len(files) == 3, f"expected 3 LC files, got {len(files)}: {files}"
    times, fluxes, errs = [], [], []
    for f in files:
        lc = read(f).remove_nans()
        med = np.nanmedian(lc.flux.value)
        times.append(lc.time.value)
        fluxes.append(lc.flux.value / med)
        errs.append(lc.flux_err.value / med)
    t = np.concatenate(times)
    fl = np.concatenate(fluxes)
    er = np.concatenate(errs)
    dt = np.diff(np.sort(t))
    dt = dt[(dt > 0) & (dt < 0.1)]
    exptime = float(np.median(dt))
    return t, fl, er, exptime


def main():
    t_start = _time.time()
    t, fl, er, exptime = load_stitched()
    print(f"stitched {len(t)} points, median cadence {exptime * 86400:.0f} s", flush=True)
    phase = ((t - T0 + PERIOD / 2) % PERIOD) - PERIOD / 2
    order = np.argsort(phase)
    phase, fl_s, er_s = phase[order], fl[order], er[order]
    win = np.abs(phase) <= 0.5
    phase, fl_s, er_s = phase[win], fl_s[win], er_s[win]
    print(f"trimmed to |phase| <= 0.5 d: {len(phase)} points", flush=True)
    flux_err_0 = float(np.nanmedian(er_s))
    print(f"flux_err_0 (median) = {flux_err_0:.6f}", flush=True)
    np.savez("runs/validation/tic_67765541_folded.npz",
             phase=phase, flux=fl_s, flux_err=er_s,
             period=PERIOD, t0=T0, depth=DEPTH)

    from triceratops.triceratops import target
    targ = target(ID=TIC, sectors=np.array(SECTORS))
    print(f"stars in field: {len(targ.stars)}", flush=True)
    print(targ.stars[["ID", "Tmag", "rad", "Teff", "logg", "plx"]]
          .head(8).to_string(), flush=True)
    aps = None
    try:
        got = targ.get_spoc_apertures()
        if isinstance(got, (list, tuple)) and len(got) == len(SECTORS) and all(a is not None for a in got):
            aps = got
            print("SPOC apertures retrieved", flush=True)
        else:
            print(f"get_spoc_apertures returned unexpected shape {type(got)}; using default 5x5", flush=True)
    except Exception as exc:
        print(f"get_spoc_apertures failed ({exc}); using default 5x5", flush=True)
    targ.calc_depths(DEPTH, all_ap_pixels=aps)
    targ.calc_probs(phase, fl_s, flux_err_0, P_orb=PERIOD,
                    exptime=exptime, N=200000, verbose=1, parallel=True)
    print(f"FPP={targ.FPP}", flush=True)
    print(f"NFPP={targ.NFPP}", flush=True)
    print(targ.probs.to_string(), flush=True)
    targ.probs.to_csv("runs/validation/tic_67765541_probs.csv", index=False)
    summary = {
        "tic": TIC,
        "period_days": PERIOD,
        "t0_btjd": T0,
        "t0_pipeline_btjd": T0_PIPE,
        "depth_fraction": DEPTH,
        "sectors": SECTORS,
        "n_points": int(len(t)),
        "median_cadence_days": exptime,
        "flux_err_0": flux_err_0,
        "FPP": float(targ.FPP),
        "NFPP": float(targ.NFPP),
        "FPP_degenerate": bool(getattr(targ, "FPP_degenerate", False)),
        "scenarios": targ.probs.to_dict(orient="records"),
        "elapsed_s": _time.time() - t_start,
    }
    with open("runs/validation/tic_67765541_results.json", "w") as fh:
        json.dump(summary, fh, indent=2)
    print("elapsed_s:", _time.time() - t_start, flush=True)


if __name__ == "__main__":
    main()
