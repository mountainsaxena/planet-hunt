import json
import math
import os
from zoneinfo import ZoneInfo

import numpy as np
from astroquery.mast import Catalogs
from astropy import units as u
from astropy.coordinates import AltAz, EarthLocation, SkyCoord, get_moon, get_sun
from astropy.time import Time, TimeDelta

P = 6.43503
P2 = 2.0 * P
T0_BTJD = 1794.8330
DUR_D = 0.08
HALF = TimeDelta(DUR_D / 2.0, format="jd")
PT = ZoneInfo("America/Los_Angeles")
UTC = ZoneInfo("UTC")
BELLEVUE = EarthLocation(lat=47.640151 * u.deg, lon=-122.156116 * u.deg, height=100 * u.m)
TICS = [67765541, 67765546, 67765540]

def fetch_tic(ids):
    tab = Catalogs.query_criteria(catalog="Tic", ID=ids)
    out = {}
    for row in tab:
        d = {"ID": int(row["ID"]), "ra": float(row["ra"]), "dec": float(row["dec"])}
        for col in ["Tmag", "Teff", "rad", "plx"]:
            try:
                v = float(row[col])
            except Exception:
                v = None
            if v is not None and (v != v):
                v = None
            d[col] = v
        out[int(row["ID"])] = d
    if len(out) != len(ids):
        raise SystemExit("TIC fetch incomplete")
    return out

tic = fetch_tic(TICS)
coords = {}
info = {}
for tid in TICS:
    r = tic[tid]
    c = SkyCoord(ra=float(r["ra"]) * u.deg, dec=float(r["dec"]) * u.deg)
    coords[tid] = c
    info[tid] = {"tic": tid, "ra_deg": round(float(r["ra"]), 6), "dec_deg": round(float(r["dec"]), 6), "ra_hms": c.ra.to_string(unit=u.hour, sep=":"), "dec_dms": c.dec.to_string(sep=":"), "tmag": r.get("Tmag"), "teff": r.get("Teff"), "radius_rsolar": r.get("rad")}
    print("TIC " + str(tid) + " RA " + info[tid]["ra_hms"] + " Dec " + info[tid]["dec_dms"] + " Tmag " + str(r.get("Tmag")) + " Teff " + str(r.get("Teff")) + " R " + str(r.get("rad")))
target = coords[67765541]
seps = {}
for tid in [67765546, 67765540]:
    seps[tid] = round(float(target.separation(coords[tid]).arcsec), 1)
    print("SEP target to " + str(tid) + ": " + str(seps[tid]) + " arcsec")

t0_jd = 2457000.0 + T0_BTJD
start = Time("2026-12-10 00:00:00", scale="utc")
end = Time("2027-01-09 00:00:00", scale="utc")
n0 = int(math.ceil((start.jd - t0_jd) / P))
n1 = int(math.floor((end.jd - t0_jd) / P))
windows = []
for n in range(n0, n1 + 1):
    mid = Time(t0_jd + n * P, format="jd", scale="utc")
    ing = mid - HALF
    egr = mid + HALF
    fm = AltAz(obstime=mid, location=BELLEVUE)
    fi = AltAz(obstime=ing, location=BELLEVUE)
    fe = AltAz(obstime=egr, location=BELLEVUE)
    alt_mid = float(target.transform_to(fm).alt.deg)
    alt_ing = float(target.transform_to(fi).alt.deg)
    alt_egr = float(target.transform_to(fe).alt.deg)
    sun_mid = float(get_sun(mid).transform_to(fm).alt.deg)
    sun_ing = float(get_sun(ing).transform_to(fi).alt.deg)
    sun_egr = float(get_sun(egr).transform_to(fe).alt.deg)
    moon = get_moon(mid)
    sep = float(target.separation(moon).deg)
    sun_c = get_sun(mid)
    elong = float(sun_c.separation(moon).deg)
    illum = (1.0 - math.cos(math.radians(elong))) / 2.0
    dark_mid = sun_mid < -18.0
    full_dark = (sun_ing < -18.0) and (sun_mid < -18.0) and (sun_egr < -18.0)
    score = 0
    if full_dark:
        score += 3
    if dark_mid:
        score += 2
    if alt_mid >= 40.0:
        score += 2
    elif alt_mid >= 30.0:
        score += 1
    if illum < 0.5:
        score += 1
    if sep > 60.0:
        score += 1
    parity = "EVEN" if n % 2 == 0 else "ODD"
    windows.append({
        "epoch": n,
        "parity": parity,
        "mid_utc": mid.to_datetime(timezone=UTC).strftime("%Y-%m-%d %H:%M"),
        "mid_pt": mid.to_datetime(timezone=PT).strftime("%Y-%m-%d %H:%M %Z"),
        "ingress_pt": ing.to_datetime(timezone=PT).strftime("%Y-%m-%d %H:%M"),
        "egress_pt": egr.to_datetime(timezone=PT).strftime("%Y-%m-%d %H:%M"),
        "alt_mid_deg": round(alt_mid, 1),
        "alt_ingress_deg": round(alt_ing, 1),
        "alt_egress_deg": round(alt_egr, 1),
        "sun_alt_mid_deg": round(sun_mid, 1),
        "sun_alt_ingress_deg": round(sun_ing, 1),
        "sun_alt_egress_deg": round(sun_egr, 1),
        "dark_mid": bool(dark_mid),
        "full_transit_dark": bool(full_dark),
        "moon_illum": round(illum, 2),
        "moon_sep_deg": round(sep, 1),
        "score": score,
    })

