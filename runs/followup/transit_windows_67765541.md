# Ground follow-up transit windows - TIC 67765541

Purpose: settle the centroid vs TRICERATOPS disagreement. Centroid says the signal is on-target (3.7 +/- 5.9 arcsec, runs/centroid-checks/). TRICERATOPS says likely false positive (FPP 0.988, NFPP 0.987, runs/validation/), with the signal most likely a nearby eclipsing binary at twice the period on TIC 67765546 (69 arcsec away, prob 0.889) or TIC 67765540 (53 arcsec away, prob 0.063). A ground-based transit observation with a telescope that resolves 50-70 arcsec decides it: dip on the target kills the binary story, dip on a neighbour kills the planet.

## Ephemeris

- Period P = 6.43503 d, t0 = 1794.8330 BTJD (JD 2458794.8330), transit duration 1.92 h, depth 819 ppm.
- Under the NEBx2P hypothesis the true binary period is 12.87006 d, so alternate 6.435 d events are the primary and secondary eclipses of the binary and may differ in depth. Epochs are labelled EVEN or ODD counting from t0: EVEN epochs are the binary primary eclipses, ODD epochs the secondary eclipses (assuming t0 is a primary). Observing one window of each parity is what distinguishes the hypotheses.
- The 12.87 d primary-eclipse times are exactly the EVEN-epoch times in the table below; the secondary eclipses are the ODD-epoch times. No separate schedule is needed.
- Timing caveat: t0 is from 2019 and these windows are ~400 epochs later, so period uncertainty accumulates. Treat mid-transit times as predictions with of order an hour of uncertainty and cover extra baseline on both sides.

## Coordinates (TIC via MAST)

| TIC | RA | Dec | Tmag | Teff (K) | R (R_sun) | sep from target |
|---|---|---|---|---|---|---|
| 67765541 (target) | 2:54:36.00047237 | 38:38:08.1400528 | 10.9705 | 5096.0 | 0.867314 | - |
| 67765546 (NEBx2P) | 2:54:30.60519509 | 38:38:36.57841578 | 14.0296 | 4671.0 | 10.0168 | 69.3 arcsec |
| 67765540 (NEB) | 2:54:31.62877891 | 38:37:56.14537361 | 13.1537 | 4553.0 | 15.1885 | 52.6 arcsec |

## Best windows (next 30 days from Dec 10, 2026, Bellevue WA)

Ranked by full transit in astronomical darkness, target altitude, and moon conditions. At least one EVEN and one ODD window are included by construction.

| rank | epoch | parity | mid-transit (PT) | ingress-egress (PT) | alt at mid | darkness | moon illum | moon sep |
|---|---|---|---|---|---|---|---|---|
| 1 | 407 | ODD | 2027-01-08 01:21 PST | 2027-01-08 00:24 - 2027-01-08 02:19 | 32.4 deg | full transit dark | 0.0 | 57.5 deg |
| 2 | 405 | ODD | 2026-12-26 04:29 PST | 2026-12-26 03:31 - 2026-12-26 05:26 | 13.4 deg | full transit dark | 0.91 | 45.9 deg |
| 3 | 404 | EVEN | 2026-12-19 18:02 PST | 2026-12-19 17:04 - 2026-12-19 19:00 | 55.2 deg | daylight/twilight | 0.79 | 40.1 deg |

## All windows, Dec 10 2026 - Jan 9 2027

| epoch | parity | mid-transit (PT) | mid (UTC) | ingress-egress (PT) | alt mid | alt in-egr | sun alt mid | dark? | moon illum | moon sep |
|---|---|---|---|---|---|---|---|---|---|---|
| 403 | ODD | 2026-12-13 07:36 PST | 2026-12-13 15:36 | 2026-12-13 06:38 - 2026-12-13 08:33 | 0.4 | 5.0/-2.5 | -2.6 | no | 0.18 | 34.8 |
| 404 | EVEN | 2026-12-19 18:02 PST | 2026-12-20 02:02 | 2026-12-19 17:04 - 2026-12-19 19:00 | 55.2 | 45.6/64.9 | -16.5 | no | 0.79 | 40.1 |
| 405 | ODD | 2026-12-26 04:29 PST | 2026-12-26 12:29 | 2026-12-26 03:31 - 2026-12-26 05:26 | 13.4 | 20.9/7.0 | -33.7 | full | 0.91 | 45.9 |
| 406 | EVEN | 2027-01-01 14:55 PST | 2027-01-01 22:55 | 2027-01-01 13:57 - 2027-01-01 15:53 | 33.0 | 24.4/42.2 | 10.5 | no | 0.29 | 51.7 |
| 407 | ODD | 2027-01-08 01:21 PST | 2027-01-08 09:21 | 2027-01-08 00:24 - 2027-01-08 02:19 | 32.4 | 41.6/23.8 | -61.3 | full | 0.0 | 57.5 |

## What telescope is needed

Any 1-m class telescope, or a small telescope with a decent camera, that resolves 50-70 arcsec and can do differential photometry at the ~0.1 percent level on a Tmag 10.97 star. The Unistellar Odyssey cannot do this observation: the dip is 819 ppm and the Odyssey photometry floor is around 1 percent, about twelve times too shallow, so a non-detection from the Odyssey would prove nothing. The Odyssey is only useful for a deep field image of the host star and neighbours.

## Notes

- Altitudes are for Bellevue, WA (47.640151 N, 122.156116 W). Astronomical darkness means Sun altitude below -18 deg.
- Weather is not assessed here; December in Bellevue is often cloudy, so treat the ranked windows as a shortlist and take the first clear one of each parity.
- If the dip is seen on the target in both parities, the NEBx2P story is wrong and the candidate is back in play. If the dip is on 67765546 or 67765540, the candidate is dead. A depth difference between EVEN and ODD windows also points to the binary.
