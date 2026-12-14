# Validation - 15 backlog candidates (Dec 12 KEEP + 8 UNCERTAIN, Dec 13 6 UNCERTAIN)

Methods: same funnel as Dec 14 validation (commit 55ef58f). Catalog
cross-check (TOI toi-2026-12-08.csv 7841 rows, CTOI ctoi-2026-12-14.csv 4936, SPOC TCE index 68793 TICs;
ExoMiner FFI file did not parse, not counted). Ephemeris refined per
candidate across sectors first (pipeline period/t0 do not phase;
dP/P -0.0028 to +0.0025), measured folded depth used. Centroid:
run_centroid_checks.run_one TPF difference image on refined
ephemeris. TRICERATOPS, N=50000, folded LC binned <=1500 pts,
default 5x5 apertures, calc_depths on measured depth. Thresholds
(Giacalone+2021): validated FPP<0.015 and NFPP<0.001; likely
planet FPP<0.5 and NFPP<0.001; likely FP FPP>0.5.

Catalog: zero hits for all 15 in TOI, CTOI and SPOC TCE index.
Centroid: no TPF in any sector for 195596520, 195519851,
314513934, 195277848, 191024478; 190673351 TPFs unusable.

| TIC | verdict | P_refined d | dur h | depth meas/pipe ppm | centroid shift arcsec | centroid | FPP | NFPP | dominant scenario |
|---|---|---|---|---|---|---|---|---|---|
| 347553469 | KEEP | 6.74223 | 3.84 cap | 308/512 | 20.7+-11.2 (1 sec) | INCONCLUSIVE | 0.0234 | 0.0115 | TP  0.812 |
| 20211783 | UNCERTAIN | 7.71759 | 3.84 cap | 609/811 | 9.9+-4.2 (4 sec) | INCONCLUSIVE | 0.0988 | 0.0820 | TP  0.734 |
| 20214672 | UNCERTAIN | 6.43156 | 3.84 cap | 486/1407 | 9.9+-3.3 (5 sec) | INCONCLUSIVE | 0.5405 | 0.5172 | TP  0.393 |
| 314513934 | UNCERTAIN | 9.63575 | 1.92 | 1516/3330 | no TPF | - | 0.5628 | 0.3054 | TP  0.359 |
| 190673351 | UNCERTAIN | 6.27198 | 3.84 cap | 1446/3113 | no usable TPF | INCONCLUSIVE | 0.8736 | 0.8166 | NEB 190673322 0.532 |
| 191024478 | UNCERTAIN | 0.63978 | 0.96 | 977/1415 | no TPF | - | 0.9023 | 0.9023 | NTP 191024477 0.888 |
| 115148599 | UNCERTAIN | 8.71359 | 1.92 | 787/1856 | 9.6+-6.4 (2 sec) | INCONCLUSIVE | 0.9462 | 0.7851 | NEB 115148602 0.556 |
| 195277848 | UNCERTAIN | 2.67832 | 3.84 cap | 1475/1522 | no TPF | - | 1.0000 | 0.9989 | NEBx2P 195277822 0.633 |
| 194834194 | UNCERTAIN | 1.42521 | 1.92 | 1344/1579 | 3.6+-6.1 (3 sec) | ON-TARGET | 1.0000 | 1.0000 | NEBx2P 194834189 0.506 |
| 190452260 | UNCERTAIN | 4.80785 | 3.84 cap | 1632/1938 | 20.5+-13.8 (1 sec) | INCONCLUSIVE | 1.0000 | 1.0000 | NEB 190452297 1.000 |
| 195743236 | UNCERTAIN | 1.85885 | 3.84 cap | 107/270 | 9.5+-3.2 (6 sec) | INCONCLUSIVE | 1.0000 | 1.0000 | NEBx2P 195743206 0.577 |
| 265504353 | UNCERTAIN | 5.29321 | 3.84 cap | 518/2162 | 12.2+-9.1 (2 sec) | INCONCLUSIVE | 1.0000 | 1.0000 | NEBx2P 265504358 0.936 |
| 195519851 | UNCERTAIN | 2.99452 | 3.84 cap | 4176/3305 | no TPF | - | 1.0000 | 1.0000 | NEBx2P 195519929 0.307 |
| 191779256 | UNCERTAIN | 3.93658 | 3.84 cap | 1091/2439 | 11.3+-6.5 (3 sec) | INCONCLUSIVE | 1.0000 | 1.0000 | NEBx2P 191779210 0.792 |
| 195596520 | UNCERTAIN | 7.30500 | 3.84 cap | 958/2227 | no TPF | - | 1.0000 | 1.0000 | NEBx2P 195596569 0.997 |

Caveats: centroid ephemeris check shifted t0 by >1 duration for
347553469 (+0.340 d, 2.12x duration; single usable sector 31,
measured depth -3165 ppm) and 20211783 (+0.180 d; per-sector
depths -655/-191/-1044/+119 ppm), so both centroids are
unreliable and neither confirms nor refutes on-target origin.
194834194 is the only ON-TARGET centroid (3.6+-6.1 arcsec,
3 sectors) but TRICERATOPS puts it at FPP 1.000 (NEBx2P).
Gaia archive was intermittently down for maintenance during the
run (background-population queries retried; some may have
returned no field population, which can only understate blended
scenarios). 3.84h durations are the search-grid cap.

Bottom line: none validated, none likely planet. Best is the
Dec 12 KEEP 347553469: FPP 0.023, NFPP 0.012, TP 0.812 - above
both the validated (0.015/0.001) and likely-planet NFPP
thresholds, centroid inconclusive/unreliable. Second is
20211783: FPP 0.099, NFPP 0.082, TP 0.734, centroid
inconclusive/unreliable. 20214672 (0.541) and 314513934
(0.563, no TPF) are likely FP; the other 11 are FPP >=0.87,
mostly nearby eclipsing binaries. Next test for 347553469 /
20211783 if pursued: ground photometry resolving ~10-20 arcsec
and even/odd transits, not submission. Nothing submitted
externally.
