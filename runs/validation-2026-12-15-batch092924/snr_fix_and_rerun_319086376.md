# Summed-SNR fix + TIC 319086376 rerun (2026-12-15)

## Pipeline fix
combined_bls_power summed per-sector BLS SNRs linearly, inflating
multi-sector SNR by up to sqrt(N). Now combine_sector_snrs combines in
quadrature, clipping negative per-sector SNRs to zero first (squaring must
not turn a negative fluctuation into evidence). TIC 319086376: 5.20+5.32
summed 10.2 -> 7.44 quadrature (coherent fit SNR was 3.6-5.1, so even
quadrature is an upper bound absent phase coherence).

Thresholds: pass gate combined SNR >= 7 kept (coherent scale; pass already
requires >=2 sectors SNR>5, i.e. quadrature >7.1, so no historical pass
flips). UNCERTAIN alert gate recalibrated 20 summed -> 10 quadrature:
historical alerts median quadrature ~13.3 (approx from per-sector narrow
SNRs), only 4/50 below 10, preserving roughly the same alert rate.

Impact (3,361 unique searched, quadrature approx from per-sector SNRs):
pass median SNR 28.8 summed -> 14.1 quadrature, 0/220 below gate 7;
watch median 21.7 -> 11.5, 48/760 below 7 (watch does not require the
combined gate except one branch, so few verdict flips expected);
priority top-40 among passes: 36/40 overlap, 4 entrants
(114889000, 282199375, 415617039, 249310767) -- ranking now favors
concentrated strong sectors over many weak ones. Existing alerts/ledger
keep their summed values (historical record); new batches use quadrature.

## TRICERATOPS rerun TIC 319086376
Refit ephemeris P=6.554204 d, t0=2232.4425, D=0.09225 d; median fold depth
722 ppm at this ephemeris (vs 1049 at refined-grid ephemeris). In-transit
folded level shifted to each target depth, noise preserved, default 5x5
apertures, N=50k. Neighbor TIC 319086381 (14.2 arcsec, G=13.25,
R=13.8 Rsun evolved) is in the scene; its total scenario probability:

| depth ppm | FPP | NFPP | neighbor prob | TP |
|---|---|---|---|---|
| 620 | 0.127 | 0.060 | 0.030 | 0.708 |
| 690 | 0.086 | 0.034 | 0.010 | 0.746 |
| 760 | 0.076 | 0.026 | 0.0033 | 0.742 |
| 1049 (control) | 0.068 | 0.017 | ~0 | 0.747 |

FPP stays <0.15 across 620-760 ppm but depth is <800 ppm, so the spend
trigger (FPP<0.15 AND depth>800) is NOT met. Original FPP 0.054 superseded
by 0.076-0.127 at corrected depths.

## TGLC/TARS cross-check (refit ephemeris, LS box depth)
- TARS s7: 543 +/- 661 ppm (median fold 469); s34: 428 +/- 245 ppm (median 309)
- TGLC s7 only (no s34 product): LS -186 +/- 346 ppm (median fold 463)
Independent reductions give shallower, low-significance depths -- no strong
confirmation; consistent with corrected 620-760 ppm being an upper range.
