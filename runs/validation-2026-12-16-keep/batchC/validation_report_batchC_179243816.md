# Validation batch C - TIC 179243816 KEEP + known KEEPs (2026-12-16)

## Bottom line

**TIC 179243816 does not survive validation and does not meet the spend
trigger (FPP < 0.15 AND measured depth > 800 ppm). It fails both legs:**
TRICERATOPS FPP 0.251 / NFPP 0.059 at an honest measured depth of
464 +/- 82 ppm. Worse, the signal is largely one epoch: excluding epoch
-208 (sector 36, depth 2474 +/- 266 ppm on its own) the depth falls to
257 +/- 82 ppm (SNR 3.1) and odd/even equalise. No spend, no submission.

Neither known KEEP meets the trigger either (see last section):
347553469 passes the FPP leg only (0.0258, depth 308 ppm);
67765541 passes the depth leg only (819 ppm, FPP 0.988).
**No candidate in this batch is worth booking telescope time for.**

## Target

- TIC 179243816, RA 159.178094 deg, Dec -20.015307 deg, Tmag 11.5902,
  Teff 4941 K, R 0.728 Rsun, M 0.813 Msun, logg 4.624, plx 6.344 mas,
  contratio 0.0123 (uncrowded).
- Pipeline KEEP from run 2026-12-15T144342: P 6.908245 d, t0 3718.717
  BTJD, duration 3.84 h (grid cap), depth 1348 ppm (best sector 89),
  combined SNR 8.13, sectors 9/36/62/89, implied Rp 2.92 Rearth.
- Catalog: no TOI (toi-2026-12-08, 7841), no CTOI (ctoi-2026-12-16,
  4936), no SPOC TCE (68793), no ExoMiner FFI entry (direct grep of
  exominer_ffi-2026-12-11.csv; note the shared catalog parser reads that
  file as 0 rows because of its comment header - grep is the check here).

## Ephemeris refinement and measured depth

Method: cached LCs (TESS-SPOC PDCSAP sectors 9/36/62, QLP sector 89),
median-fold refine (Dec 14 method) plus least-squares box fits with
per-epoch intercept+slope detrending (Dec 15 319086376 lesson: median
fold depths overstate). Script: validate_179243816.py (stages eph /
centroid / tesscut / tri / excl); numbers in ephemeris_depth.json.

- Median-fold refine: P 6.928299 d (dP/P +0.00290), t0 +0.179 d,
  folded depth 383 ppm. This is an alias, not a secure ephemeris:
  fold-score peaks span dP/P -0.0005..+0.0029 with LS SNR 1.2-4.6.
- Best LS ephemeris: **P 6.905170 d (dP/P -0.000445), t0 3718.939 BTJD
  (+0.223 d vs pipeline)**, depth **464 +/- 82 ppm, coherent SNR 5.64**
  (per-sector quadrature SNR 5.72; pipeline combined SNR was 8.13).
  At the pipeline ephemeris the LS depth is only ~156 ppm (SNR 1.9) -
  pipeline ephemeris does not phase, as usual.
- Median-fold depth at LS ephemeris: 404 ppm. All honest depths are
  far below the pipeline 1348 ppm and below the 800 ppm spend leg.
  Implied Rp at 464 ppm on target: ~1.7 Rearth.
- Duration scan (LS): depth rises monotonically to the 3.84 h grid cap
  (0.96 h: -50 ppm; 1.92 h: 132; 2.88 h: 272; 3.84 h: 464; 4.8 h: 365)
  - not a clean transit-shaped box; wide/shallow or systematics-shaped.
- Odd/even (LS): even 600 +/- 107 ppm, odd 264 +/- 130 ppm
  (ratio 2.28, difference ~2 sigma). Excluding epoch -208:
  even 252, odd 264 ppm - the odd/even signal is that one epoch.
- Secondary eclipse at phase 0.5: 33 +/- 67 ppm - none.
- Per-sector LS depths: S9 102 +/- 175, S36 723 +/- 154,
  S62 193 +/- 185, S89 510 +/- 167 ppm. Inconsistent; S36 drives it,
  and within S36 epoch -208 (2474 +/- 266 ppm) drives it: S36 without
  that epoch is 201 +/- 142 ppm. Other epochs range -118..819 ppm.

## Centroid / TESScut

