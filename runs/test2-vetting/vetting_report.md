# Test 2 vetting report

Section 5 vetting of the geometrically plausible Test 2 passes (dur/P <= 0.12, top 20 by combined SNR). A survivor is a candidate for further follow-up, never a discovery.

## Summary

| TIC | P (d) | Depth (ppm) | Shape | Secondary | Transits | Rp (R_earth) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 341817712 | 6.5816 | 1180 | V | 19 ppm / 0.1271146338228547 sig | 133 (28 missing) | 4.3 | UNCERTAIN |
| 429600427 | 1.7913 | 2270 | U | -873 ppm / -8.131256880690374 sig | 50 (12 missing) | 6.4 | UNCERTAIN |
| 119391642 | 0.6957 | 1987 | V | -1571 ppm / -11.61400733555015 sig | 166 (24 missing) | 4.8 | UNCERTAIN |
| 376104128 | 8.4406 | 4872 | U | -1436 ppm / -5.336986840531785 sig | 22 (3 missing) | 7.5 | REJECT |
| 424430666 | 4.7262 | 3337 | U | -100 ppm / -0.5997678861879896 sig | 21 (5 missing) | 6.4 | UNCERTAIN |
| 114596844 | 7.9340 | 2292 | U | -101 ppm / -0.4082817319198182 sig | 14 (3 missing) | 5.5 | REJECT |
| 119039379 | 0.6431 | 1350 | V | -1245 ppm / -6.172958905125879 sig | 182 (49 missing) | 5.8 | UNCERTAIN |
| 135478510 | 8.1715 | 1907 | ambiguous | 120 ppm / 0.39779351608325697 sig | 11 (1 missing) | 4.2 | UNCERTAIN |
| 118903128 | 2.4509 | 1732 | V | -902 ppm / -4.465982682612208 sig | 47 (10 missing) | 4.7 | UNCERTAIN |
| 123627049 | 10.0161 | 997 | V | -219 ppm / -1.9347234523347026 sig | 12 (1 missing) | 3.4 | REJECT |
| 114244672 | 6.9106 | 253 | V | 19 ppm / 0.41286041967160925 sig | 12 (1 missing) | 2.6 | UNCERTAIN |
| 123725758 | 9.6588 | 973 | U | -42 ppm / -0.587097792345044 sig | 14 (3 missing) | 4.4 | REJECT |
| 123896704 | 4.6604 | 531 | U | 264 ppm / 3.467353463524236 sig | 22 (7 missing) | 3.6 | REJECT |

## Catalog re-check

TOI matches: none
Confirmed-planet matches: none
CTOI matches: none
Query errors: none

## TIC 341817712 — UNCERTAIN

Pilot: P=6.5816 d, depth=1180 ppm, duration=3.84 h, combined SNR=111.7, sectors=[14, 15, 16, 17, 18, 20, 21, 22, 23, 24, 25, 26, 40, 41, 47, 48, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85], best sector=26.
Re-run reproduced: True ().
Fold shape: V (fitted width 7.68 h, centre/shoulder ratio 1.7764253880413865, box chi2 144.71108668913226 vs triangle 149.06864186848995).
Secondary eclipse (best sector): 18.923536209802805 ppm at 0.1271146338228547 sigma; all-sector median -51.8625273056017 ppm, max SNR 2.5626690529295564.
Transits measured: 133 across sectors [14, 15, 16, 17, 18, 20, 21, 22, 23, 24, 25, 26, 40, 41, 47, 48, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85]; median depth 367.13791345022173 ppm (median per-transit SE 251.26671072555652 ppm), std 485.3192541218304 ppm, naive missing count 28, flares 0, ramps 0; odd median 375.16467362253 ppm, even median 366.45001733959236 ppm.
Shallow transits vs own sector depth: 37 of 120 well-measured transits >3 sigma shallow.
Stellar: Teff=6128.0 K, log g=4.388669967651367, R=1.1400699615478516 R_sun, M=1.159999966621399 M_sun, contratio=0.056986384093761444; implied Rp=4.277441592288498 R_earth; expected central duration 3.69126616120735 h (measured/expected 1.0402934473692902).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_341817712_fold.png, plots/tic_341817712_transits.png.
Verdict: **UNCERTAIN** — fold centre deeper than shoulders (ratio 1.7764253880413865) but the box fit is not worse than the triangle -- shape not decisive; per-transit depths too noisy to judge individually (median SE 251 ppm vs median depth 367 ppm).

