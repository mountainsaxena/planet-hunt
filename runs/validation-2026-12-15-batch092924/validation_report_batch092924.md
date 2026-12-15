# Validation — Dec 15, 2026 batch 2026-12-15T092924 UNCERTAIN x8

Batch: 410 stars (queue exhausted), 25 pass, 16 vetted, 0 KEEP, 8 UNCERTAIN,
5 new alerts (138424760, 318051423, 21749463, 138576031, 138301779) plus
3 non-alert UNCERTAIN (319086376, 174420567, 190931918). All 8 auto-validated
per Dec 14 standing instruction: period/t0 refined across sectors, measured
folded depth, refined centroid, TRICERATOPS N=50,000. Catalog: zero TOI /
CTOI / SPOC-TCE hits for all 8 (toi-2026-12-08, ctoi-2026-12-15,
spoc_tce_tics). Nothing submitted, nothing spent.

## SPEND TRIGGER HIT (numbers only): TIC 319086376
FPP 0.054, NFPP 0.022, measured depth 1049 ppm (>800), refined P 6.554043 d,
duration 1.92 h, Tmag 11.56, RA 112.786 Dec +1.065, sectors 7+34 only,
combined SNR 10.2, TP 0.78 / PTP 0.16. Caveats: centroid UNTESTABLE
(no TPF any sector, QLP-only), only 2 sectors, low SNR, was not ping-worthy
(SNR below alert floor). Next transit centers approx Dec 20 2026 10:55am PT,
Dec 27 12:13am PT, Jan 2 2027 1:31pm PT, Jan 9 2:49am PT (ephemeris from
2 sectors, timing uncertainty unquantified). Recommend TESScut centroid /
deeper check before any paid photometry decision.

| TIC | P refined | depth meas/pipe ppm | dur h | SNR | centroid | FPP | NFPP | dominant |
|---|---|---|---|---|---|---|---|---|
| 319086376 | 6.554043 | 1049/1105 | 1.92 | 10.2 | no TPF | 0.054 | 0.022 | TP 0.78 |
| 138301779 | 1.667771 | 160/438 | 3.84* | 29.8 | 9.3+/-6.3 inconcl | 0.196 | 0.146 | TP 0.63 |
| 190931918 | 0.692275 | 280/372 | 1.92 | 19.8 | 9.4+/-6.4 inconcl | 0.358 | 0.318 | TP 0.50 |
| 318051423 | 0.827780 | 2731/2052 | 0.96 | 66.9 | no TPF | 0.780 | 0.003 | EBx2P on-target 0.57 |
| 138576031 | 6.920920 | 352/776 | 3.84* | 44.5 | 10.8+/-6.7 inconcl | 0.855 | 0.854 | NTP 138576061 0.63 |
| 138424760 | 0.575119 | 3324/2459 | 0.96 | 125.7 | no TPF | 1.000 | 0.974 | NEBx2P 138424778 0.95 |
| 174420567 | 0.957268 | 3651/3375 | 1.92 | 156.8 | 12.3+/-5.1 inconcl | 1.000 | 1.000 | NEB 174420591 0.98 |
| 21749463 | 5.621802 | 682/2784 | 3.84* | 59.7 | 7.9+/-6.1 inconcl | 1.000 | 1.000 | NEBx2P 21749466 0.96 |

*3.84 h is search-grid cap, duration suspect.
None of the 5 alerts survives. Best alert is 138301779 (FPP 0.196, depth
160 ppm, below spend depth leg). High-SNR alerts 138424760/174420567 are
nearby EBs. 318051423 is likely on-target EB at 2x period (NFPP 0.003).
