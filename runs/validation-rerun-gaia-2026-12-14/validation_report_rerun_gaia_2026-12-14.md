# TRICERATOPS re-run with Gaia background - TIC 347553469 + 20211783

Dec 14, 2026 re-run of the top-2 backlog candidates, whose original
FPPs may have been optimistic because the Gaia archive was down for
maintenance during the backlog run (commit 259dbb9) and the
background-population query returned nothing.

Gaia stability: ESA Gaia archive still down at re-run time
(temporarily-unavailable page on TAP sync probe, checked
~11:26-11:32 PT). Fallback used: GAVO Data Center TAP
(dc.g-vo.org), table gaia.dr3lite - a Gaia DR3 copy, same release
the original query targeted (gaiadr3.gaia_source). Same cone
(field 0.1 deg^2, radius 0.178 deg), same G<21 limit, same
columns, same characterization code as TRICERATOPS'
query_gaia_background. ARI Heidelberg mirror was tried first;
its TAP sync/async returned HTTP 500.

Gaia field population sanity:
- 347553469: 267 sources queried, 265 characterized, G 8.07-20.99.
- 20211783: 360 sources queried, 357 characterized, G 10.97-21.00.
Both are plausible field counts for a 0.1 deg^2 cone to G=21;
background scenarios (DTP etc.) now appear in the probs.

Method otherwise identical to backlog run: refined ephemerides
(347553469 P 6.74223 d, measured depth 308 ppm; 20211783
P 7.71759 d, 609 ppm), folded LC binned <=1500 pts, N=50000,
default 5x5 apertures, calc_depths on measured depth.

| TIC | FPP old | FPP new | NFPP old | NFPP new | dominant |
|---|---|---|---|---|---|
| 347553469 KEEP | 0.0234 | 0.0258 | 0.0115 | 0.0136 | TP 0.792 (PTP 0.182) |
| 20211783 | 0.0988 | 0.0957 | 0.0820 | 0.0825 | TP 0.731 (PTP 0.172) |

Bottom line: with a real Gaia background population, neither
number moves materially - 347553469 FPP 0.023->0.026,
20211783 0.099->0.096 (within Monte Carlo noise at N=50k).
The original FPPs were not meaningfully optimistic. Neither
meets validated (FPP<0.015, NFPP<0.001) or likely-planet
(NFPP<0.001) thresholds; centroids remain inconclusive/
unreliable from the backlog run. Next test if pursued: ground
photometry resolving ~10-20 arcsec + even/odd transits, not
submission. Nothing submitted externally.
