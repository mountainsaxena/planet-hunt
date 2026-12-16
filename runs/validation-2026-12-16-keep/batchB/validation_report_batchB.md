# Planet hunt KEEP validation — batch B (2026-12-16)

TICs 213005629, 414027683, 178006583 (KEEP vetting, previously unvalidated).
Method (Dec 14): refine period/t0 across all sectors first (median-fold grid,
`run_validation_batch092924.refine_ephemeris`), measured folded depth, then
least-squares box fits on pipeline-flattened light curves for honest depth /
coherent SNR / odd-even / secondary / per-sector depths (errors scaled by
chi2/dof), TPF difference-image centroid at the refined ephemeris
(`run_centroid_checks.run_one`), TRICERATOPS (N=50000, default 5x5 apertures —
no SPOC 2-min apertures for these FFI targets; ESA Gaia probe OK, native Gaia
background) at the LS depth, TOI/CTOI/SPOC catalog check, Gaia DR3 neighbours
(GAVO TAP mirror). Quadrature SNR = sqrt(sum of per-sector LS SNR^2).
Spend trigger (Sonam, Dec 15): FPP < 0.15 AND measured depth > 800 ppm.
Nothing spent, nothing submitted. The 24x7 search loop was not touched
(same pid throughout).

## Verdict up front: none validated, none meets the spend trigger — do not book

| TIC | RA / Dec (deg) | Tmag | sectors | P refined (d) | depth pipe/med/LS (ppm) | coherent / quad SNR | odd/even LS (ppm) | secondary (ppm) | centroid | FPP / NFPP / TP | spend? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 213005629 | 10.2771 / -1.4807 | 11.89 | 42,43,70 | 7.270990 | 1652 / 946 / 596+-139 | 4.3 / 5.5 | 570 / 627 (0.2 sigma) | -291+-165 | ON-TARGET nominal 6.1+-6.6" (weak, see below) | 1.000 / ~0 / ~0 | NO |
| 414027683 | 336.7820 / +59.5162 | 9.53 | 16,17,24,57 | 6.120865 | 447 / 168 / 72+-27 | 2.7 / 2.8 | 108 / 49 (1.1 sigma) | 31+-24 | ON-TARGET nominal 1.3+-4.2" (meaningless, see below) | 0.554 / 0.260 / 0.357 | NO |
| 178006583 | 113.2616 / -1.7828 | 10.10 | 7,34 | 3.144356 | 244 / 214 / 211+-31 | 6.9 / 6.8 | 219 / 202 (0.3 sigma) | -24+-31 | INCONCLUSIVE 12.5+-7.6" (1.6 sigma) | 0.152 / 0.134 / 0.679 | NO |

Catalog: zero hits for all three in TOI (repo copy toi-2026-12-08, 7,841;
a fresh ExoFOP pull timed out Dec 16, so TOI is as of Dec 8), CTOI
(ctoi-2026-12-16, 4,936), and SPOC TCE list (68,793).

## TIC 213005629 — background eclipsing binary scenario; killed

