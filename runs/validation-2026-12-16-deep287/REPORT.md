# Deep EB/shape check: TIC 287226313 (2026-12-16)

RA 144.16953, Dec +50.62793 (09:36:41 +50:37:40), Tmag 9.791, V 10.203,
Gaia G 10.151, BP-RP 0.665, Teff 6327+-108 K, logg 4.210, M 1.25+-0.19 Msun,
R 1.454+-0.060 Rsun, rho 0.406+-0.086 rho_sun (0.57 g/cc), dist ~210-214 pc,
TYC 3432-00991-1. Sectors 21 (30-min FFI, 1230 pts) + 48 (10-min FFI, 2999 pts)
only -- TESScut get_sectors confirms no other sectors. PDCSAP, quality=0.
Nothing spent, booked, or submitted. Machine-readable: deep287.json,
deep287b.json, centroid287.json, physics_windows287.json,
triceratops_variants_287226313.json, gaia_neighbours.csv in this directory.

## Verdict: do NOT book. Formal spend trigger is an artifact; shape kills it

On paper it cleared Sonam trigger (FPP~0 < 0.15, LS depth 1931+-90 ppm > 800).
In reality the signal is a broad, quasi-sinusoidal, amplitude-variable
modulation of the target star itself -- rotation/pulsation/ellipsoidal-like
stellar variability, not a transit and not a classic eclipse:

1. **Duration impossible for a transit/eclipse on this star.** Folded profile
   minimum -2225 ppm, maximum plateau +600..750 ppm at phase 0.50-0.78,
   smooth ~6 h slopes each side, FWHM 8.91 h, trapezoid T14 14.7 h with
   ingress fraction 0.40 (V-shaped, no flat bottom). Expected T14 at
   P=1.547 d, a/R=4.17, k=0.044-0.051: 2.99-3.01 h at b=0, 2.6 h at b=0.5,
   1.5 h at b=0.9 (higher b only shortens). Implied circular-orbit stellar
   density from FWHM: 0.020 rho_sun vs TIC 0.406 -- factor 20 off
   (trapezoid T14: 0.008, factor 53). Rescuing duration needs an apastron
   transit with e>=0.80 (FWHM) to e>=0.92 (T14), at which point the
   phase curve/secondary behaviour below is still unexplained.
2. **Phase curve is ~20x too big and wrong-signed for a planet.** Peak-to-peak
   2964 ppm, maximum at phase ~0.57 (where secondary eclipse should be).
   Reflected light max (Ag=1) 152 ppm; thermal secondary at Teq 2191 K
   ~12 ppm, even 3000 K only ~107 ppm. No secondary eclipse: box depth at
   phase 0.5 is -831+-84 ppm (3 h) / -1173+-55 ppm (FWHM width), i.e. a
   brightening maximum, not a dip. Harmonic amplitudes at P: A1 1118,
   A2 675, A3 335 ppm (A4 ~4). A2 could be ellipsoidal only if
   M2/M1 ~0.05-0.33 (alpha-dependent), but then an eclipse/secondary
   signature and a plausible duration are still missing.
3. **Amplitude is unstable cycle to cycle.** Per-cycle harmonic-template
   scale ranges -0.13..1.48 (std 0.41 vs formal err 0.035; chi2 vs constant
   3211/32 dof). Sector 21 first-half A1 1636 ppm -> second-half 774 ppm;
   sector 48 residual scatter 1462 ppm vs 417 ppm photon noise. Extra
   low-frequency power at 6.41, 10.53, 4.58, 3.41 d (prewhitening amps
   400-900 ppm). A planet/EB eclipse does not do this; a spotted/pulsating
   F star does. If Prot=P, v_eq=47.6 km/s, plausible for this Teff.
4. **No sharp transit hides underneath.** Joint harmonic(3)+trapezoid fit:
   added trapezoid depth ~100 ppm, T14 2.4 h, delta-chi2 negligible.
   BLS on harmonic/prewhitened residuals at P: 112/88 ppm. Whatever this
   is, there is no >800 ppm U-shaped transit in the data.
5. **TRICERATOPS FPP~0 is numerically degenerate here.** Reruns at honest
   depths (1931/2644/2964 ppm) and even an exact repeat of the prior
   settings flip FPP between 0.0 and 1.0 (TP vs NEBx2P vs BEBx2P winning
   with prob ~1.0) depending on depth, ferr0, t0, and Monte Carlo seed.
   The broad shape fits no scenario; likelihoods are so peaked that one
   sampled eccentric orbit takes all. FPP from this run carries no
   information and should not be quoted for this target.

## Ephemeris and shape fits (coherent, both sectors)

- Harmonic-3 period: P = 1.5468428 +- 0.0000128 d (formal; amplitude/phase
  wander makes true phase uncertainty larger). Dip minimum at
  BTJD 2610.9785 (phase 0.0165 after prior t0 2610.9530); prior refined
  P 1.5467785 differs by 5.6 s/cycle, accumulating to ~1.8 h by Dec 2026
  epoch ~1151 -- use the harmonic ephemeris for any window, with +-1 h slack.
- Trapezoid free fit: P 1.5468422, center BTJD 2610.9796, depth 2644 ppm,
  T14 14.71 h, ingress fraction 0.405, chi2 44413. V-shape (fr=0.5):
  depth 3045 ppm, T14 15.35 h, chi2 44551. U-shape (fr=0.1): 2117 ppm,
  T14 10.31 h, chi2 47171. Box (fr=0.01): 2076 ppm, T14 8.71 h, chi2 48283.
  Harmonic-3: chi2 43626-43708 (BIC best of all models; null 73819).
  Shape is V/sinusoidal, decisively not U: delta-chi2(U - harm) ~ +3500.
