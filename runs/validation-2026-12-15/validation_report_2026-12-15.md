# Validation — Dec 15, 2026 UNCERTAIN x9 (run 2026-12-15T0200)

Pipeline: 500/500 clean, 2,801 stars searched total, queue 500, no KEEP,
9 new UNCERTAIN alerts. Per standing instruction, centroid + TRICERATOPS
run automatically on all 9. Method per Dec 14 lesson: period/t0 refined
across sectors first (dP/P -0.00295 to +0.00241), measured folded depth
used (roughly half the best-sector pipeline depth in most cases), refined
centroid, TRICERATOPS N=50,000 on the refined ephemeris. ESA Gaia TAP was
back up, so native TRICERATOPS background (no GAVO mirror needed).
Catalog cross-check: zero TOI / CTOI / SPOC-TCE hits for all 9
(toi-2026-12-08.csv, ctoi-2026-12-14.csv, spoc_tce_tics.json).

**None survive.** Best is TIC 137403018 (FPP 0.061) — second-best FPP of
the hunt so far behind TIC 347553469 (0.023), ahead of TIC 20211783
(0.096) — but its centroid is inconclusive, so it is not validated or
likely-planet. Next TIC 173178861 (FPP 0.175, centroid inconclusive,
1 sector). The other seven are FPP 0.86-1.00, dominated by nearby
eclipsing binaries / nearby transiting planets. Nothing submitted.

| TIC | P pipe (d) | P refined | depth meas/pipe (ppm) | dur (h) | SNR | sectors | centroid (arcsec) | verdict | FPP | NFPP | dominant scenario |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 137403018 | 6.4305 | 6.4217 | 618/1108 | 3.84* | 29.9 | 14,40,41,54,55,75,81,82 | 14.3 ± 7.8 (3 sec) | INCONCLUSIVE | 0.061 | 0.052 | TP 0.74, PTP 0.18 (on target) |
| 173178861 | 7.3104 | 7.2888 | 452/945 | 3.84* | 23.9 | 7,8,33,34,61,87,88 | 10.4 ± 8.7 (1 sec) | INCONCLUSIVE | 0.175 | 0.175 | TP 0.83; NEB 173178851 0.15 |
| 122300601 | 7.4949 | 7.5130 | 741/2033 | 1.92 | 30.4 | 14,40,41,54,55,74,75,80,82 | 8.0 ± 8.9 (2 sec) | INCONCLUSIVE | 0.863 | 0.797 | NTP neighbors 122300582/599/576 |
| 195717395 | 7.7034 | 7.6872 | 1478/2925 | 0.96 | 24.5 | 15,41,55,56,75,76,82 | no TPF any sector | UNTESTABLE (QLP-only) | 0.880 | 0.728 | NTP 195717389 0.56 |
| 173378055 | 2.9344 | 2.9331 | 638/1104 | 3.84* | 27.2 | 7,8,34,61,87,88 | 3.7 ± 7.5 (2 sec) | ON-TARGET | 1.000 | 1.000 | NEBx2P 173378067 0.91 |
| 20317927 | 4.8241 | 4.8138 | 571/1886 | 3.84* | 31.1 | 6,32,33,87,98 | 8.1 ± 6.7 (3 sec) | INCONCLUSIVE | 1.000 | 1.000 | NEBx2P 20317926 ~1.0 |
| 18693413 | 2.7818 | 2.7815 | 868/1023 | 3.84* | 23.0 | 20,47 | 14.0 ± 4.7 (2 sec) | INCONCLUSIVE | 1.000 | 1.000 | NEB 18693410 1.0 |
| 174136434 | 1.6892 | 1.6879 | 871/1136 | 3.84* | 85.8 | 7,8,61,88 | 10.9 ± 6.1 (3 sec) | INCONCLUSIVE | 1.000 | 1.000 | NEBx2P 174136457 1.0 |
| 173321640 | 10.0254 | 10.0009 | 3301/4220 | 1.92 | 29.1 | 7,8,34,61,87,88 | no TPF any sector | UNTESTABLE (QLP-only) | 1.000 | 1.000 | NEB 173321634 1.0 |

*3.84 h is the search-grid cap — duration (and implied radius) suspect.

Notes:
- TIC 173378055 is the only on-target centroid, yet FPP 1.000: the
  signal is a nearby EB at twice the period (173378067). Centroid alone
  would have kept it; TRICERATOPS kills it.
- TIC 174136434 had the highest pipeline SNR of the batch (85.8) and is
  still a nearby EB at 2x period — SNR is not evidence of a planet here.
- TIC 195717395 and 173321640 have no SPOC/TESS-SPOC TPF in any sector
  (QLP-only); centroid untestable without TESScut, TRICERATOPS stands
  alone and rejects both anyway.
- Ranked survivors: none validated. Watch-list order if pursued further:
  137403018 > 173178861, both needing a better centroid (more sectors /
  TESScut) before any ground photometry is worth it; neither approaches
  TIC 347553469 (FPP 0.023).