ranked = sorted(windows, key=lambda w: (w["score"], w["alt_mid_deg"]), reverse=True)
top = ranked[:3]
parities = set(w["parity"] for w in top)
if len(parities) < 2:
    missing = "ODD" if "ODD" not in parities else "EVEN"
    best_missing = [w for w in ranked if w["parity"] == missing][0]
    top[-1] = best_missing
    top = sorted(top, key=lambda w: (w["score"], w["alt_mid_deg"]), reverse=True)

os.makedirs("runs/followup", exist_ok=True)
with open("runs/followup/transit_windows_67765541.json", "w") as f:
    json.dump({"target": info[67765541], "neighbours": [dict(info[67765546], sep_arcsec=seps[67765546]), dict(info[67765540], sep_arcsec=seps[67765540])], "ephemeris": {"period_d": P, "t0_btjd": T0_BTJD, "t0_jd": t0_jd, "duration_d": DUR_D, "depth_ppm": 819}, "windows": windows, "top_windows": top}, f, indent=2)

L = []
L.append("# Ground follow-up transit windows - TIC 67765541")
L.append("")
L.append("Purpose: settle the centroid vs TRICERATOPS disagreement. Centroid says the signal is on-target (3.7 +/- 5.9 arcsec, runs/centroid-checks/). TRICERATOPS says likely false positive (FPP 0.988, NFPP 0.987, runs/validation/), with the signal most likely a nearby eclipsing binary at twice the period on TIC 67765546 (69 arcsec away, prob 0.889) or TIC 67765540 (53 arcsec away, prob 0.063). A ground-based transit observation with a telescope that resolves 50-70 arcsec decides it: dip on the target kills the binary story, dip on a neighbour kills the planet.")
L.append("")
L.append("## Ephemeris")
L.append("")
L.append("- Period P = 6.43503 d, t0 = 1794.8330 BTJD (JD 2458794.8330), transit duration 1.92 h, depth 819 ppm.")
L.append("- Under the NEBx2P hypothesis the true binary period is 12.87006 d, so alternate 6.435 d events are the primary and secondary eclipses of the binary and may differ in depth. Epochs are labelled EVEN or ODD counting from t0: EVEN epochs are the binary primary eclipses, ODD epochs the secondary eclipses (assuming t0 is a primary). Observing one window of each parity is what distinguishes the hypotheses.")
L.append("- The 12.87 d primary-eclipse times are exactly the EVEN-epoch times in the table below; the secondary eclipses are the ODD-epoch times. No separate schedule is needed.")
L.append("- Timing caveat: t0 is from 2019 and these windows are ~400 epochs later, so period uncertainty accumulates. Treat mid-transit times as predictions with of order an hour of uncertainty and cover extra baseline on both sides.")
L.append("")
L.append("## Coordinates (TIC via MAST)")
L.append("")
L.append("| TIC | RA | Dec | Tmag | Teff (K) | R (R_sun) | sep from target |")
L.append("|---|---|---|---|---|---|---|")
L.append("| 67765541 (target) | " + info[67765541]["ra_hms"] + " | " + info[67765541]["dec_dms"] + " | " + str(info[67765541]["tmag"]) + " | " + str(info[67765541]["teff"]) + " | " + str(info[67765541]["radius_rsolar"]) + " | - |")
L.append("| 67765546 (NEBx2P) | " + info[67765546]["ra_hms"] + " | " + info[67765546]["dec_dms"] + " | " + str(info[67765546]["tmag"]) + " | " + str(info[67765546]["teff"]) + " | " + str(info[67765546]["radius_rsolar"]) + " | " + str(seps[67765546]) + " arcsec |")
L.append("| 67765540 (NEB) | " + info[67765540]["ra_hms"] + " | " + info[67765540]["dec_dms"] + " | " + str(info[67765540]["tmag"]) + " | " + str(info[67765540]["teff"]) + " | " + str(info[67765540]["radius_rsolar"]) + " | " + str(seps[67765540]) + " arcsec |")
L.append("")
L.append("## Best windows (next 30 days from Dec 10, 2026, Bellevue WA)")
L.append("")
L.append("Ranked by full transit in astronomical darkness, target altitude, and moon conditions. At least one EVEN and one ODD window are included by construction.")
L.append("")
L.append("| rank | epoch | parity | mid-transit (PT) | ingress-egress (PT) | alt at mid | darkness | moon illum | moon sep |")
L.append("|---|---|---|---|---|---|---|---|---|")
for i, w in enumerate(top):
    dark = "full transit dark" if w["full_transit_dark"] else ("mid dark" if w["dark_mid"] else "daylight/twilight")
    L.append("| " + str(i + 1) + " | " + str(w["epoch"]) + " | " + w["parity"] + " | " + w["mid_pt"] + " | " + w["ingress_pt"] + " - " + w["egress_pt"] + " | " + str(w["alt_mid_deg"]) + " deg | " + dark + " | " + str(w["moon_illum"]) + " | " + str(w["moon_sep_deg"]) + " deg |")
