# Centroid checks — TIC 191600157, TIC 195084901 and TIC 67765541

Difference-image centroid test on SPOC Target Pixel Files: D = median(out-of-transit) - median(in-transit) over local windows; the flux-weighted centroid of D locates the transit source. Compared with the target catalog position (TPF WCS) and nearby Gaia DR3 stars. TESS pixel = 21 arcsec. Uncertainties are 1-sigma from 200 bootstrap resamples of the in/out cadences.

## TIC 191600157 — INCONCLUSIVE

Period 4.8321 d, t0 (pipeline) 1521.3856 BTJD, t0 used 1521.7656. dip offset 0.380 d (2.37 x duration); t0 corrected

| sector | shift dx (arcsec) | shift dy (arcsec) | sigma (pix) | depth seen (ppm) | n_in/n_out |
|---|---|---|---|---|---|
| 62 | — | — | — | — | failed after 3 attempts: no TPF on MAST for this sector |
| 89 | — | — | — | — | failed after 3 attempts: no TPF on MAST for this sector |
| 8 | 2.96 | -17.09 | 0.72/0.65 | -461 | 26/59 |
| 9 | 10.50 | -6.17 | 0.84/0.51 | -41 | 25/67 |
| 35 | -11.92 | -13.15 | 0.33/0.55 | -3312 | 69/167 |

Combined shift: **13.29 +/- 6.58 arcsec** (dx -6.98 +/- 5.98, dy -11.31 +/- 6.80; 0.63 pix, 2.0 sigma, 3 sectors).

**Verdict: INCONCLUSIVE** — centroid shift 13.3 +/- 6.6 arcsec (2.0 sigma) is neither clearly on-target nor clearly offset

Gaia neighbours within 60 arcsec (G, separation, flux fraction in aperture, eclipse depth needed to explain the signal):

| Gaia source | G | sep (arcsec) | in aperture | flux frac | eclipse needed | can produce |
|---|---|---|---|---|---|---|
| 5621338619618099968 | 12.14 | 0.3 | yes | 0.919 | 0% | yes |
| 5621338619610547072 | 20.25 | 9.5 | yes | 0.001 | 521% | no |
| 5621338619610545408 | 20.28 | 16.9 | yes | 0.001 | 538% | no |
| 5621338821474236032 | 19.37 | 22.5 | yes | 0.001 | 232% | no |
| 5621338615315798144 | 19.44 | 23.4 | yes | 0.001 | 248% | no |
| 5621338825769339264 | 21.03 | 23.9 | yes | 0.000 | 1073% | no |
| 5621338615315798016 | 19.21 | 24.1 | yes | 0.001 | 201% | no |
| 5621338615315796736 | 17.02 | 25.7 | yes | 0.010 | 27% | yes |
| 5621338619610547712 | 20.67 | 31.1 | no | 0.000 | 768% | no |
| 5621338649675542784 | 19.44 | 32.6 | no | 0.001 | 249% | no |
| 5621338860129162624 | 21.18 | 32.8 | yes | 0.000 | 1226% | no |
| 5621338825769466368 | 20.89 | 34.7 | yes | 0.000 | 944% | no |
| 5621338653970489088 | 20.86 | 35.8 | yes | 0.000 | 920% | no |
| 5621338615315793408 | 19.45 | 37.4 | no | 0.001 | 249% | no |
| 5621338722697317760 | 16.28 | 37.7 | yes | 0.020 | 14% | yes |
| 5621338718395011328 | 16.34 | 38.2 | yes | 0.019 | 14% | yes |
| 5621338825776529920 | 16.11 | 40.1 | yes | 0.024 | 12% | yes |
| 5621338825776530816 | 17.04 | 41.6 | no | 0.010 | 27% | yes |
| 5621338722689771264 | 20.59 | 41.8 | no | 0.000 | 714% | no |
| 5621338722697317888 | 17.65 | 43.6 | no | 0.006 | 48% | yes |
| 5621338649675547776 | 19.08 | 43.6 | yes | 0.002 | 178% | no |
| 5621338512236577280 | 20.07 | 43.7 | no | 0.001 | 445% | no |
| 5621338825769180544 | 21.05 | 43.7 | no | 0.000 | 1094% | no |
| 5621338512236577024 | 17.96 | 43.8 | no | 0.004 | 63% | yes |
| 5621338860136265728 | 17.20 | 44.2 | no | 0.009 | 32% | yes |
| 5621338619610545920 | 19.77 | 44.6 | no | 0.001 | 337% | no |
| 5621338653970278528 | 20.19 | 46.7 | no | 0.001 | 495% | no |
| 5621338649675538688 | 18.89 | 48.6 | no | 0.002 | 149% | no |
| 5621338860136266880 | 16.63 | 48.7 | no | 0.015 | 19% | yes |
| 5621338718395022336 | 18.06 | 49.0 | no | 0.004 | 69% | yes |
| 5621338855833983616 | 19.64 | 49.7 | no | 0.001 | 298% | no |
| 5621338825768975744 | 20.15 | 50.2 | no | 0.001 | 477% | no |
| 5621338718395009024 | 19.82 | 51.9 | no | 0.001 | 353% | no |
| 5621338825768976640 | 18.33 | 54.2 | no | 0.003 | 89% | yes |
| 5621338550898623104 | 16.49 | 54.2 | no | 0.017 | 16% | yes |
| 5621338825776529408 | 18.63 | 55.7 | no | 0.002 | 117% | no |
| 5621338516531342208 | 19.55 | 56.8 | no | 0.001 | 275% | no |
| 5621338653970272128 | 20.70 | 56.8 | no | 0.000 | 794% | no |
| 5621338718395014400 | 18.65 | 57.5 | no | 0.002 | 120% | no |
| 5621338512236457088 | 19.97 | 58.5 | no | 0.001 | 404% | no |
| 5621338855833986560 | 19.15 | 59.0 | no | 0.001 | 189% | no |
| 5621338516531692800 | 20.77 | 59.3 | no | 0.000 | 846% | no |
| 5621338516538887808 | 16.54 | 59.3 | no | 0.016 | 17% | yes |
| 5621338722697318656 | 19.97 | 59.4 | no | 0.001 | 403% | no |
| 5621338860128704896 | 20.27 | 59.7 | no | 0.001 | 530% | no |
| 5621338718395014528 | 18.67 | 59.9 | no | 0.002 | 121% | no |

