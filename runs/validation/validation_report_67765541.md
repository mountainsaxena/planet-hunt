# TRICERATOPS validation - TIC 67765541

TRICERATOPS (Giacalone et al. 2021, AJ 161, 24; triceratops 1.1.0) statistical
validation of the pipeline first KEEP. FPP = false positive probability;
NFPP = nearby false positive probability (probability the signal comes from a
known neighbouring star). Thresholds used (Giacalone et al. 2021): validated
planet if FPP < 0.015 and NFPP < 0.001; likely planet if FPP < 0.5 and
NFPP < 0.001; likely false positive if FPP > 0.5.

## Inputs

- Light curves: pipeline-cached TESS-SPOC (FFI) PDCSAP flux, sectors 18/58/85;
  20,033 usable points after NaN removal. Per-sector median-normalised,
  stitched, phase-folded on P = 6.4350299 d, t0 = 1794.8330 BTJD
  (centroid fold-check correction, +0.030 d from pipeline t0), depth 819 ppm.
- Folded curve trimmed to |phase| <= 0.5 d (3,419 points). The transit is
  0.08 d wide; the window keeps ~6 durations of baseline on each side.
  Baseline beyond the window carries no shape information for the fit.
- Stellar parameters from TIC: target R = 0.867 R_sun, Teff = 5096 K,
  logg = 4.49, plx = 6.72 mas, Tmag = 10.97. 130 stars in the 10-pixel
  search radius; Gaia DR3 background population for blended-star scenarios.
- No contrast curve (none exists for this target) - no high-resolution
  imaging constraints applied.
- No SPOC 2-minute apertures exist (FFI-only target), so calc_depths used
  the default 5x5-pixel aperture centred on the target.
- Monte Carlo draws N = 200,000 (reduced from the 1,000,000 default - see
  Run notes). parallel=True.

## Result

**FPP = 0.988, NFPP = 0.987.** FPP_degenerate = False. 48 scenarios evaluated.

Top scenarios (probabilities sum to 1):

| star | scenario | prob | notes |
|---|---|---|---|
| 67765546 | NEBx2P | 0.889 | Tmag 14.03, R 10.0 R_sun giant, 69.3 arcsec away; P 12.87 d = 2x candidate period |
| 67765540 | NEB | 0.063 | Tmag 13.15, R 15.2 R_sun giant, 52.6 arcsec away |
| 67765546 | NEB | 0.035 | same star, P 6.44 d |
| 67765541 | TP | 0.0095 | transiting planet on the target; best fit Rp 1.64 R_earth, b 0.58, e 0.34 |
| 67765541 | PTP | 0.0021 | planet around an unresolved companion of the target |
| 67765541 | STP | 0.0010 | planet around the target with a stellar companion diluting the transit |
| all others | | < 0.001 each | |

**Verdict: LIKELY FALSE POSITIVE** by the standard thresholds (FPP 0.988 > 0.5).
The probability mass sits in nearby eclipsing binaries on two bright giant
neighbours, not in a planet on the target. NEBx2P means the 6.44 d signal is
read as alternating primary/secondary eclipses of a 12.87 d binary.

Plot: plots/tic_67765541_fold.png

## Tension with the centroid check

The Dec 10 centroid check found the transit source on-target: combined shift
3.7 +/- 5.9 arcsec (0.6 sigma). A signal originating 53-69 arcsec away would
put the difference-image centroid near the neighbour - tens of arcseconds
away, far larger than the measured shift and larger than the ~15 arcsec
per-sector scatter in the centroid measurement. TRICERATOPS does not use
centroid information, so the two checks are independent and they disagree.

What could explain the disagreement:

- The transit shape itself is irregular: odd/even depths 663 vs 895 ppm,
  per-sector depths 585/819/1512 ppm. The EBx2P model (alternating eclipse
  depths at twice the period) fits that scatter better than a clean planet
  transit, and TRICERATOPS priors then favour the EB story.
- The dominant scenarios rest on the two giants TIC radii (10.0 and
  15.2 R_sun) and on TRICERATOPS Gaussian-PSF leakage model for stars
  2.5-3.3 pixels outside the aperture. If the true aperture/PSF admits less
  neighbour light than modelled, the NEB probabilities fall.
- The centroid measurement has real per-sector scatter (sectors 58 and 85
  point in opposite directions), so it is not airtight either - but not at
  the 50-70 arcsec level.

What would settle it: ground-based photometry of a predicted transit with a
telescope that resolves 50-70 arcsec (any 1-m class telescope, or a small
telescope with a decent camera) - if the dip is on the target, the NEB story
is wrong; if it is on 67765546/67765540, the candidate is dead.
High-resolution imaging would also give a contrast curve to feed back into
TRICERATOPS.

## Bottom line

Do not submit TIC 67765541 as a planet candidate on current evidence.
TRICERATOPS classifies it as a likely false positive (FPP 0.99), and while
the centroid check points on-target, one conflicting check does not overturn
a 99% statistical false-positive probability - it means the candidate is
unresolved, not validated. The pipeline KEEP status does not survive this
check. Next step if pursued: a ground-based transit observation to locate
the signal, not more catalog work.

## Run notes

- triceratops 1.1.0 installed into the Mini venv (pip install --no-deps
  plus its missing deps). tables (via pytransit) could not be installed:
  no wheel exists for macOS arm64 + Python 3.9, and building from source
  needs HDF5, which is not on the Mini; no system packages were installed.
  triceratops imports and runs without tables (its bundled numpy-compat
  shims in likelihoods.py cover the removed np.int / np.NaN / np.trapz
  names). pytransit also needed semantic_version and llvmlite.
- Run 1 (N=1,000,000, serial default, full folded curve) killed after
  ~14 min: calc_probs per-draw loop is serial Python and stalled.
- Run 2 (N=1,000,000, parallel=True, full 23k-point curve) killed after the
  TP scenario alone ran >5 min at low CPU: per-draw model evaluation over
  23k points x 20 supersamples dominates; the process also reached 3.3 GB
  RSS under memory pressure.
- Run 3 (N=200,000, parallel=True, +/-0.5 d window, 3,419 points) finished
  in 132 s. MC noise at N=200k is far smaller than the distance from
  FPP 0.99 to any threshold, so the classification does not depend on N.
- Files: run_triceratops_67765541.py, runs/validation/run_67765541.log,
  tic_67765541_results.json, tic_67765541_probs.csv,
  tic_67765541_folded.npz, plots/tic_67765541_fold.png.
