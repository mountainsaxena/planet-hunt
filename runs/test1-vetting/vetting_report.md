# Test 1 vetting report

Section 5 vetting of the 7 geometrically plausible Test 1 passes. A survivor is a candidate for further follow-up, never a discovery.

Final run. Earlier runs found and fixed four bugs in the vetting code itself: the sector phase offset used fixed 50-bin folds that dilute short transits at long periods; the TIC catalog reply is a VOTable, not CSV; the NASA Exoplanet Archive TAP rejects uppercase parameter names and the TOI table has no 'disposition' column (it is tfopwg_disp) while ps.tic_id is VARCHAR; and per-transit re-centring picked the single deepest point, which is a noise outlier for shallow transits. The missing-transit test is noise-aware, a V-shaped fold needs the triangle to actually fit better, and the shallow-transit test compares each transit with its own sector's depth.

## Summary

| TIC | P (d) | Depth (ppm) | Shape | Secondary | Transits | Rp (R_earth) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 238487061 | 2.5196 | 4669 | V | 127 ppm / 0.3949975473010255σ | 43 (7 missing) | 13.8 | UNCERTAIN |
| 346927081 | 0.7631 | 480 | U | -34 ppm / -0.5197029872109306σ | 258 (71 missing) | 42.8 | REJECT |
| 324842897 | 7.7129 | 3717 | U | 217 ppm / 0.8977883173122952σ | 15 (4 missing) | 611.9 | REJECT |
| 238560388 | 0.5981 | 849 | U | -120 ppm / -0.9072713277682867σ | 198 (56 missing) | 25.6 | REJECT |
| 114684259 | 7.0892 | 2890 | U | 361 ppm / 0.5809199775170159σ | 16 (3 missing) | 10.1 | UNCERTAIN |
| 246904264 | 9.2960 | 478 | U | 9 ppm / 0.2581812823662545σ | 11 (2 missing) | 1.8 | REJECT |
| 157019050 | 4.0908 | 468 | U | 21 ppm / 0.3284884681545715σ | 12 (0 missing) | 22.6 | REJECT |

## Catalog re-check

TOI matches: none
Confirmed-planet matches: none
CTOI matches: none
Query errors: none

## TIC 238487061 — UNCERTAIN

Pilot: P=2.5196 d, depth=4669 ppm, duration=1.92 h, combined SNR=41.8, sectors=[43, 44, 45, 71, 72], best sector=43.
Re-run reproduced: True ().
Fold shape: V (fitted width 1.92 h, centre/shoulder ratio 1.9245578673246069, box chi2 92.55587768467468 vs triangle 114.77070333687305).
Secondary eclipse (best sector): 127.19196234056707 ppm at 0.3949975473010255 sigma; all-sector median 145.53754695789678 ppm, max SNR 3.6939565630210347.
Transits measured: 43 across sectors [43, 44, 45, 71, 72]; median depth 3517.1168573365776 ppm (median per-transit SE 867.6393679212877 ppm), std 2562.979338852609 ppm, naive missing count 7, flares 0, ramps 0; odd median 3977.979029137102 ppm, even median 3387.8153144139 ppm.
Shallow transits vs own sector depth: 3 of 34 well-measured transits >3 sigma shallow.
Stellar: Teff=8536.0 K, log g=4.229939937591553, R=1.8546099662780762 R_sun, M=2.130000114440918 M_sun, contratio=0.29125797748565674; implied Rp=13.838828604021183 R_earth; expected central duration 3.5605734153999693 h (measured/expected 0.5392389865339487).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_238487061_fold.png, plots/tic_238487061_transits.png.
Verdict: **UNCERTAIN** — fold centre deeper than shoulders (ratio 1.9245578673246069) but the box fit is not worse than the triangle -- shape not decisive; 2 of 42 well-measured transits shallow vs median 3517 ppm; crowded aperture (contratio 0.29).

## TIC 346927081 — REJECT

