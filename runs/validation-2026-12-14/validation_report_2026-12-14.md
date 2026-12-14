# Validation - 9 UNCERTAIN candidates, pipeline run 2026-12-14T0430

Methods: catalog cross-check (TOI toi-2026-12-08.csv 7841 rows, CTOI
ctoi-2026-12-14.csv 4936, SPOC TCE index 68793 TICs; ExoMiner FFI file
column did not parse, not counted). Centroid: run_centroid_checks.run_one
TPF difference image. TRICERATOPS 1.1.0, N=50000 draws, folded LC binned
to <=1500 pts, default 5x5 apertures (get_spoc_apertures returned none),
calc_depths on measured folded depth. Thresholds (Giacalone+2021):
validated FPP<0.015 and NFPP<0.001; likely planet FPP<0.5 and NFPP<0.001;
likely FP FPP>0.5.

IMPORTANT ephemeris finding: pipeline best-sector period/t0 do not phase
up across sectors (folded depth at pipeline ephemeris 40, 3, -27, -147,
61, -507, 29, 97, 207 ppm vs pipeline depths 572-4088 ppm). All results
below use a refined period/t0 (zoom scan maximising folded depth;
dP/P -0.0016 to +0.0024). Pipeline depths are best-sector and biased
high; measured folded depths are 328-5619 ppm. First centroid pass on
pipeline ephemeris (centroid_results.json) is superseded by the refined
pass (centroid_refined_results.json) for the 5 TPF targets.

Catalog: zero hits for all 9 in TOI, CTOI and SPOC TCE index.
Centroid: no SPOC/TESS-SPOC TPF in any sector for 165785799, 165328617,
195415035, 191953127 (QLP-only), so no centroid test for those 4.

| TIC | P_refined d | dur h | depth meas/pipe ppm | centroid shift arcsec | centroid | FPP | NFPP | dominant scenario |
|---|---|---|---|---|---|---|---|---|
| 191533320 | 2.34879 | 1.92 | 400/643 | 20.9+-4.6 (4 sec) | OFFSET | 0.133 | 0.101 | TP 0.705 |
| 406800078 | 4.21866 | 3.84 cap | 328/1021 | 8.7+-5.3 (4) | INCONCLUSIVE | 0.237 | 0.083 | TP 0.631 |
| 190730155 | 0.51464 | 0.96 | 971/744 | 19.9+-5.8 (3) | OFFSET | 0.299 | 0.207 | TP 0.591 |
| 165328617 | 6.58365 | 0.96 | 923/3998 | no TPF | - | 0.673 | 0.435 | TP 0.262, SEB 0.142, NEBx2P 0.141 |
| 195415035 | 5.39675 | 1.92 | 495/2518 | no TPF | - | 0.985 | 0.984 | NTP 195414980 0.194 |
| 165785799 | 6.94051 | 3.84 cap | 1047/2495 | no TPF | - | 1.000 | 1.000 | NEBx2P 165681652 0.996 |
| 190897502 | 6.26942 | 3.84 cap | 520/1075 | 6.8+-4.2 (3) | INCONCLUSIVE* | 1.000 | 1.000 | NEBx2P 190897553 0.998 |
| 191953127 | 8.99847 | 1.92 | 5619/4088 | no TPF | - | 1.000 | 1.000 | NEB 191953118 1.000 |
| 186593124 | 0.72236 | 1.92 | 643/572 | 9.2+-4.6 (3) | INCONCLUSIVE | 1.000 | 1.000 | NEB 186593125 0.347 |

*190897502 centroid ephemeris check shifted t0 by -0.34 d and per-sector
measured depths are negative; treat that centroid as unreliable. The
TRICERATOPS NEBx2P verdict stands on its own.

Caveats: OFFSET centroids for 190730155 and 191533320 are ~1 pixel,
mostly +y, consistent across sectors, with no Gaia neighbour at the
difference centroid (nearest listed source is the target itself);
TRICERATOPS does not use centroid data and puts TP first for both, but
NFPP 0.10-0.21 already blocks likely-planet status. 406800078 centroid
per-sector depths are inconsistent (-152 to 4408 ppm). Crowded fields:
581-1591 stars in TRICERATOPS search radius for most targets, so NFPP
is structurally hard to push below 0.001 here. N=50000 (vs 200000 for
67765541) - MC noise does not move any verdict across a threshold
except possibly 165328617 FPP 0.673 vs 0.5, still likely FP.

Bottom line: none validated, none likely planet. 5 likely FP
(165785799, 190897502, 195415035, 191953127, 186593124, plus
165328617 at 0.673). 3 ambiguous with TP top but NFPP 0.08-0.21 and
centroid OFFSET/INCONCLUSIVE (191533320, 406800078, 190730155) -
ground photometry resolving ~20 arcsec would be the next test, not
submission. Nothing submitted externally.