Plot: `plots/tic_191600157_centroid.png`

## TIC 195084901 — ?

No usable data: no TPF available in any sector

## TIC 67765541 — ON-TARGET

Period 6.4350 d, t0 (pipeline) 1794.8030 BTJD, t0 used 1794.8330. dip offset 0.030 d (0.37 x duration); t0 corrected

| sector | shift dx (arcsec) | shift dy (arcsec) | sigma (pix) | depth seen (ppm) | n_in/n_out |
|---|---|---|---|---|---|
| 18 | — | — | — | — | too few in/out cadences: 9/18 |
| 58 | -4.34 | 14.11 | 0.33/0.55 | -459 | 133/307 |
| 85 | 9.06 | -15.57 | 0.30/0.51 | -375 | 74/201 |

Combined shift: **3.66 +/- 5.91 arcsec** (dx 3.00 +/- 4.69, dy -2.09 +/- 7.84; 0.17 pix, 0.6 sigma, 2 sectors).

**Verdict: ON-TARGET** — centroid shift 3.7 +/- 5.9 arcsec (0.6 sigma, 0.17 pix) is consistent with the target star

Gaia neighbours within 60 arcsec (G, separation, flux fraction in aperture, eclipse depth needed to explain the signal):

| Gaia source | G | sep (arcsec) | in aperture | flux frac | eclipse needed | can produce |
|---|---|---|---|---|---|---|
| 143222728231489664 | 11.53 | 0.3 | yes | 0.998 | 0% | yes |
| 143222732528303360 | 20.61 | 13.7 | yes | 0.000 | 349% | no |
| 143222728233776896 | 19.09 | 20.1 | yes | 0.001 | 86% | yes |
| 143222728231497600 | 19.66 | 24.4 | yes | 0.001 | 146% | no |
| 143128891786035968 | 20.46 | 34.2 | no | 0.000 | 304% | no |
| 143222762591406592 | 20.47 | 42.9 | no | 0.000 | 308% | no |
| 143222663809099648 | 16.66 | 43.8 | no | 0.009 | 9% | yes |
| 143129651995214336 | 20.06 | 47.4 | no | 0.000 | 211% | no |
| 143223522802557696 | 19.51 | 49.0 | no | 0.001 | 127% | no |
| 143222693871758720 | 17.58 | 49.7 | no | 0.004 | 21% | yes |
| 143223488442547328 | 21.00 | 49.9 | no | 0.000 | 502% | no |
| 143129651996731264 | 13.86 | 52.6 | no | 0.117 | 1% | yes |
| 143222762591236864 | 19.31 | 53.8 | no | 0.001 | 105% | no |
| 143128891786035712 | 16.07 | 59.4 | no | 0.015 | 5% | yes |

Plot: `plots/tic_67765541_centroid.png`