- Duration scan artefact explained: narrow boxes at prior t0 sit on the
  dip slope, so depth rises with box width (54 ppm at 0.48 h to 2218 ppm
  at 5.76 h). That was the first warning sign and it is real.
- Odd/even: LS box 1942+-185 vs 1920+-95 ppm (ratio 1.01, 0.1 sigma);
  harmonic amps odd [1088,655,356] vs even [1168,701,323] ppm. No 2P EB
  signature; signal is periodic at P, not 2P (2P odd harmonics 166/66 ppm
  vs even 1127/663 ppm).
- Per-sector: LS box sector 21 1896+-122, sector 48 1895+-157 ppm;
  harmonic amps s21 [1194,633,370], s48 [1052,720,335] ppm. Same signal
  both sectors, 2 years apart, but amplitude-variable within sectors.
- Implied planet if it were a transit: k=0.044 (1931 ppm) Rp=7.0 Re;
  k=0.051 (2644 ppm) Rp=8.2 Re = 0.73 Rj; Teq 2191 K. Radius itself is
  plausible -- duration, shape, phase curve, and stability are not.

## Centroid, neighbours, catalogs

- Prior difference-image centroid: 6.6+-6.0 arcsec, inconclusive.
  Harmonic-template per-pixel regression on SPOC TPFs (this run):
  coefficient-image peak on the target pixel both sectors; centroid offset
  s21 (+4.1,-9.6) arcsec, s48 (+12.0,+1.7) arcsec, with large jackknife
  systematics from amplitude wander. No offset source at any neighbour.
- Gaia DR3 neighbours: nearest 37.3 arcsec G=20.6; only bright ones are
  87.1 arcsec G=13.89 and 91.3 arcsec G=10.97 (VARIABLE, 99 pc). TIC
  contratio 0.0020: all neighbours together contribute 0.2% of aperture
  flux, so a blended eclipse would need >100% depth. Signal is on the
  target (or an unresolved companion). Target RUWE 2.28 hints at an
  unresolved companion, consistent with ellipsoidal/binary variability
  but not required by the data.
- Catalogs (Dec 16 check, files toi-2026-12-08 / ctoi-2026-12-16 /
  exominer_ffi-2026-12-11, SPOC TCE list): zero TOI/CTOI/SPOC/ExoMiner hits.
  No known-variable hit found for TYC 3432-00991-1 in web search;
  SIMBAD/VizieR astroquery endpoints returned 404 this run.

## Windows next 2 weeks (dip center, harmonic ephemeris; FWHM 8.9 h)

Formal timing sigma at Dec 2026 ~0.35 h, plus phase-wander slack; any run
would need 10-12 h to cover dip+baseline, longer than one night at one site.

| center PST | epoch | T21 New Mexico alt -3/0/+3 h | Spain (Nerpio) alt -3/0/+3 h | moon |
|---|---|---|---|---|
| Dec 16 13:28 | 1151 | 12/-4/-4 (day) | 4/23/50 | 47%, sep 126 deg |
| **Dec 18 02:35** | 1152 | **50/72/55** | 50/23/4 (dawn) | 62%, sep 110 deg |
| Dec 19 15:43 | 1153 | -2/-6/8 (day) | 19/45/73 | 78%, sep 93 deg |
| Dec 21 04:50 | 1154 | 70/60/32 | 28/7/-1 | 91%, sep 75 deg |
| Dec 22 17:58 | 1155 | -6/5/28 | 40/68/72 | 98%, sep 56 deg |
| Dec 24 07:05 | 1156 | 65/37/11 (dawn) | 10/-1/5 | 99%, sep 40 deg |
| Dec 25 20:12 | 1157 | 2/23/51 | 63/75/49 | 93%, sep 33 deg |
| Dec 27 09:20 | 1158 | 43/16/-3 (day) | 0/2/20 | 81%, sep 39 deg |
| **Dec 28 22:27** | 1159 | **19/46/71** | 78/54/27 | 66%, sep 52 deg |
| Dec 30 11:35 | 1160 | 20/0/-6 (day) | 1/16/41 | 50%, sep 68 deg |

Best hypothetical: T21 (0.43 m, New Mexico) Dec 18 or Dec 28-29 night;
Spain Dec 25-26 has better altitude but 93% moon 33 deg away. Siding Spring
is useless (Dec +50.6 culminates ~8 deg). Cost at prior T21 pricing
(~-230 per 4 h, i.e. ~-58/h, plus .95/28-day plan): a 6 h partial
run ~-350 in points; full dip+baseline 10-12 h ~-700 and needs
two sites/longitude handoff. Target V=10.2 is photon-easy (2964 ppm p2p
would be trivially detected) -- which is exactly why spending is pointless:
ground data would only re-measure the stellar modulation TESS already
shows, and cannot turn it into a transit.

## Recommendation

**Wait / do not book. Remove from spend-trigger list.** It meets the letter
of FPP<0.15 and depth>800 ppm only because (a) LS box depth measures a
stellar-modulation dip, not a transit, and (b) TRICERATOPS FPP is degenerate
for shape-mismatched signals. Pipeline lesson worth adding as a vetting
gate before the spend trigger: folded FWHM vs expected T14 from TIC density
(flag if >2x), harmonic A1 amplitude vs box depth, and per-cycle amplitude
stability. Any one of those would have caught this for free. If Sonam wants
the astrophysics settled, free/cheap routes first: Gaia DR3 NSS/RV check
(RUWE 2.28), ASAS-SN/ZTF archival light curve for period stability, or a
single short ground run only if a future candidate needs the same setup
tested -- not as a planet validation.
