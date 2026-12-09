"""Section 5 vetting for Test 1 candidates: fold shape, secondary eclipse,
raw-transit inspection, stellar parameters, catalog re-check.

Follows TEST1_PLAN.md section 5: step 2 (re-run, done by the driver via
batch.run_star), step 3 (catalog re-check) and step 4 (vet like TFOP
would, in miniature). The prior is that these are stellar variability or
eclipsing binaries SPOC already rejected; a survivor is a candidate for
further follow-up, never a discovery.
"""

import csv
import io
import math
import urllib.parse
import urllib.request

import numpy as np

MAST_TIC_TAP = "https://mast.stsci.edu/vo-tap/api/v0.1/tic/sync"
NEA_TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
EXOFOP_CTOI = "https://exofop.ipac.caltech.edu/tess/download_ctoi.php?output=csv"

RSUN_IN_REARTH = 109.2
RJUP_IN_REARTH = 11.2


def _tap_query(url, adql, timeout=120, lower=False):
    """POST an ADQL query to a TAP sync endpoint; return CSV text.

    ``lower`` sends lowercase parameter names -- the NASA Exoplanet
    Archive TAP rejects the uppercase forms with HTTP 400, while MAST
    accepts the uppercase forms.
    """
    keys = ("request", "lang", "format", "query") if lower else ("REQUEST", "LANG", "FORMAT", "QUERY")
    body = urllib.parse.urlencode(
        {keys[0]: "doQuery", keys[1]: "ADQL", keys[2]: "csv", keys[3]: adql}
    ).encode()
    req = urllib.request.Request(url, data=body)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def _parse_csv(text):
    return list(csv.DictReader(io.StringIO(text)))


def stellar_params(tic):
    """Teff, log g, radius, mass and contamination ratio from the TIC catalog.

    MAST TAP returns a VOTable even when FORMAT=csv is requested, so
    parse it with astropy instead of assuming CSV.
    """
    from astropy.io.votable import parse as _vot_parse

    body = urllib.parse.urlencode(
        {"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
         "QUERY": f"SELECT id, teff, logg, rad, mass, contratio "
                  f"FROM dbo.catalogrecord WHERE id = {int(tic)}"}
    ).encode()
    req = urllib.request.Request(MAST_TIC_TAP, data=body)
    with urllib.request.urlopen(req, timeout=120) as resp:
        raw = resp.read()
    table = _vot_parse(io.BytesIO(raw)).get_first_table().to_table()
    if len(table) == 0:
        raise RuntimeError(f"TIC {tic} not found in TIC catalog")
    row = table[0]

    def _f(key):
        v = row[key]
        try:
            fv = float(v)
            return fv if np.isfinite(fv) else None
        except (TypeError, ValueError):
            return None

    return {
        "teff_k": _f("teff"),
        "logg": _f("logg"),
        "rad_rsun": _f("rad"),
        "mass_msun": _f("mass"),
        "contratio": _f("contratio"),
    }


def catalog_recheck(tics):
    """Re-check the TOI list, confirmed-planets table and CTOI list for the
    given TICs. Returns {toi, confirmed, ctoi, errors} with one entry per
    match found."""
    ids = ",".join(str(int(t)) for t in tics)
    out = {"toi": [], "confirmed": [], "ctoi": [], "errors": []}
    # NASA Exoplanet Archive TAP requires lowercase parameter names;
    # uppercase REQUEST/LANG/FORMAT/QUERY come back HTTP 400.
    try:
        for row in _parse_csv(
            _tap_query(NEA_TAP, f"SELECT tid, toi, tfopwg_disp FROM toi WHERE tid IN ({ids})", lower=True)
        ):
            out["toi"].append(
                {"tic": int(row["tid"]), "toi": row.get("toi"), "disposition": row.get("tfopwg_disp")}
            )
    except Exception as exc:  # noqa: BLE001 - record, don't crash the batch
        out["errors"].append(f"TOI query failed: {exc}")
    try:
        # tic_id is VARCHAR in the ps table: unquoted numbers raise
        # ORA-01722 (invalid number), so quote the IDs.
        quoted = ",".join(f"'{int(t)}'" for t in tics)
        for row in _parse_csv(
            _tap_query(NEA_TAP, f"SELECT tic_id FROM ps WHERE tic_id IN ({quoted})", lower=True)
        ):
            out["confirmed"].append({"tic": int(row["tic_id"])})
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(f"confirmed-planets query failed: {exc}")
    try:
        req = urllib.request.Request(EXOFOP_CTOI)
        with urllib.request.urlopen(req, timeout=180) as resp:
            text = resp.read().decode("utf-8", "replace")
        wanted = {int(t) for t in tics}
        for row in _parse_csv(text):
            tic_raw = (row.get("TIC ID") or "").strip()
            try:
                tic = int(float(tic_raw))
            except (TypeError, ValueError):
                continue
            if tic in wanted:
                out["ctoi"].append({"tic": tic, "row": {k: v for k, v in row.items() if v}})
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(f"CTOI download failed: {exc}")
    return out