## TIC 429600427 — UNCERTAIN

Pilot: P=1.7913 d, depth=2270 ppm, duration=3.84 h, combined SNR=87.5, sectors=[43, 44, 45, 72], best sector=45.
Re-run reproduced: True ().
Fold shape: U (fitted width 11.52 h, centre/shoulder ratio 1.086470849856423, box chi2 319.50803911622285 vs triangle 483.1521234084298).
Secondary eclipse (best sector): -873.1009544786783 ppm at -8.131256880690374 sigma; all-sector median -873.1009544786783 ppm, max SNR -6.618328527395614.
Transits measured: 50 across sectors [43, 44, 45, 72]; median depth 1487.9291730579002 ppm (median per-transit SE 377.18916703344286 ppm), std 1785.0277427552303 ppm, naive missing count 12, flares 1, ramps 0; odd median 1645.8202089196793 ppm, even median 1198.8973214119846 ppm.
Shallow transits vs own sector depth: 9 of 45 well-measured transits >3 sigma shallow.
Stellar: Teff=6349.0 K, log g=4.364220142364502, R=1.222100019454956 R_sun, M=1.2599999904632568 M_sun, contratio=0.0917368233203888; implied Rp=6.358906796924986 R_earth; expected central duration 2.494543184226493 h (measured/expected 1.5393600015750801).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_429600427_fold.png, plots/tic_429600427_transits.png.
Verdict: **UNCERTAIN** — flare(s) inside raw transit windows.

## TIC 119391642 — UNCERTAIN

Pilot: P=0.6957 d, depth=1987 ppm, duration=1.92 h, combined SNR=43.5, sectors=[43, 44, 45, 71, 72], best sector=45.
Re-run reproduced: True ().
Fold shape: V (fitted width 1.92 h, centre/shoulder ratio 1.6652045702006322, box chi2 625.765516780419 vs triangle 634.1956059203941).
Secondary eclipse (best sector): -1571.3302347122315 ppm at -11.61400733555015 sigma; all-sector median -1497.70949539052 ppm, max SNR 0.7590303558537409.
Transits measured: 166 across sectors [43, 44, 45, 71, 72]; median depth 1148.0770765142647 ppm (median per-transit SE 744.5262947292508 ppm), std 1655.232777521531 ppm, naive missing count 24, flares 1, ramps 8; odd median 1084.6693645476523 ppm, even median 1234.258765475893 ppm.
Shallow transits vs own sector depth: 3 of 111 well-measured transits >3 sigma shallow.
Stellar: Teff=5685.0400390625 K, log g=4.462039947509766, R=0.9781140089035034 R_sun, M=1.0110000371932983 M_sun, contratio=0.5971843004226685; implied Rp=4.761386756224352 R_earth; expected central duration 1.5675876208167363 h (measured/expected 1.2248119176902224).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_119391642_fold.png, plots/tic_119391642_transits.png.
Verdict: **UNCERTAIN** — fold centre deeper than shoulders (ratio 1.6652045702006322) but the box fit is not worse than the triangle -- shape not decisive; per-transit depths too noisy to judge individually (median SE 745 ppm vs median depth 1148 ppm); 1 of 32 well-measured transits shallow vs median 1148 ppm; flare(s) inside raw transit windows; ramp(s) in raw transit windows; crowded aperture (contratio 0.60).

## TIC 376104128 — REJECT