- SPOC TPF difference-image centroid (run_centroid_checks.run_one at LS
  ephemeris): formal verdict OFFSET 19.8 +/- 1.9 arcsec, but **not
  trustworthy**: only 2 usable sectors (S9 too few cadences, S89 no
  TPF), S36 depth_meas -2534 ppm (negative) with shift +10.1/+6.2
  arcsec, S62 depth +1114 ppm with shift -1.8/+20.1 arcsec. Sectors
  disagree in direction and sign of depth; the tiny S62 bootstrap
  sigma drives the combined value. Treat centroid as **inconclusive /
  unreliable**, not as an offset detection. The Gaia source the code
  flags (G 12.2, sep 2.3 arcsec) is the target itself.
- TESScut FFI cutouts exist for all 4 sectors (9/36/62/89). Per-pixel
  box-template regression (21x21, local linear trend): centroid offsets
  1.8 / 0.6 / 4.3 / 18.0 arcsec, but raw aperture depths are absurd
  (20645 / 11871 / 1562 / -1102 ppm) - systematics-dominated, no
  reliable centroid from TESScut either. tesscut_result.json.
- Gaia neighbours within 120 arcsec: 27 sources. Nearest real
  neighbours: 11.2 arcsec G 19.43 (would need ~37% eclipse to mimic
  464 ppm), 11.8 arcsec G 18.24 (~12% eclipse), 28.7 arcsec G 17.84
  (~9%). No bright neighbour; blend story needs a deep eclipse on a
  faint star, which TRICERATOPS NFPP 0.059 already prices in.

## TRICERATOPS

N=50000, folded LC binned to 1197 pts (+/-0.5 d window), LS depth
464 ppm, default 5x5 apertures (no SPOC 2-min apertures), 55 stars in
search radius, ESA Gaia archive up (native background, no mirror).

**FPP 0.2508, NFPP 0.0588.** Top scenarios: TP 0.607, STP 0.140,
PTP 0.140, SEB 0.021, EBx2P 0.011, NEB (179243826) 0.009.
Not validated (FPP<0.015, NFPP<0.001), not likely-planet (NFPP<0.001),
not likely-FP (FPP>0.5) - unresolved, and the depth/SNR/epoch problems
above mean the TP mass is built on a signal that is mostly one epoch.
Spend trigger: FPP 0.251 > 0.15 and depth 464 < 800 ppm - **fails both**.

## Next transit centers (14 d, conditional - ephemeris is alias-ambiguous)

At the LS ephemeris (BTJD treated as UTC, minutes-level):
- **2026-12-20 19:30 PST** (ingress 17:35, egress 21:25 PST)
- **2026-12-27 17:13 PST** (ingress 15:18, egress 19:08 PST)

Alias spread dwarfs the duration: pipeline ephemeris puts centers
~1.9 h later, median-fold alias ~2.1 d later. Do not schedule ground
photometry on this ephemeris.

## Known KEEPs - confirmation from existing reports

Searched all runs/validation* reports and git log: **no newer
validation of either target exists** beyond the reports below (Dec 15
report only cites 347553469 FPP 0.023 in passing; Dec 14 report only
cites 67765541 N=200000).

- **TIC 347553469**: Gaia-mirror re-run Dec 14 (commit dbee1aa,
  runs/validation-rerun-gaia-2026-12-14/): **FPP 0.0258, NFPP 0.0136**,
  TP 0.792, refined P 6.74223 d, measured depth 308 ppm (pipeline 512),
  sectors 4/31. Centroid (backlog run): INCONCLUSIVE, 1 usable sector,
  shift 20.7 +/- 11.2 arcsec, RA 45.086142, Dec +0.248831. Still the
  strongest candidate of the hunt, but depth 308 ppm fails the
  >800 ppm spend leg - no booking under the current trigger.
- **TIC 67765541**: Dec 10 (commits cfc2b2a, c363d48,
  runs/validation/validation_report_67765541.md): **FPP 0.988,
  NFPP 0.987**, depth 819 ppm, P 6.43503 d, centroid on-target
  3.7 +/- 5.9 arcsec in tension with TRICERATOPS; dominant scenario
  NEBx2P on TIC 67765546 (0.889, 69.3 arcsec, 2x period) - likely
  nearby EB, do not submit. Depth leg passes, FPP leg fails badly.

## Files (batchC/)

validate_179243816.py, ephemeris_depth.json, epoch_exclusion.json,
centroid_result.json, tesscut_result.json (+ depth-image .npz),
triceratops_result.json, tic_179243816_probs.csv,
triceratops_stars_nearest.csv, catalog_check.json, run_*.log.
Loop untouched (nice -n 10, read-only cached LCs + MAST downloads).
Nothing spent, nothing submitted.