Pilot: P=0.7631 d, depth=480 ppm, duration=1.92 h, combined SNR=36.3, sectors=[17, 18, 24, 57, 58, 77, 78, 84, 85], best sector=18.
Re-run reproduced: True ().
Fold shape: U (fitted width 1.92 h, centre/shoulder ratio 0.9367288421517976, box chi2 31.288840519931984 vs triangle 42.055760673947084).
Secondary eclipse (best sector): -34.34103117561094 ppm at -0.5197029872109306 sigma; all-sector median -43.96730307065777 ppm, max SNR 1.672310172478418.
Transits measured: 258 across sectors [17, 18, 24, 57, 58, 77, 78, 84, 85]; median depth 241.372684581076 ppm (median per-transit SE 189.89369695853483 ppm), std 358.63873542019843 ppm, naive missing count 71, flares 0, ramps 0; odd median 219.32692531878573 ppm, even median 261.2695191126502 ppm.
Shallow transits vs own sector depth: 2 of 19 well-measured transits >3 sigma shallow.
Stellar: Teff=4680.0 K, log g=None, R=17.882699966430664 R_sun, M=None M_sun, contratio=None; implied Rp=42.79377948666619 R_earth; expected central duration None h (measured/expected None).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_346927081_fold.png, plots/tic_346927081_transits.png.
Verdict: **REJECT** — implied radius 42.8 R_earth exceeds 2 R_jup; per-transit depths too noisy to judge individually (median SE 190 ppm vs median depth 241 ppm).

## TIC 324842897 — REJECT

Pilot: P=7.7129 d, depth=3717 ppm, duration=0.96 h, combined SNR=32.1, sectors=[10, 11, 37, 38, 64, 99, 100], best sector=100.
Re-run reproduced: True ().
Fold shape: U (fitted width 2.88 h, centre/shoulder ratio 0.9118835066039623, box chi2 96.3730121750856 vs triangle 115.1857902107835).
Secondary eclipse (best sector): 217.15621662954376 ppm at 0.8977883173122952 sigma; all-sector median -9.262941249810197 ppm, max SNR 1.1475342407399733.
Transits measured: 15 across sectors [37, 38, 64, 99, 100]; median depth 1663.72500846812 ppm (median per-transit SE 1305.2843517199856 ppm), std 2000.214582941911 ppm, naive missing count 4, flares 0, ramps 0; odd median 678.67238866548 ppm, even median 2272.3001010503394 ppm.
Shallow transits vs own sector depth: 5 of 9 well-measured transits >3 sigma shallow.
Stellar: Teff=4061.0 K, log g=None, R=91.91549682617188 R_sun, M=None M_sun, contratio=None; implied Rp=611.9071052008954 R_earth; expected central duration None h (measured/expected None).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_324842897_fold.png, plots/tic_324842897_transits.png.
Verdict: **REJECT** — 5 of 9 well-measured transits are >3 sigma shallower than their own sector's depth -- the dip does not repeat every orbit; implied radius 611.9 R_earth exceeds 2 R_jup; per-transit depths too noisy to judge individually (median SE 1305 ppm vs median depth 1664 ppm).

## TIC 238560388 — REJECT

Pilot: P=0.5981 d, depth=849 ppm, duration=0.96 h, combined SNR=22.2, sectors=[43, 44, 45, 71, 72], best sector=43.
Re-run reproduced: True ().
Fold shape: U (fitted width 0.96 h, centre/shoulder ratio 1.040384123691709, box chi2 27.381116268022403 vs triangle 39.42745639577872).
Secondary eclipse (best sector): -120.08692613196814 ppm at -0.9072713277682867 sigma; all-sector median -203.1408405602786 ppm, max SNR -0.9072713277682867.
Transits measured: 198 across sectors [43, 44, 45, 71, 72]; median depth 744.5650766907952 ppm (median per-transit SE 782.1639617640285 ppm), std 1108.2431968074338 ppm, naive missing count 56, flares 1, ramps 9; odd median 800.6445309468036 ppm, even median 725.1282187633046 ppm.
Shallow transits vs own sector depth: 0 of 0 well-measured transits >3 sigma shallow.
Stellar: Teff=9746.0 K, log g=None, R=8.041939735412598 R_sun, M=None M_sun, contratio=None; implied Rp=25.58827131226371 R_earth; expected central duration None h (measured/expected None).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_238560388_fold.png, plots/tic_238560388_transits.png.
Verdict: **REJECT** — implied radius 25.6 R_earth exceeds 2 R_jup; per-transit depths too noisy to judge individually (median SE 782 ppm vs median depth 745 ppm); flare(s) inside raw transit windows; ramp(s) in raw transit windows.

## TIC 114684259 — UNCERTAIN