L.append("")
L.append("## All windows, Dec 10 2026 - Jan 9 2027")
L.append("")
L.append("| epoch | parity | mid-transit (PT) | mid (UTC) | ingress-egress (PT) | alt mid | alt in-egr | sun alt mid | dark? | moon illum | moon sep |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for w in windows:
    dark = "full" if w["full_transit_dark"] else ("mid" if w["dark_mid"] else "no")
    L.append("| " + str(w["epoch"]) + " | " + w["parity"] + " | " + w["mid_pt"] + " | " + w["mid_utc"] + " | " + w["ingress_pt"] + " - " + w["egress_pt"] + " | " + str(w["alt_mid_deg"]) + " | " + str(w["alt_ingress_deg"]) + "/" + str(w["alt_egress_deg"]) + " | " + str(w["sun_alt_mid_deg"]) + " | " + dark + " | " + str(w["moon_illum"]) + " | " + str(w["moon_sep_deg"]) + " |")
L.append("")
L.append("## What telescope is needed")
L.append("")
L.append("Any 1-m class telescope, or a small telescope with a decent camera, that resolves 50-70 arcsec and can do differential photometry at the ~0.1 percent level on a Tmag 10.97 star. The Unistellar Odyssey cannot do this observation: the dip is 819 ppm and the Odyssey photometry floor is around 1 percent, about twelve times too shallow, so a non-detection from the Odyssey would prove nothing. The Odyssey is only useful for a deep field image of the host star and neighbours.")
L.append("")
L.append("## Notes")
L.append("")
L.append("- Altitudes are for Bellevue, WA (47.640151 N, 122.156116 W). Astronomical darkness means Sun altitude below -18 deg.")
L.append("- Weather is not assessed here; December in Bellevue is often cloudy, so treat the ranked windows as a shortlist and take the first clear one of each parity.")
L.append("- If the dip is seen on the target in both parities, the NEBx2P story is wrong and the candidate is back in play. If the dip is on 67765546 or 67765540, the candidate is dead. A depth difference between EVEN and ODD windows also points to the binary.")
with open("runs/followup/transit_windows_67765541.md", "w") as f:
    f.write("\n".join(L) + "\n")
print("WINDOWS: " + str(len(windows)) + " epochs " + str(n0) + " to " + str(n1))
for i, w in enumerate(top):
    print("TOP" + str(i + 1) + ": epoch " + str(w["epoch"]) + " " + w["parity"] + " mid PT " + w["mid_pt"] + " alt " + str(w["alt_mid_deg"]) + " dark_mid " + str(w["dark_mid"]) + " full_dark " + str(w["full_transit_dark"]) + " moon " + str(w["moon_illum"]) + " sep " + str(w["moon_sep_deg"]))