def expected_central_duration_days(period_days, rad_rsun, mass_msun):
    """Transit duration for a central (b=0), small-planet transit."""
    if not rad_rsun or not mass_msun or mass_msun <= 0:
        return None
    a_au = (mass_msun * (period_days / 365.25) ** 2) ** (1.0 / 3.0)
    rs_au = rad_rsun * 0.00465047
    return period_days / math.pi * rs_au / a_au


def implied_radius_rearth(depth_ppm, rad_rsun):
    """Planet radius implied by the depth, in Earth radii (no dilution)."""
    if not rad_rsun:
        return None
    return rad_rsun * math.sqrt(depth_ppm * 1e-6) * RSUN_IN_REARTH


def sector_fold_offset(time, flux, period, duration_days):
    """Find the phase (days within one period) of the deepest transit-like
    dip when the sector's curve is folded at ``period``.

    The global ephemeris does not stay coherent across years, so each
    sector needs its own phase offset before its individual transits can
    be located. This is a matched filter: a box of the transit width is
    slid across phase in quarter-duration steps and the most significant
    dip wins. (A fixed 50-bin fold dilutes short transits at long
    periods -- a 0.96 h transit in a 7 d period is 0.28 bins wide, so
    the dip vanishes into the bin median.) Returns
    (phase_days, depth_ppm, significance) or (None, None, best_sig) if
    no dip reaches 3 sigma.
    """
    ph = np.mod(time, period)
    step = duration_days / 4.0
    n_steps = max(8, int(round(period / step)))
    step = period / n_steps
    best_sig = 0.0
    best_phase = None
    best_depth = None
    for i in range(n_steps):
        centre = (i + 0.5) * step
        d = np.abs(ph - centre)
        d = np.minimum(d, period - d)
        inw = d < duration_days / 2.0
        outw = (d > duration_days) & (d < 3.0 * duration_days)
        if inw.sum() < 3 or outw.sum() < 10:
            continue
        depth = 1.0 - float(np.median(flux[inw])) / float(np.median(flux[outw]))
        scatter = 1.4826 * np.median(np.abs(flux[outw] - np.median(flux[outw])))
        se = scatter / math.sqrt(inw.sum())
        sig = depth / se if se > 0 else 0.0
        if sig > best_sig:
            best_sig, best_phase, best_depth = float(sig), float(centre), float(depth * 1e6)
    if best_phase is None or best_sig < 3.0:
        return None, None, float(best_sig)
    return best_phase, best_depth, best_sig