RA 10.277089, Dec -1.480723 (0h41m06.5s, -1d28'50.6"), Tmag 11.893,
Teff 4720 K, R 0.72 Rsun, contratio 0.008. Pipeline P 7.283766 d / 1652 ppm /
1.92 h / combined SNR 7.8 does not phase coherently: at the pipeline
ephemeris the LS depth is 231+-157 ppm (SNR 1.5). Refined P 7.270990 d
(dP/P -0.00175, t0 BTJD 2454.0419): median-fold depth 946 ppm, LS depth
596+-139 ppm, coherent SNR 4.3, quadrature 5.5. Per-sector LS depths are
inconsistent: S42 1546+-313 (SNR 4.9), S43 293+-242, S70 392+-202 — the
signal is largely sector-42-driven. An LS-SNR landscape scan (+-0.6% in P)
finds alias peaks up to SNR 5.0 at P 7.280488 d / 774 ppm; no alias reaches
800 ppm LS depth. Odd/even equal, no secondary (phase 0.5 is a brightening).
Duration scan peaks near the 1.92-2.88 h grid value.
Centroid: nominal ON-TARGET (6.1+-6.6", 2 sectors; S42 too few cadences),
but the TPF sector depths at the centroid t0 (corrected -0.030 d by the
fold check) are -334 ppm (S43) and +76 ppm (S70) with opposite-sign y shifts
(+10.8" / -9.5") — the difference image is noise-dominated, so ON-TARGET
carries little weight. Gaia: nearest neighbour 14.9", G 18.94, would need a
~22% eclipse (aperture flux fraction) to mimic 596 ppm; nothing bright nearby.
TRICERATOPS (37 stars): FPP 1.000, NFPP ~0, TP ~0; top scenario BEB
(background eclipsing binary) 0.9997. Spend trigger fails on both legs
(FPP ~1; LS depth 596 ppm < 800; even the optimistic median-fold 946 ppm
does not rescue an FPP of 1). Do not spend.

## TIC 414027683 — incoherent; no coherent signal survives

RA 336.781988, Dec +59.516200 (22h27m07.7s, +59d30'58.3"), Tmag 9.531,
Teff 5422 K, R 0.94 Rsun, contratio 0.044. Pipeline P 6.138164 d / 447 ppm /
3.84 h (grid cap) / SNR 10.7 collapses under coherent folding: LS depth at
the pipeline ephemeris 29+-26 ppm (SNR 1.1); at the refined P 6.120865 d
(dP/P -0.00282, near the refine-grid edge, t0 BTJD 1769.8695) median-fold
168 ppm, LS 72+-27 ppm, coherent SNR 2.7, quadrature 2.8. Per-sector LS:
S16 75+-57, S17 130+-69, S24 30+-52, S57 71+-50 — none significant alone.
The LS landscape has comparable alias peaks across +-0.6% in period (best
SNR 4.9 at the +0.495% edge, depth 118 ppm): the ephemeris is not determined;
this is consistent with per-sector BLS peaks that do not phase up. Odd/even
108/49 ppm (1.1 sigma), secondary 31+-24 ppm — no EB signature, but also no
signal to attribute. Duration scan is flat (no preferred duration).
Centroid: nominal ON-TARGET 1.3+-4.2" is meaningless — the fold check moved
t0 by -0.300 d (1.88x duration) and TPF sector depths are -141 / -314 / +62
ppm; there is no difference-image signal to locate. Crowded field: 753
TRICERATOPS stars, 265 Gaia sources within 2'; nearest relevant neighbour
10.7", G 14.77, needs only a 0.6% eclipse to mimic the 72 ppm LS depth
(~3.7% at the pipeline 447 ppm).
TRICERATOPS: FPP 0.554, NFPP 0.260, TP 0.357 (top: TP 0.357, STP 0.148,
NTP on TIC 414019879 0.093). Spend trigger fails both legs by wide margins.
Do not spend; treat the KEEP as a pipeline false alarm unless a future
sector phases up.

## TIC 178006583 — strongest of the batch, still not validated, no spend

RA 113.261587, Dec -1.782819 (7h33m02.8s, -1d46'58.1"), Tmag 10.103,
Teff 6644 K, R 1.46 Rsun, contratio 0.042. The only coherent signal here:
refined P 3.144356 d (dP/P +0.00235, t0 BTJD 1492.6734) is also the global
LS-landscape peak. Median-fold 214 ppm, LS 211+-31 ppm, coherent SNR 6.9,
quadrature 6.8; per-sector S7 201+-44 (SNR 4.6), S34 223+-45 (SNR 5.0) —
consistent depths. Odd/even 219/202 ppm (pipeline ratio 1.72 was an
ephemeris artifact), secondary -24+-31 ppm, deepest other phase 0.56 at
SNR 2.2. Caveat: duration scan keeps improving past the 3.84 h grid cap
(5.76 h: 202 ppm SNR 8.0; 6.72 h: 201 ppm SNR 8.7) — a ~6-7 h event at
P 3.14 d on a 1.46 Rsun star is long; shape/duration need a trapezoid fit
before any physical interpretation (grazing EB and blended EB remain live).
Centroid INCONCLUSIVE: 12.5+-7.6" (1.6 sigma, dx -5.4", dy +11.3"), both
sectors shifted the same way (S7 -5.2/+8.9", S34 -5.5/+12.9") at centroid
t0 corrected -0.060 d. Gaia neighbours: 11.3" G 16.06 (needs ~4% eclipse),
25.9" G 14.48 (needs ~0.9%); the offset direction does not land cleanly on
a single neighbour (nearest to the difference centroid is ~0.85-1.1 pix).
TRICERATOPS (342 stars): FPP 0.152, NFPP 0.134, TP 0.679; top TP 0.679,
PTP 0.161, NEB on TIC 178006594 0.118. FPP is just above the 0.15 trigger
leg and the depth leg fails outright (211 ppm << 800 ppm), so no spend —
a 211 ppm transit is also below practical iTelescope/Odyssey reach for a
decisive test. Keep as a watch candidate: free next steps are a trapezoid
shape fit, TESScut/TPF regression centroid at the refined ephemeris, and
re-validation if a new sector arrives.

## Next transit centers, next 14 days (refined ephemeris, PT = PST)

Formal timing uncertainties are not quoted; for 213005629 and 414027683 the
alias landscape means centers could shift by hours. 178006583's ephemeris is
the landscape global peak but still conditional on two sectors.

- 213005629 (P 7.270990 d): Sun Dec 20 2026 1:29pm PT; Sun Dec 27 2026 7:59pm PT.
- 414027683 (P 6.120865 d): Sun Dec 20 2026 9:16pm PT; Sun Dec 27 2026 12:10am PT.
- 178006583 (P 3.144356 d): Wed Dec 16 2026 10:27pm PT; Sun Dec 20 2026 1:55am PT;
  Wed Dec 23 2026 5:23am PT; Sat Dec 26 2026 8:51am PT; Tue Dec 29 2026 12:19pm PT.

## Files

- `run_batchB.py` — validation script (stages eph/centroid/tri/merge)
- `ephemeris_diagnostics.json`, `ephemeris_landscape.json`, `catalog_check.json`
- `centroid_results.json`, `centroid_tic_<tic>.json`, `tic_<tic>_centroid.png`
- `triceratops_results.json`, `par<i>/tic_<tic>_probs.csv`
- `run_eph.log`, `run_centroid.log`, `run_tri_par<i>.log`