Pilot: P=8.4406 d, depth=4872 ppm, duration=3.84 h, combined SNR=37.5, sectors=[10, 11, 37, 64, 99, 100, 101], best sector=100.
Re-run reproduced: True ().
Fold shape: U (fitted width 5.76 h, centre/shoulder ratio 1.0699057657381765, box chi2 126.38237695450567 vs triangle 128.2570179352864).
Secondary eclipse (best sector): -1436.3839401012601 ppm at -5.336986840531785 sigma; all-sector median -219.36771267005994 ppm, max SNR 2.1596991455924632.
Transits measured: 22 across sectors [10, 11, 37, 64, 99, 100, 101]; median depth 985.4541021893093 ppm (median per-transit SE 707.564100180112 ppm), std 2528.1693296294657 ppm, naive missing count 3, flares 1, ramps 1; odd median 992.998487733432 ppm, even median 826.7821630512651 ppm.
Shallow transits vs own sector depth: 12 of 22 well-measured transits >3 sigma shallow.
Stellar: Teff=5231.0 K, log g=4.398530006408691, R=0.9873350262641907 R_sun, M=0.8899999856948853 M_sun, contratio=0.9048978090286255; implied Rp=7.525692865919786 R_earth; expected central duration 3.7938240078786962 h (measured/expected 1.0121713585093588).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_376104128_fold.png, plots/tic_376104128_transits.png.
Verdict: **REJECT** — 12 of 22 well-measured transits are >3 sigma shallower than their own sector's depth -- the dip does not repeat every orbit; per-transit depths too noisy to judge individually (median SE 708 ppm vs median depth 985 ppm); flare(s) inside raw transit windows; ramp(s) in raw transit windows; crowded aperture (contratio 0.90).

## TIC 424430666 — UNCERTAIN

Pilot: P=4.7262 d, depth=3337 ppm, duration=3.84 h, combined SNR=22.0, sectors=[40, 53, 79, 80], best sector=79.
Re-run reproduced: True ().
Fold shape: U (fitted width 3.84 h, centre/shoulder ratio 0.8615052517405101, box chi2 89.55541500814229 vs triangle 97.8986522339187).
Secondary eclipse (best sector): -100.36782446243286 ppm at -0.5997678861879896 sigma; all-sector median -103.486025487598 ppm, max SNR 3.5666417713975025.
Transits measured: 21 across sectors [40, 53, 79, 80]; median depth 385.384022557167 ppm (median per-transit SE 388.4938192996388 ppm), std 5623.501612639443 ppm, naive missing count 5, flares 0, ramps 3; odd median 473.6737498669541 ppm, even median 277.4278897385574 ppm.
Shallow transits vs own sector depth: 6 of 19 well-measured transits >3 sigma shallow.
Stellar: Teff=5693.0 K, log g=4.425940036773682, R=1.0191099643707275 R_sun, M=1.0099999904632568 M_sun, contratio=0.09420615434646606; implied Rp=6.428371213778432 R_earth; expected central duration 3.0943517985593254 h (measured/expected 1.2409707266600505).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_424430666_fold.png, plots/tic_424430666_transits.png.
Verdict: **UNCERTAIN** — per-transit depths too noisy to judge individually (median SE 388 ppm vs median depth 385 ppm); ramp(s) in raw transit windows.

## TIC 114596844 — REJECT

Pilot: P=7.9340 d, depth=2292 ppm, duration=3.84 h, combined SNR=21.4, sectors=[44, 45, 71, 72], best sector=71.
Re-run reproduced: True ().
Fold shape: U (fitted width 3.84 h, centre/shoulder ratio 1.0361662367526414, box chi2 93.51302822444428 vs triangle 117.57759274607892).
Secondary eclipse (best sector): -100.96392167557866 ppm at -0.4082817319198182 sigma; all-sector median -101.33435303838479 ppm, max SNR 2.5137622326925246.
Transits measured: 14 across sectors [44, 45, 71, 72]; median depth 640.2321165157043 ppm (median per-transit SE 348.1263647098234 ppm), std 1347.331300664332 ppm, naive missing count 3, flares 0, ramps 2; odd median 711.2829637369589 ppm, even median 389.396962214017 ppm.
Shallow transits vs own sector depth: 6 of 13 well-measured transits >3 sigma shallow.
Stellar: Teff=5981.31005859375 K, log g=4.440710067749023, R=1.0456199645996094 R_sun, M=1.100000023841858 M_sun, contratio=0.2129485011100769; implied Rp=5.466507482397267 R_earth; expected central duration 3.6674073804254803 h (measured/expected 1.0470612074610854).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_114596844_fold.png, plots/tic_114596844_transits.png.
Verdict: **REJECT** — 6 of 13 well-measured transits are >3 sigma shallower than their own sector's depth -- the dip does not repeat every orbit; per-transit depths too noisy to judge individually (median SE 348 ppm vs median depth 640 ppm); ramp(s) in raw transit windows; crowded aperture (contratio 0.21).