def fold_shape(flat_lc, period, t0, duration_days):
    """Fold-shape check on one sector's flattened curve.

    Scans box widths around the BLS duration (the BLS grid quantises
    durations to 0.96/1.92/3.84 h, so the true width may differ by 2x),
    then measures centre-vs-shoulder depth at the best width and compares
    a box fit with a triangle (V) fit. Returns a dict with the fitted
    width, shape ratio (+ error), fit chi-squares and a classification:
    "U" (planet-like), "V" (EB-like) or "ambiguous".
    """
    time = flat_lc.time.value
    flux = flat_lc.flux.value
    phase = ((time - t0 + 0.5 * period) % period) - 0.5 * period  # days from centre
    keep = np.abs(phase) < 3.0 * duration_days
    phase, flux = phase[keep], flux[keep]
    if len(phase) < 50:
        return {"shape": "ambiguous", "reason": "too few points in fold window"}

    # Fine bins across the window for the fits. The bin width is at
    # least twice the median cadence, so bins stay populated at 600 s
    # cadence (a duration/8 bin is narrower than one cadence there and
    # most bins come out empty).
    dt = np.median(np.diff(np.sort(time))) if len(time) > 2 else 0.0
    bin_w = max(duration_days / 8.0, 2.0 * dt)
    edges = np.arange(-3.0 * duration_days, 3.0 * duration_days + bin_w, bin_w)
    centres = 0.5 * (edges[:-1] + edges[1:])
    binned, binned_se = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        vals = flux[(phase >= lo) & (phase < hi)]
        if len(vals) >= 3:
            binned.append(float(np.median(vals)))
            binned_se.append(float(1.4826 * np.median(np.abs(vals - np.median(vals))) / math.sqrt(len(vals))))
        else:
            binned.append(np.nan)
            binned_se.append(np.nan)
    binned = np.array(binned)
    binned_se = np.array(binned_se)
    ok = np.isfinite(binned) & np.isfinite(binned_se) & (binned_se > 0)
    if ok.sum() < 8:
        return {"shape": "ambiguous", "reason": "too few populated fold bins"}
    c, f, se = centres[ok], binned[ok], binned_se[ok]

    def _box_chi2(width):
        inside = np.abs(c) < width / 2.0
        if inside.sum() < 2 or (~inside).sum() < 3:
            return np.inf, None
        depth = 1.0 - float(np.average(f[inside], weights=1.0 / se[inside] ** 2))
        model = np.where(inside, 1.0 - depth, 1.0)
        return float(np.sum(((f - model) / se) ** 2)), depth

    best = None
    for mult in (0.5, 0.75, 1.0, 1.5, 2.0, 3.0):
        chi2, depth = _box_chi2(mult * duration_days)
        if best is None or chi2 < best[0]:
            best = (chi2, mult * duration_days, depth)
    box_chi2, width, box_depth = best

    # Triangle (V) fit at the same width: depth falls linearly to zero
    # at the edges. The amplitude is fitted by weighted least squares --
    # reusing the box depth here is wrong (a V's centre is much deeper
    # than its mean depth, so the triangle was handicapped and TIC
    # 238487061's visibly V-shaped fold scored box 93 vs triangle 115).
    inside = np.abs(c) < width / 2.0
    tri_shape = np.where(inside, 1.0 - np.abs(c) / (width / 2.0), 0.0)
    wts = 1.0 / se ** 2
    tri_depth = float(np.sum(wts * tri_shape * (1.0 - f)) / np.sum(wts * tri_shape ** 2))
    tri_model = 1.0 - tri_depth * tri_shape
    tri_chi2 = float(np.sum(((f - tri_model) / se) ** 2))

    # Centre vs shoulder depths at the fitted width.
    centre_m = np.abs(c) < width / 4.0
    shoulder_m = (np.abs(c) >= width / 4.0) & (np.abs(c) < width / 2.0)
    if centre_m.sum() < 1 or shoulder_m.sum() < 1:
        return {"shape": "ambiguous", "reason": "no centre/shoulder bins at fitted width"}
    d_centre = 1.0 - float(np.average(f[centre_m], weights=1.0 / se[centre_m] ** 2))
    d_shoulder = 1.0 - float(np.average(f[shoulder_m], weights=1.0 / se[shoulder_m] ** 2))
    se_centre = float(1.0 / math.sqrt(np.sum(1.0 / se[centre_m] ** 2)))
    se_shoulder = float(1.0 / math.sqrt(np.sum(1.0 / se[shoulder_m] ** 2)))
    if d_shoulder <= 0:
        ratio, ratio_se = None, None
    else:
        ratio = d_centre / d_shoulder
        ratio_se = abs(ratio) * math.sqrt(
            (se_centre / d_centre) ** 2 + (se_shoulder / d_shoulder) ** 2
        ) if d_centre > 0 else None

    if ratio is not None and ratio < 1.3 and box_chi2 <= tri_chi2 * 1.2:
        shape = "U"
    elif (ratio is not None and ratio > 1.5) or tri_chi2 < box_chi2 * 0.7:
        shape = "V"
    else:
        shape = "ambiguous"
    return {
        "shape": shape,
        "fitted_width_hours": float(width * 24.0),
        "box_depth_ppm": float(box_depth * 1e6) if box_depth is not None else None,
        "shape_ratio": ratio,
        "shape_ratio_se": ratio_se,
        "centre_depth_ppm": float(d_centre * 1e6),
        "shoulder_depth_ppm": float(d_shoulder * 1e6),
        "box_chi2": box_chi2,
        "triangle_chi2": tri_chi2,
        "n_bins": int(ok.sum()),
    }


