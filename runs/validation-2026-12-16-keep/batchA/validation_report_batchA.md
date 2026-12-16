# Validation batch A — Dec 16, 2026 KEEPs 134632898 / 137634902 / 159873422

Method (Dec 14 lesson): period/t0 refined across all sectors first
(pipeline ephemerides do not phase; folded depth at pipeline ephemeris
was 278/80/110 ppm), measured folded depth used throughout, odd/even,
secondary, per-sector depths at refined ephemeris, coherent SNR +
quadrature per-sector SNR, duration scan, TOI/CTOI/SPOC/ExoMiner
catalog check, refined TPF difference-image centroid, TRICERATOPS
N=50,000 (ESA Gaia live; default 5x5 apertures, no SPOC 2-min
apertures), Gaia neighbours/blend, plus a flattened+binned coherent
refine check. Catalog: zero TOI/CTOI/SPOC-TCE/ExoMiner hits for all 3
(toi-2026-12-08, ctoi-2026-12-16, spoc_tce_tics). 24x7 loop left
running; validation ran niced/sequential. Nothing spent/submitted/booked.

Spend trigger (FPP<0.15 AND measured depth>800 ppm): **none meets it.**
134632898 passes depth only and is a certain nearby EB; the other two
fail both legs. Coherent SNRs are all <5, far below pipeline combined
SNRs (per-sector BLS maxima stack in quadrature without requiring
phase coherence across years).

| TIC | RA Dec Tmag | P refined (pipe) d | depth meas/pipe ppm | dur h | coherent SNR / quad-ref / pipe | odd/even | secondary ppm | centroid | FPP / NFPP | dominant scenario |
|---|---|---|---|---|---|---|---|---|---|---|
| 134632898 | 182.056 -40.173 11.30 | 6.254035 (6.266437) | 982+-202 / 2284 | 3.84 | 4.9 / 7.3 / 26.8 | 2.62 | -367+-170 | ON-TARGET 1.9+-9.9" (2 sec) | 1.000 / 1.000 | NEBx2P 134632895 ~1.0 |
| 137634902 | 292.386 +38.333 11.36 | 9.971618 (9.984169) | 506+-144 / 1084 | 1.92 | 3.5 / 4.7 / 10.0 | 0.79 | +133+-157 | INCONCL 10.7+-5.5" (3 sec) | 0.526 / 0.386 | TP 0.367 |
| 159873422 | 237.869 +50.493 10.53 | 6.110786 (6.127729) | 239+-52 / 536 | 3.84 | 4.6 / 6.6 / 12.6 | 1.73 | +96+-52 | INCONCL 9.6+-3.0" (6 sec) | 0.301 / 0.003 | TP 0.558 |

## TIC 134632898 — REJECT, nearby EB at 2x period. Do not spend.
Sectors 10,37,64,90,100,101; Teff 5934 K, R 1.07 Rsun, contratio 0.019.
dP/P -0.00198, t0 refined BTJD 1573.097 (pipe 1573.282). Odd 1609+-341
vs even 614+-247 ppm (ratio 2.62) — classic EBx2P signature, matching
TRICERATOPS. Per-sector refined depths wildly inconsistent:
-26, 311, 529, 3949, 362, 2693 ppm; QLP sectors 90/101 scatter
~8550 ppm vs ~1800 ppm formal errors. Flattened coherent refine:
depth 243 ppm, SNR 3.2. Duration scan still rising at 5.76 h
(1068 ppm), longer than the 3.84 h grid value. Centroid ON-TARGET
1.9+-9.9 arcsec but only from SPOC sectors 10+37 (QLP sectors
64/90/100/101 have no TPF; TESScut was used inside TRICERATOPS, no
separate TESScut centroid run) and with a 0.26 d dip-offset correction,
so it does not rescue the candidate. Gaia: neighbour 19.1" G=16.4
could produce the depth with a 7.2% eclipse. FPP=NFPP=1.000,
NEBx2P on TIC 134632895 probability ~1.0, TP ~0.
Next centers (refined ephemeris, timing uncertain): Dec 18 19:58 PST
(Bellevue alt -72 deg), Dec 25 02:04 PST (alt -13 deg, moon 97%
illum, 104 deg away) — below horizon from Bellevue; Dec -40 is a
southern target regardless.

## TIC 137634902 — not validated. Do not spend.
Sectors 14,40,41,54,55,74,81,82; Teff 5983 K, R 1.32 Rsun,
contratio 0.073. dP/P -0.00126, t0 BTJD 2773.617. Odd 483+-227 vs
even 609+-188 ppm (ratio 0.79 refined; pipeline said 1.63).
Secondary +133+-157 ppm (0.8 sigma, none). Per-sector refined:
680, 312, -26, 949, 255, 760, 23, 906 ppm. Flattened coherent:
459 ppm, SNR 3.9. Centroid INCONCLUSIVE 10.7+-5.5 arcsec (2.0 sigma;
usable sectors 41/54/55 only, 14/40 too few cadences, QLP 74/81/82
no TPF; sector 54 difference depth negative, so treat as weak).
Gaia field crowded (145 sources in 90"); neighbour 12.5" G=17.9
needs 14.3% eclipse, 24.1" G=16.7 needs 4.9%. FPP 0.526, NFPP 0.386;
TP 0.367, PTP 0.096, NEB 137634852 0.060, NEBx2P 137634880 0.059.
Fails both trigger legs (FPP, depth 506<800).
Next center: Dec 24 03:44 PST, Bellevue alt 1.3 deg, moon 99.7%
illum 116 deg away — effectively unobservable that window.

## TIC 159873422 — best of batch A, still not validated. Do not spend.
Sectors 16,23,24,50,51,77,78 (all SPOC); Teff 6541 K, R 1.27 Rsun,
contratio 0.0018, clean Gaia field (5 sources; nearest neighbour
22.5" G=17.5 would need an 11% eclipse). dP/P -0.00277,
t0 BTJD 2669.948. Odd 294+-69 vs even 170+-79 ppm (ratio 1.73);
secondary +96+-52 ppm (1.9 sigma hint) — both EB-leaning.
Per-sector refined: -31, 227, 157, 524, -8, 113, 516 ppm (sectors
50+78 carry it). Flattened coherent: 234 ppm, SNR 4.8. Centroid
INCONCLUSIVE 9.6+-3.0 arcsec (3.2 sigma, 6 sectors) but most sector
difference depths are negative and the dip-offset correction was
0.34 d (2.1x duration), so the centroid is unreliable, not an offset
kill. FPP 0.301, NFPP 0.003: on-target family dominates
(TP 0.558, STP 0.176, PTP 0.140; EBx2P 0.046, SEB 0.030, EB 0.014),
i.e. blend risk is tiny and the false-positive risk is an on-target
EB / the signal simply being weak. Fails both trigger legs
(FPP 0.30>0.15, depth 239<<800 ppm); a 239 ppm transit is also below
practical ground-photometry reach for a spend decision.
Next centers: Dec 18 08:31 PST (alt 73 deg but Sun alt +4 deg,
daytime; moon 65%), Dec 24 11:10 PST (alt 76 deg, Sun +18 deg,
daytime; moon 99%) — no Bellevue night window in 14 d.

## Bottom line for the iTelescope question
None of batch A is worth booking. Ranking within batch:
159873422 (watch-list only) > 137634902 > 134632898 (rejected NEB).
Ephemeris timing for all three is uncertain at the ~0.1-0.3 d level
given the incoherence, which alone argues against paid photometry
until a coherent ephemeris exists.