## TIC 119039379 — UNCERTAIN

Pilot: P=0.6431 d, depth=1350 ppm, duration=0.96 h, combined SNR=20.8, sectors=[43, 44, 45, 71, 72], best sector=44.
Re-run reproduced: True ().
Fold shape: V (fitted width 0.96 h, centre/shoulder ratio 1.805738991596345, box chi2 155.6851915322956 vs triangle 153.94086827555367).
Secondary eclipse (best sector): -1244.925496555638 ppm at -6.172958905125879 sigma; all-sector median -545.6055288411976 ppm, max SNR -1.5952293142568872.
Transits measured: 182 across sectors [43, 44, 45, 71, 72]; median depth 879.2081396467588 ppm (median per-transit SE 1130.0487514782326 ppm), std 1843.3343907635826 ppm, naive missing count 49, flares 0, ramps 3; odd median 1000.2526037878878 ppm, even median 767.0590947660427 ppm.
Shallow transits vs own sector depth: 0 of 0 well-measured transits >3 sigma shallow.
Stellar: Teff=6927.0 K, log g=4.302619934082031, R=1.4362000226974487 R_sun, M=1.5099999904632568 M_sun, contratio=0.32807067036628723; implied Rp=5.762961244479291 R_earth; expected central duration 1.9615754695420609 h (measured/expected 0.4894025312337927).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_119039379_fold.png, plots/tic_119039379_transits.png.
Verdict: **UNCERTAIN** — fold centre deeper than shoulders (ratio 1.805738991596345) but the box fit is not worse than the triangle -- shape not decisive; per-transit depths too noisy to judge individually (median SE 1130 ppm vs median depth 879 ppm); ramp(s) in raw transit windows; crowded aperture (contratio 0.33).

## TIC 135478510 — UNCERTAIN

Pilot: P=8.1715 d, depth=1907 ppm, duration=1.92 h, combined SNR=20.7, sectors=[26, 40, 53, 80], best sector=26.
Re-run reproduced: True ().
Fold shape: ambiguous (fitted width 2.88 h, centre/shoulder ratio 1.412488520958952, box chi2 40.26232277676456 vs triangle 43.77846479730117).
Secondary eclipse (best sector): 120.43471247813464 ppm at 0.39779351608325697 sigma; all-sector median -62.97038726632564 ppm, max SNR 0.39779351608325697.
Transits measured: 11 across sectors [26, 40, 53, 80]; median depth 707.3665060123302 ppm (median per-transit SE 452.8617824850477 ppm), std 1338.6120544564506 ppm, naive missing count 1, flares 0, ramps 0; odd median 361.9992329620403 ppm, even median 893.3958460002334 ppm.
Shallow transits vs own sector depth: 3 of 11 well-measured transits >3 sigma shallow.
Stellar: Teff=5116.0 K, log g=4.477059841156006, R=0.8866540193557739 R_sun, M=0.8600000143051147 M_sun, contratio=0.10462583601474762; implied Rp=4.228635679291786 R_earth; expected central duration 3.4091098781392857 h (measured/expected 0.5631968662294771).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_135478510_fold.png, plots/tic_135478510_transits.png.
Verdict: **UNCERTAIN** — fold shape ambiguous (no detail); per-transit depths too noisy to judge individually (median SE 453 ppm vs median depth 707 ppm); crowded aperture (contratio 0.10).