Pilot: P=7.0892 d, depth=2890 ppm, duration=0.96 h, combined SNR=21.0, sectors=[43, 44, 45, 71, 72], best sector=45.
Re-run reproduced: True ().
Fold shape: U (fitted width 1.44 h, centre/shoulder ratio 0.519503936326194, box chi2 37.02653206259118 vs triangle 66.50626533551853).
Secondary eclipse (best sector): 360.89298733832374 ppm at 0.5809199775170159 sigma; all-sector median 534.7752446592801 ppm, max SNR 2.591139650060042.
Transits measured: 16 across sectors [43, 44, 45, 71, 72]; median depth 1207.213382005301 ppm (median per-transit SE 910.8645412045084 ppm), std 1370.56134898348 ppm, naive missing count 3, flares 0, ramps 1; odd median 1207.213382005301 ppm, even median 1326.7139711035102 ppm.
Shallow transits vs own sector depth: 1 of 12 well-measured transits >3 sigma shallow.
Stellar: Teff=6533.0 K, log g=4.098879814147949, R=1.7150499820709229 R_sun, M=1.347000002861023 M_sun, contratio=1.0926038026809692; implied Rp=10.068976876225989 R_earth; expected central duration 5.415487936706901 h (measured/expected 0.17726934511163653).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_114684259_fold.png, plots/tic_114684259_transits.png.
Verdict: **UNCERTAIN** — per-transit depths too noisy to judge individually (median SE 911 ppm vs median depth 1207 ppm); ramp(s) in raw transit windows; crowded aperture (contratio 1.09); measured duration 18% of the central-transit expectation (grazing or small star).

## TIC 246904264 — REJECT

Pilot: P=9.2960 d, depth=478 ppm, duration=3.84 h, combined SNR=18.6, sectors=[5, 32, 98, 109], best sector=32.
Re-run reproduced: True ().
Fold shape: U (fitted width 3.84 h, centre/shoulder ratio 0.5232908245780972, box chi2 417.5881621557123 vs triangle 473.6413545766052).
Secondary eclipse (best sector): 8.8450946449381 ppm at 0.2581812823662545 sigma; all-sector median 17.801540114104064 ppm, max SNR 0.6571468237491652.
Transits measured: 11 across sectors [5, 32, 98, 109]; median depth 106.6716950531843 ppm (median per-transit SE 62.62899663451858 ppm), std 183.33468284931988 ppm, naive missing count 2, flares 0, ramps 0; odd median 116.56679230181987 ppm, even median 106.6716950531843 ppm.
Shallow transits vs own sector depth: 6 of 11 well-measured transits >3 sigma shallow.
Stellar: Teff=4669.0 K, log g=4.542300224304199, R=0.7629539966583252 R_sun, M=0.7400000095367432 M_sun, contratio=0.003793847979977727; implied Rp=1.821448294287795 R_earth; expected central duration 3.2196227286391386 h (measured/expected 1.1926863249667394).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_246904264_fold.png, plots/tic_246904264_transits.png.
Verdict: **REJECT** — 6 of 11 well-measured transits are >3 sigma shallower than their own sector's depth -- the dip does not repeat every orbit; per-transit depths too noisy to judge individually (median SE 63 ppm vs median depth 107 ppm).

## TIC 157019050 — REJECT

Pilot: P=4.0908 d, depth=468 ppm, duration=3.84 h, combined SNR=13.8, sectors=[22, 49], best sector=49.
Re-run reproduced: True ().
Fold shape: U (fitted width 5.76 h, centre/shoulder ratio 0.9460862963186393, box chi2 125.26008914683496 vs triangle 138.76034590735006).
Secondary eclipse (best sector): 21.4927486630323 ppm at 0.3284884681545715 sigma; all-sector median -24.17468005788681 ppm, max SNR 0.3284884681545715.
Transits measured: 12 across sectors [22, 49]; median depth 326.53825063289065 ppm (median per-transit SE 151.05783333570855 ppm), std 282.6086314101268 ppm, naive missing count 0, flares 1, ramps 2; odd median 222.15780963802388 ppm, even median 448.214205682973 ppm.
Shallow transits vs own sector depth: 0 of 10 well-measured transits >3 sigma shallow.
Stellar: Teff=5112.0 K, log g=None, R=9.568429946899414 R_sun, M=None M_sun, contratio=None; implied Rp=22.60170719380455 R_earth; expected central duration None h (measured/expected None).
Catalog: {'toi': [], 'confirmed': [], 'ctoi': [], 'errors': []}.
Plots: plots/tic_157019050_fold.png, plots/tic_157019050_transits.png.
Verdict: **REJECT** — implied radius 22.6 R_earth exceeds 2 R_jup; flare(s) inside raw transit windows; ramp(s) in raw transit windows.