def secondary_eclipse(flat_lc, period, phase_offset_days, duration_days):
    """Dip depth at phase 0.5 (secondary eclipse) on one sector's flattened
    curve. ``phase_offset_days`` is the sector's own primary-transit phase
    from sector_fold_offset (days within one period). Returns depth ppm,
    its standard error and SNR; a real secondary at >= 3 sigma and a
    substantial fraction of the primary depth is EB evidence.
    """
    time = flat_lc.time.value
    flux = flat_lc.flux.value
    ph = np.mod(time, period)
    sec_centre = (phase_offset_days + 0.5 * period) % period
    d = np.abs(ph - sec_centre)
    d = np.minimum(d, period - d)  # circular distance
    inside = d < duration_days / 2.0
    outside = (d > duration_days) & (d < 3.0 * duration_days)
    if inside.sum() < 3 or outside.sum() < 10:
        return {"depth_ppm": None, "se_ppm": None, "snr": None, "n_in": int(inside.sum())}
    depth = 1.0 - float(np.median(flux[inside])) / float(np.median(flux[outside]))
    scatter = 1.4826 * np.median(np.abs(flux[outside] - np.median(flux[outside])))
    se = scatter / math.sqrt(inside.sum())
    return {
        "depth_ppm": float(depth * 1e6),
        "se_ppm": float(se * 1e6),
        "snr": float(depth / se) if se > 0 else None,
        "n_in": int(inside.sum()),
    }


def per_transit_check(collection, period, duration_days):
    """Measure every individual transit in the raw and flattened curves.

    Each sector gets its own phase offset (the ephemeris is not coherent
    across years), then every predicted transit centre is re-centred on
    the local flattened minimum and measured. Raw-curve flags catch
    flares (a flux spike in the local window) and ramps (a strong linear
    trend across the window) that flattening might hide. Returns a list
    of per-transit dicts.
    """
    from planet_hunt.search import clean_and_flatten

    results = []
    for lc in collection:
        sector = lc.meta.get("SECTOR")
        try:
            flat = clean_and_flatten(lc)
        except Exception:
            continue
        t_f = flat.time.value
        f_f = flat.flux.value
        offset, _off_depth, off_sig = sector_fold_offset(t_f, f_f, period, duration_days)
        raw = lc.remove_nans()
        t_raw = raw.time.value
        f_raw = raw.flux.value
        med_raw = np.nanmedian(f_raw)
        f_raw_n = f_raw / med_raw
        if offset is None:
            # No significant fold dip in this sector: fall back to the
            # first transit time implied by the sector's own span.
            offset = float(np.mod(t_f.min(), period))
            offset_trusted = False
        else:
            offset_trusted = True
        tmin, tmax = float(t_f.min()), float(t_f.max())
        k_min = int(math.floor((tmin - offset) / period))
        k_max = int(math.ceil((tmax - offset) / period))
        for k in range(k_min, k_max + 1):
            centre = offset + k * period
            if centre < tmin or centre > tmax:
                continue
            # Re-centre with a matched box slide, not the single deepest
            # point: for a shallow transit the deepest single point is
            # usually a noise outlier, and it drags the window off the
            # real transit (in run 2 this diluted TIC 246904264's
            # per-transit depths from ~478 ppm to a 54 ppm median).
            search = np.abs(t_f - centre) < 0.5 * duration_days
            if search.sum() >= 5:
                tt = t_f[search]
                ff = f_f[search]
                best_c = centre
                best_m = np.inf
                for off in np.arange(-0.5, 0.5 + 1e-9, 0.125) * duration_days:
                    m2 = np.abs(tt - (centre + off)) < duration_days / 2.0
                    if m2.sum() >= 3:
                        val = float(np.median(ff[m2]))
                        if val < best_m:
                            best_m, best_c = val, float(centre + off)
                centre = best_c
            inw = np.abs(t_f - centre) < duration_days / 2.0
            outw = (np.abs(t_f - centre) > duration_days) & (np.abs(t_f - centre) < 1.0)
            if inw.sum() < 3 or outw.sum() < 10:
                continue
            depth = 1.0 - float(np.median(f_f[inw])) / float(np.median(f_f[outw]))
            # Standard error of this single-transit depth, from the local
            # out-of-transit scatter: short transits at 600 s cadence
            # have only a few in-transit points, so one transit alone
            # cannot resolve a ~500 ppm dip, and that must be said
            # explicitly rather than counted as a "missing" transit.
            scatter = 1.4826 * np.median(np.abs(f_f[outw] - np.median(f_f[outw])))
            depth_se = scatter * math.sqrt(1.0 / inw.sum() + 1.0 / outw.sum())
            # Raw-curve inspection. The flare test looks only inside the
            # transit window itself (a spike elsewhere in the +/-1 d
            # window does not corrupt this transit's depth); the ramp
            # test fits the slope on out-of-transit points only, so the
            # dip itself cannot masquerade as a trend.
            rm = np.abs(t_raw - centre) < 1.0
            flare = False
            ramp = False
            if rm.sum() >= 10:
                local = f_raw_n[rm]
                lt = t_raw[rm]
                med = float(np.nanmedian(local))
                mad = float(np.nanmedian(np.abs(local - med)))
                if mad > 0:
                    in_raw = np.abs(lt - centre) < duration_days / 2.0
                    if in_raw.sum() >= 1:
                        flare = bool(np.nanmax(local[in_raw]) > med + 5 * 1.4826 * mad)
                    out_raw = (np.abs(lt - centre) > duration_days) & (np.abs(lt - centre) < 1.0)
                    if out_raw.sum() >= 10:
                        slope = float(np.polyfit(lt[out_raw] - centre, local[out_raw], 1)[0])
                        ramp = bool(abs(slope) * 2.0 > 5 * 1.4826 * mad)
            results.append(
                {
                    "sector": sector,
                    "epoch": int(k),
                    "centre_btjd": float(centre),
                    "depth_ppm": float(depth * 1e6),
                    "depth_se_ppm": float(depth_se * 1e6),
                    "n_in": int(inw.sum()),
                    "offset_trusted": offset_trusted,
                    "offset_significance": float(off_sig),
                    "flare": flare,
                    "ramp": ramp,
                }
            )
    return results