## TIC 118903128 — UNCERTAIN

Pilot: P=2.4509 d, depth=1732 ppm, duration=1.92 h, combined SNR=20.1, sectors=[43, 44, 45, 71, 72], best sector=71.
Re-run reproduced: True ().
Fold shape: V (fitted width 1.92 h, centre/shoulder ratio 1.6414800129252587, box chi2 98.67620030966842 vs triangle 101.63339746101818).
Secondary eclipse (best sector): -902.4830418813413 ppm at -4.465982682612208 sigma; all-sector median -297.4620121929394 ppm, max SNR 1.5501932108144487.
Transits measured: 47 across sectors [43, 44, 45, 71, 72]; median depth 692.0667021472759 ppm (median per-transit SE 489.0807807333661 ppm), std 1297.713796825352 ppm, naive missing count 10, flares 0, ramps 0; odd median 754.3184738503794 ppm, even median 593.0695629281502 ppm.
Shallow transits vs own sector depth: 1 of 17 well-measured transits >3 sigma shallow.
Stellar: Teff=5683.06982421875 K, log g=4.411459922790527, R=1.036769986152649 R_sun, M=1.0110000371932983 M_sun, contratio=0.08834599703550339; implied Rp=4.711160830046103 R_earth; expected central duration 2.5282705463301305 h (measured/expected 0.7594123986402265).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_118903128_fold.png, plots/tic_118903128_transits.png.
Verdict: **UNCERTAIN** — fold centre deeper than shoulders (ratio 1.6414800129252587) but the box fit is not worse than the triangle -- shape not decisive; per-transit depths too noisy to judge individually (median SE 489 ppm vs median depth 692 ppm).

## TIC 123627049 — REJECT

Pilot: P=10.0161 d, depth=997 ppm, duration=3.84 h, combined SNR=20.0, sectors=[6, 33, 87, 98], best sector=6.
Re-run reproduced: True ().
Fold shape: V (fitted width 11.52 h, centre/shoulder ratio 2.27061056938353, box chi2 523.0602903933154 vs triangle 381.34023443547).
Secondary eclipse (best sector): -219.09487930749094 ppm at -1.9347234523347026 sigma; all-sector median 176.16061484648782 ppm, max SNR 2.260703767472371.
Transits measured: 12 across sectors [6, 33, 87, 98]; median depth 395.4594123019573 ppm (median per-transit SE 206.00064360601505 ppm), std 740.276664033952 ppm, naive missing count 1, flares 0, ramps 0; odd median 424.6774044899815 ppm, even median 326.5586668607101 ppm.
Shallow transits vs own sector depth: 4 of 12 well-measured transits >3 sigma shallow.
Stellar: Teff=5945.0 K, log g=4.477359771728516, R=0.9964780211448669 R_sun, M=1.0870000123977661 M_sun, contratio=0.0689857080578804; implied Rp=3.4354112778183175 R_earth; expected central duration 3.7923513211741824 h (measured/expected 1.0125644157912734).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_123627049_fold.png, plots/tic_123627049_transits.png.
Verdict: **REJECT** — V-shaped fold (shape ratio 2.27061056938353, box chi2 523 vs triangle 381); per-transit depths too noisy to judge individually (median SE 206 ppm vs median depth 395 ppm).

## TIC 114244672 — UNCERTAIN