def shallow_transit_check(transits, sector_depths):
    """Transits that are far shallower than their own sector's pilot depth.

    A planet repeats at the same depth every orbit; a spotted rotating
    star's dip comes and goes as spots evolve. Counts well-measured
    transits (SE < half the sector depth) that sit >3 sigma below their
    own sector's depth -- the sector comparison matters, because depth
    differences *between* sectors can be a pipeline/aperture effect
    (e.g. TIC 238487061's TESS-SPOC sector 45), while differences
    *within* a sector cannot be.
    """
    from collections import defaultdict

    by_sector = defaultdict(list)
    for t in transits:
        if t.get("depth_se_ppm") and t["sector"] in sector_depths:
            by_sector[t["sector"]].append(t)
    total = 0
    shallow = 0
    for sector, ts in by_sector.items():
        sd = sector_depths[sector]
        if not sd or sd <= 0:
            continue
        for t in ts:
            if t["depth_se_ppm"] < 0.5 * sd:
                total += 1
                if t["depth_ppm"] + 3.0 * t["depth_se_ppm"] < sd:
                    shallow += 1
    return {
        "n_well_measured": total,
        "n_shallow": shallow,
        "fraction": (shallow / total) if total else None,
    }


def decide(checks):
    """Verdict from the vetting checks. Returns (verdict, reasons list).

    KEEP: survives every check. REJECT: at least one hard fail.
    UNCERTAIN: no hard fail, but something is borderline and named.
    """
    fails = []
    warns = []

    shape = checks.get("fold_shape", {})
    ratio = shape.get("shape_ratio")
    box_chi2 = shape.get("box_chi2")
    tri_chi2 = shape.get("triangle_chi2")
    # A V call needs both a deep centre relative to the shoulders AND a
    # triangle that actually fits better: a centre/shoulder ratio alone
    # is fragile when the fitted width is off (the first vetting run
    # flagged TIC 238487061 as V with ratio 1.65 while the box fit beat
    # the triangle, 190 vs 239 -- that is not a V).
    if shape.get("shape") == "V" and (
        (ratio is not None and ratio > 2.0)
        or (ratio is not None and ratio > 1.5 and tri_chi2 is not None and box_chi2 is not None and tri_chi2 < box_chi2 * 0.8)
    ):
        fails.append(
            f"V-shaped fold (shape ratio {ratio}, "
            f"box chi2 {box_chi2:.0f} vs triangle {tri_chi2:.0f})"
        )
    elif shape.get("shape") == "V":
        warns.append(
            f"fold centre deeper than shoulders (ratio {ratio}) but the "
            f"box fit is not worse than the triangle -- shape not decisive"
        )
    elif shape.get("shape") == "ambiguous":
        warns.append(f"fold shape ambiguous ({shape.get('reason', 'no detail')})")

    sec = checks.get("secondary", {})
    primary = checks.get("primary_depth_ppm")
    sec_depth = sec.get("depth_ppm")
    sec_snr = sec.get("snr")
    if sec_depth is not None and sec_snr is not None:
        if sec_snr >= 3.0 and primary and sec_depth >= 0.3 * primary:
            fails.append(
                f"secondary eclipse {sec_depth:.0f} ppm at {sec_snr:.1f} sigma "
                f"({sec_depth / primary:.0%} of primary depth)"
            )
        elif sec_snr >= 2.0:
            warns.append(f"marginal secondary eclipse {sec_depth:.0f} ppm at {sec_snr:.1f} sigma")

    transits = checks.get("transits", [])
    measured = [t for t in transits if t.get("depth_ppm") is not None]
    sh = checks.get("shallow_transits", {})
    if sh.get("n_shallow", 0) >= 3 and sh.get("fraction") is not None and sh["fraction"] >= 0.4:
        fails.append(
            f"{sh['n_shallow']} of {sh['n_well_measured']} well-measured transits are >3 sigma "
            f"shallower than their own sector's depth -- the dip does not repeat every orbit"
        )
    if measured:
        depths = np.array([t["depth_ppm"] for t in measured])
        med = float(np.median(depths))
        # A transit only counts as "missing" if its own measurement is
        # precise enough to tell: short transits at 600 s cadence have a
        # per-transit error larger than the dip itself, so most of them
        # scatter below any fixed fraction of the median by noise alone.
        informative = [
            t for t in measured
            if t.get("depth_se_ppm") is not None and t["depth_se_ppm"] < 0.5 * med
        ] if med > 0 else []
        if med > 0 and len(informative) < len(measured) // 2:
            warns.append(
                "per-transit depths too noisy to judge individually "
                f"(median SE {float(np.median([t['depth_se_ppm'] for t in measured if t.get('depth_se_ppm') is not None])):.0f} ppm "
                f"vs median depth {med:.0f} ppm)"
            )
        missing = [
            t for t in informative
            if t["depth_ppm"] + 2.0 * t["depth_se_ppm"] < 0.2 * med
        ] if med > 0 else []
        if len(missing) >= max(2, len(informative) // 2):
            fails.append(
                f"{len(missing)} of {len(informative)} well-measured transits missing/shallow "
                f"(median depth {med:.0f} ppm)"
            )
        elif missing:
            warns.append(f"{len(missing)} of {len(informative)} well-measured transits shallow vs median {med:.0f} ppm")
        if any(t.get("flare") for t in measured):
            warns.append("flare(s) inside raw transit windows")
        if any(t.get("ramp") for t in measured):
            warns.append("ramp(s) in raw transit windows")

    stellar = checks.get("stellar", {}) or {}
    rp = checks.get("implied_radius_rearth")
    if rp is not None and rp > 2.0 * RJUP_IN_REARTH:
        fails.append(f"implied radius {rp:.1f} R_earth exceeds 2 R_jup")
    logg = stellar.get("logg")
    if logg is not None and logg < 3.5:
        fails.append(f"giant/subgiant host (log g {logg:.2f})")
    contratio = stellar.get("contratio")
    if contratio is not None and contratio > 0.1:
        warns.append(f"crowded aperture (contratio {contratio:.2f})")

    dur_ratio = checks.get("duration_ratio")
    if dur_ratio is not None and dur_ratio < 0.3:
        warns.append(
            f"measured duration {dur_ratio:.0%} of the central-transit "
            f"expectation (grazing or small star)"
        )

    catalog = checks.get("catalog", {}) or {}
    if catalog.get("toi") or catalog.get("confirmed") or catalog.get("ctoi"):
        fails.append(f"catalog match since the pilot: {catalog}")

    rerun = checks.get("rerun", {})
    if rerun and not rerun.get("reproduced"):
        fails.append(f"did not reproduce on re-run ({rerun.get('detail', '')})")

    if fails:
        return "REJECT", fails + warns
    if warns:
        return "UNCERTAIN", warns
    return "KEEP", ["survives fold shape, secondary, raw transits, stellar and catalog checks"]