Pilot: P=6.9106 d, depth=253 ppm, duration=3.84 h, combined SNR=18.5, sectors=[44, 45, 71, 72, 1751], best sector=45.
Re-run reproduced: True ().
Fold shape: V (fitted width 11.52 h, centre/shoulder ratio 1.8137266879584146, box chi2 115.98693212488041 vs triangle 110.65816193376033).
Secondary eclipse (best sector): 18.699912458175483 ppm at 0.41286041967160925 sigma; all-sector median 30.10995175578568 ppm, max SNR 1.2073763302850338.
Transits measured: 12 across sectors [44, 45, 71, 72, 1751]; median depth 246.8832539280208 ppm (median per-transit SE 77.09722332337775 ppm), std 139.45592404646217 ppm, naive missing count 1, flares 0, ramps 0; odd median 212.2962122581007 ppm, even median 292.801088700001 ppm.
Shallow transits vs own sector depth: 3 of 12 well-measured transits >3 sigma shallow.
Stellar: Teff=6534.5400390625 K, log g=4.219089984893799, R=1.493939995765686 R_sun, M=1.3480000495910645 M_sun, contratio=0.020282933488488197; implied Rp=2.5941972148700225 R_earth; expected central duration 4.67620770906469 h (measured/expected 0.821178236491992).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_114244672_fold.png, plots/tic_114244672_transits.png.
Verdict: **UNCERTAIN** — fold centre deeper than shoulders (ratio 1.8137266879584146) but the box fit is not worse than the triangle -- shape not decisive; 1 of 12 well-measured transits shallow vs median 247 ppm.

## TIC 123725758 — REJECT

Pilot: P=9.6588 d, depth=973 ppm, duration=3.84 h, combined SNR=16.8, sectors=[6, 33, 87, 98], best sector=98.
Re-run reproduced: True ().
Fold shape: U (fitted width 11.52 h, centre/shoulder ratio 0.9149427351707073, box chi2 96.8682465666457 vs triangle 110.43772683330779).
Secondary eclipse (best sector): -41.813011208535755 ppm at -0.587097792345044 sigma; all-sector median -41.813011208535755 ppm, max SNR 3.461012953061708.
Transits measured: 14 across sectors [6, 33, 87, 98]; median depth 134.50591667690804 ppm (median per-transit SE 202.28760711481584 ppm), std 831.5028986643875 ppm, naive missing count 3, flares 0, ramps 0; odd median 125.41307669067248 ppm, even median 182.89729813814048 ppm.
Shallow transits vs own sector depth: 9 of 14 well-measured transits >3 sigma shallow.
Stellar: Teff=5907.0 K, log g=4.2536702156066895, R=1.2790600061416626 R_sun, M=1.0700000524520874 M_sun, contratio=0.007676104083657265; implied Rp=4.355745137119707 R_earth; expected central duration 4.834540521488108 h (measured/expected 0.7942843757193327).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_123725758_fold.png, plots/tic_123725758_transits.png.
Verdict: **REJECT** — 9 of 14 well-measured transits are >3 sigma shallower than their own sector's depth -- the dip does not repeat every orbit; per-transit depths too noisy to judge individually (median SE 202 ppm vs median depth 135 ppm).

## TIC 123896704 — REJECT

Pilot: P=4.6604 d, depth=531 ppm, duration=3.84 h, combined SNR=13.9, sectors=[6, 33, 98], best sector=6.
Re-run reproduced: True ().
Fold shape: U (fitted width 7.68 h, centre/shoulder ratio 0.6851958759280018, box chi2 45.143503732043555 vs triangle 67.74073311610049).
Secondary eclipse (best sector): 264.4522253408832 ppm at 3.467353463524236 sigma; all-sector median 50.39808556783765 ppm, max SNR 3.467353463524236.
Transits measured: 22 across sectors [6, 33, 98]; median depth 273.22850745159496 ppm (median per-transit SE 150.03501395797883 ppm), std 300.2082935847817 ppm, naive missing count 7, flares 0, ramps 0; odd median 224.84524420829376 ppm, even median 321.6117706948962 ppm.
Shallow transits vs own sector depth: 5 of 17 well-measured transits >3 sigma shallow.
Stellar: Teff=6564.0 K, log g=4.267849922180176, R=1.4191800355911255 R_sun, M=1.3609999418258667 M_sun, contratio=0.020527947694063187; implied Rp=3.57193188386766 R_earth; expected central duration 3.883080334489374 h (measured/expected 0.9889056288362782).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_123896704_fold.png, plots/tic_123896704_transits.png.
Verdict: **REJECT** — secondary eclipse 264 ppm at 3.5 sigma (50% of primary depth); per-transit depths too noisy to judge individually (median SE 150 ppm vs median depth 273 ppm).
