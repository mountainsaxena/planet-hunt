#!/usr/bin/env python3
# Validation batch C: TIC 179243816 KEEP (run 2026-12-15T144342).
# Reuses run_validation_batch092924 stitched/refine/bin_fold and
# run_centroid_checks.run_one; honest LS box depths (local linear detrend
# per transit epoch) in addition to median-fold depth, per Dec 15
# 319086376 deep-check lesson. Stages: eph | centroid | tri
import csv, glob, json, os, sys, time, traceback
sys.setrecursionlimit(3000)
REPO = os.path.expanduser("~/ml/planet-hunt")
sys.path.insert(0, REPO)
OUT = os.path.join(REPO, "runs", "validation-2026-12-16-keep", "batchC")
os.makedirs(OUT, exist_ok=True)
TIC = 179243816
import numpy as np
import run_validation_batch092924 as V
V.TICS = [TIC]
V.OUT = OUT

def load_cand():
    rows = json.load(open(os.path.join(REPO, "runs/pipeline/runs/2026-12-15T144342/candidates.json")))
    r = [x for x in rows if x["tic"] == TIC][0]
    b = r["best"]
    return dict(tic=TIC, tmag=r["tmag"], period=b["period_days"], t0=b["t0"],
                duration_d=b["duration_days"], depth_ppm=b["depth_ppm"],
                sectors=r["sectors"], best_sector=r["best_sector"],
                per_sector_pipe=r["per_sector"], odd_even_pipe=r["odd_even"],
                odd_even_ratio_pipe=r.get("odd_even_ratio"))

def per_sector_lc(c):
    # like V.stitched but keep sectors separate
    from lightkurve import read
    out = {}
    for s, f in V.lc_files(TIC, c["sectors"]):
        lc = read(f); cols = list(lc.columns)
        if "pdcsap_flux" in cols:
            fl = np.asarray(lc["pdcsap_flux"].value, float); er = np.asarray(lc["pdcsap_flux_err"].value, float); kind = "pdcsap"
        elif "kspsap_flux" in cols:
            fl = np.asarray(lc["kspsap_flux"].value, float); er = np.asarray(lc["kspsap_flux_err"].value, float); kind = "kspsap"
        else:
            fl = np.asarray(lc.flux.value, float); er = np.asarray(lc.flux_err.value, float); kind = "flux"
        t = np.asarray(lc.time.value, float)
        if "quality" in cols:
            k = np.asarray(lc["quality"].value) == 0; t, fl, er = t[k], fl[k], er[k]
        k = np.isfinite(t) & np.isfinite(fl) & np.isfinite(er) & (fl > 0) & (er > 0)
        t, fl, er = t[k], fl[k], er[k]
        med = np.nanmedian(fl)
        hdr = {}
        try:
            h = lc.meta
            for kk in ("RA_OBJ","DEC_OBJ","TESSMAG","TEFF","RADIUS","LOGG","PMRA","PMDEC","CONTRATIO"):
                if kk in h: hdr[kk] = float(h[kk])
        except Exception:
            pass
        out[s] = dict(t=t, fl=fl/med, er=er/med, kind=kind,
                      file=os.path.relpath(f, REPO), header=hdr, n=int(len(t)))
    return out

def ls_box(t, fl, er, P, t0, dur, mode="single", window_mult=2.5):
    """Box depth with per-epoch intercept+slope. mode single|oddeven|perepoch.
    Returns dict depth_ppm etc (depth positive = dip)."""
    ph = ((t - t0 + P/2) % P) - P/2
    epoch = np.round((t - t0) / P).astype(int)
    W = window_mult * dur
    m = np.abs(ph) <= W
    t, fl, er, ph, epoch = t[m], fl[m], er[m], ph[m], epoch[m]
    if len(t) < 50:
        return dict(ok=False, n=int(len(t)))
    epochs = sorted(set(epoch.tolist()))
    eidx = {e: i for i, e in enumerate(epochs)}
    ei = np.array([eidx[e] for e in epoch])
    inn = (np.abs(ph) <= dur/2).astype(float)
    if mode == "single":
        box_cols = [inn]; names = ["all"]
    elif mode == "oddeven":
        par = np.array([e % 2 for e in epoch])
        box_cols = [inn * (par == 0), inn * (par == 1)]; names = ["even", "odd"]
    elif mode == "perepoch":
        box_cols = []; names = []
        for e in epochs:
            if ((epoch == e) & (inn > 0)).sum() >= 3 and ((epoch == e) & (inn == 0)).sum() >= 10:
                box_cols.append(inn * (epoch == e)); names.append(str(e))
    nb = len(box_cols)
    ng = len(epochs)
    def build(mask):
        X = np.zeros((int(mask.sum()), nb + 2*ng))
        for j, bc in enumerate(box_cols): X[:, j] = bc[mask]
        rows = np.arange(int(mask.sum()))
        X[rows, nb + ei[mask]] = 1.0
        X[rows, nb + ng + ei[mask]] = ph[mask] / dur
        return X
    w = 1.0 / er; w = w / np.median(w)
    mask = np.ones(len(t), bool)
    res = None
    for it in range(2):
        X = build(mask); y = fl[mask]; ww = w[mask]
        Xw = X * ww[:, None]; yw = y * ww
        try:
            XtX = Xw.T @ Xw; Xty = Xw.T @ yw
            cov0 = np.linalg.pinv(XtX)
            coef = cov0 @ Xty
        except Exception as e:
            return dict(ok=False, error=str(e), n=int(len(t)))
        resid = y - X @ coef
        dof = max(len(y) - X.shape[1], 1)
        chi2 = float(np.sum((resid * ww) ** 2))
        # NOTE ww scaled so median er -> w=1, chi2 not absolute; use resid scatter
        sig = 1.4826 * np.median(np.abs(resid - np.median(resid)))
        if it == 0 and sig > 0:
            full_resid = np.full(len(t), np.nan); full_resid[mask] = resid
            newmask = mask & (np.abs(full_resid) <= 5 * sig)
            if newmask.sum() < 0.9 * mask.sum() or newmask.sum() == mask.sum():
                res = (coef, cov0, resid, chi2, dof, sig, mask); break
            mask = newmask; continue
        res = (coef, cov0, resid, chi2, dof, sig, mask)
    coef, cov0, resid, chi2, dof, sig, mask = res
    # scale cov by weighted residual variance (w units: median point var ~ sig^2)
    s2 = float(np.sum((resid * w[mask]) ** 2) / dof)
    cov = cov0 * s2
    depths = {}
    for j, nm in enumerate(names):
        d = -coef[j] * 1e6; se = np.sqrt(max(cov[j, j], 0)) * 1e6
        depths[nm] = dict(depth_ppm=float(d), se_ppm=float(se),
                          snr=float(d / se) if se > 0 else None,
                          n_in=int(box_cols[j][mask].sum()))
    out = dict(ok=True, depths=depths, n=int(mask.sum()), n_epochs=ng,
               resid_mad_ppm=float(sig * 1e6), window_d=float(W))
    if mode == "single":
        out.update(depths["all"])
    return out

def fold_score_peaks(t, fl, P0, t00, dur):
    # median-fold depth score vs period, best t0 offset per P (coarse)
    rel = np.linspace(-0.003, 0.003, 241)
    scores = []
    for f in rel:
        P = P0 * (1 + f); best = -1e18; boff = 0.0
        for off in np.linspace(-dur, dur, 11):
            d, ni = V.fold_depth(t, fl, P, t00 + off, dur)
            s = d * np.sqrt(max(ni, 1)) if np.isfinite(d) else -1e18
            if s > best: best, boff = s, off
        scores.append((float(f), float(P), float(best), float(boff)))
    peaks = []
    for i in range(1, len(scores) - 1):
        if scores[i][2] >= scores[i-1][2] and scores[i][2] >= scores[i+1][2]:
            peaks.append(scores[i])
    peaks.sort(key=lambda x: -x[2])
    chosen = []
    for p in peaks:
        if all(abs(p[0] - q[0]) > 0.0002 for q in chosen):
            chosen.append(p)
        if len(chosen) >= 8: break
    return scores, chosen

def stage_eph():
    c = load_cand()
    cat = V.catalog()
    secs = per_sector_lc(c)
    t = np.concatenate([secs[s]["t"] for s in sorted(secs)])
    fl = np.concatenate([secs[s]["fl"] for s in sorted(secs)])
    er = np.concatenate([secs[s]["er"] for s in sorted(secs)])
    P0, t00, dur = c["period"], c["t0"], c["duration_d"]
    Pm, t0m, dmed = V.refine_ephemeris(t, fl, P0, t00, dur)
    print("median-refine P %.7f dP/P %+.6f t0off %+.4f depth %.0f pipe %.0f" % (Pm, Pm/P0-1, t0m-t00, dmed*1e6, c["depth_ppm"]), flush=True)
    scores, peaks = fold_score_peaks(t, fl, P0, t00, dur)
    print("fold peaks", [(round(p[0],6), round(p[2]*1e6,1)) for p in peaks], flush=True)
    candP = [(P0, t00, "pipeline"), (Pm, t0m, "median-refined")] + [(p[1], t00 + p[3], "fold-peak dP/P %+.5f" % p[0]) for p in peaks]
    trials = []
    for P, t0c, label in candP:
        for off in np.linspace(-dur, dur, 21):
            r = ls_box(t, fl, er, P, t0c + off, dur)
            if r.get("ok"):
                trials.append(dict(label=label, period=float(P), t0=float(t0c+off),
                                   depth_ppm=r["depth_ppm"], se_ppm=r["se_ppm"], snr=r["snr"], n=r["n"]))
    trials.sort(key=lambda x: -x["snr"])
    print("LS trials top", json.dumps(trials[:8], indent=1), flush=True)
    # refine around best trial
    best = trials[0]
    for spanP, nP, spanT, nT in [(0.0004, 41, dur/5, 21), (0.00005, 41, dur/25, 21)]:
        loc = []
        for f in np.linspace(1-spanP, 1+spanP, nP):
            for off in np.linspace(-spanT, spanT, nT):
                r = ls_box(t, fl, er, best["period"]*f, best["t0"]+off, dur)
                if r.get("ok"):
                    loc.append(dict(label="LS-refine", period=float(best["period"]*f), t0=float(best["t0"]+off),
                                    depth_ppm=r["depth_ppm"], se_ppm=r["se_ppm"], snr=r["snr"], n=r["n"]))
        loc.sort(key=lambda x: -x["snr"])
        if loc and loc[0]["snr"] > best["snr"]: best = loc[0]
        print("refine span", spanP, best, flush=True)
    P, t0 = best["period"], best["t0"]
    # distinct alias trials: best per label
    by_label = {}
    for tr in trials:
        if tr["label"] not in by_label: by_label[tr["label"]] = tr
    alias = sorted(by_label.values(), key=lambda x: -x["snr"])
    main = ls_box(t, fl, er, P, t0, dur)
    oe = ls_box(t, fl, er, P, t0, dur, mode="oddeven")
    sec = ls_box(t, fl, er, P, t0 + P/2, dur)
    perepoch = ls_box(t, fl, er, P, t0, dur, mode="perepoch")
    pipe_ls = ls_box(t, fl, er, P0, t00, dur)
    dmed_best, ni = V.fold_depth(t, fl, P, t0, dur)
    dur_scan = []
    for dd in [0.04, 0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.20, 0.24]:
        r = ls_box(t, fl, er, P, t0, dd)
        dur_scan.append(dict(duration_d=dd, duration_h=dd*24, depth_ppm=r.get("depth_ppm"),
                             se_ppm=r.get("se_ppm"), snr=r.get("snr")))
    per_sector = {}
    for s in sorted(secs):
        d = secs[s]
        r = ls_box(d["t"], d["fl"], d["er"], P, t0, dur)
        dm, ni_s = V.fold_depth(d["t"], d["fl"], P, t0, dur)
        per_sector[str(s)] = dict(kind=d["kind"], file=d["file"], n=d["n"], header=d["header"],
                                  ls=r, median_fold_depth_ppm=float(dm*1e6), n_in_median=int(ni_s))
    quad = float(np.sqrt(sum((v["ls"]["depth_ppm"]/v["ls"]["se_ppm"])**2
                             for v in per_sector.values() if v["ls"].get("ok") and v["ls"]["se_ppm"] > 0)))
    # TIC catalog + Gaia neighbours
    tic_info = {}
    try:
        from astroquery.mast import Catalogs
        tab = Catalogs.query_criteria(catalog="Tic", ID=TIC)
        row = tab[0]
        for kk in ("ID","ra","dec","Tmag","Teff","rad","mass","logg","plx","contratio","GAIA","Jmag","Kmag"):
            try:
                v = float(row[kk]); tic_info[kk] = v if np.isfinite(v) else None
            except Exception:
                try: tic_info[kk] = str(row[kk])
                except Exception: pass
    except Exception as e:
        tic_info = dict(error=str(e)[:300])
    ra = tic_info.get("ra"); dec = tic_info.get("dec")
    if ra is None:
        h = per_sector[str(sorted(secs)[0])]["header"]
        ra, dec = h.get("RA_OBJ"), h.get("DEC_OBJ")
    neighbours, gnote = [], "not run"
    if ra is not None:
        try:
            import run_centroid_checks as rc
            neighbours, gnote = rc.gaia_neighbours(ra, dec, radius_arcsec=120.0)
        except Exception as e:
            gnote = "gaia_neighbours failed: %s" % e
    if not neighbours and ra is not None:
        # GAVO DR3 fallback
        try:
            import io, urllib.parse, urllib.request
            q = ("SELECT source_id,ra,dec,phot_g_mean_mag FROM gaia.dr3lite "
                 "WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',%s,%s,%s)) "
                 "AND phot_g_mean_mag<21" % (ra, dec, 120/3600.0))
            data = urllib.parse.urlencode(dict(REQUEST="doQuery", LANG="ADQL", FORMAT="csv", QUERY=q)).encode()
            req = urllib.request.Request("https://dc.g-vo.org/tap/sync", data=data)
            with urllib.request.urlopen(req, timeout=120) as resp:
                text = resp.read().decode("utf-8", "replace")
            rows = list(csv.DictReader(io.StringIO(text)))
            for r in rows:
                dra = (float(r["ra"]) - ra) * np.cos(np.radians(dec)) * 3600
                ddec = (float(r["dec"]) - dec) * 3600
                neighbours.append(dict(ra=float(r["ra"]), dec=float(r["dec"]),
                                       g=float(r["phot_g_mean_mag"]),
                                       sep_arcsec=float(np.hypot(dra, ddec)),
                                       source_id=r["source_id"]))
            neighbours.sort(key=lambda x: x["sep_arcsec"])
            gnote = "GAVO gaia.dr3lite fallback, %d sources" % len(neighbours)
        except Exception as e:
            gnote += "; GAVO fallback failed: %s" % e
    # neighbour blend arithmetic vs target G (nearest source assumed target)
    if neighbours:
        g0 = neighbours[0]["g"]
        for nb in neighbours:
            frac = 10 ** (-0.4 * (nb["g"] - g0))  # rel to target, approx aperture
            nb["flux_rel_target"] = float(frac)
            nb["required_eclipse_frac_approx"] = float((main["depth_ppm"]/1e6) * (1+frac) / frac) if frac > 0 else None
    # next centers 14 d from 2026-12-16 06:49 PT
    from datetime import datetime, timedelta, timezone
    try:
        from zoneinfo import ZoneInfo
        PT = ZoneInfo("America/Los_Angeles")
    except Exception:
        PT = timezone(timedelta(hours=-8))
    t0_jd = 2457000.0 + t0
    start = datetime(2026, 12, 16, 6, 49, tzinfo=PT)
    centers = []
    start_jd = start.timestamp()/86400.0 + 2440587.5
    k0 = int(np.ceil((start_jd - t0_jd) / P))
    for k in range(k0, k0 + 5):
        jd = t0_jd + k * P
        # JD -> unix approx (BTJD is BJD_TDB; treat as UTC, minutes-level)
        unix = (jd - 2440587.5) * 86400.0
        dt_utc = datetime.fromtimestamp(unix, tz=timezone.utc)
        dt_pt = dt_utc.astimezone(PT)
        if start <= dt_pt <= start + timedelta(days=14):
            centers.append(dict(epoch_offset=int(k), jd=float(jd),
                                center_pt=dt_pt.strftime("%Y-%m-%d %H:%M %Z"),
                                center_utc=dt_utc.strftime("%Y-%m-%d %H:%M UTC"),
                                ingress_pt=(dt_pt - timedelta(days=dur/2)).strftime("%Y-%m-%d %H:%M %Z"),
                                egress_pt=(dt_pt + timedelta(days=dur/2)).strftime("%Y-%m-%d %H:%M %Z")))
    result = dict(tic=TIC, candidate=c, catalog=cat, tic_info=tic_info, ra=ra, dec=dec,
                  gaia_note=gnote, gaia_neighbours_120arcsec=neighbours[:25],
                  n_gaia_120=len(neighbours),
                  median_refined=dict(period=Pm, t0=t0m, depth_ppm=float(dmed*1e6)),
                  fold_peaks=[dict(dP_rel=p[0], period=p[1], score_ppm_sqrtN=p[2]*1e6, t0_off=p[3]) for p in peaks],
                  alias_ls_trials=alias, best_ls=best,
                  refined=dict(period=P, t0=t0, duration_d=dur,
                               dP_rel=float(P/P0-1), t0_off_d=float(t0-t00)),
                  ls_main=main, ls_oddeven=oe, ls_secondary=sec,
                  ls_perepoch=perepoch, ls_at_pipeline_eph=pipe_ls,
                  median_fold_depth_ppm=float(dmed_best*1e6), median_fold_n_in=int(ni),
                  duration_scan=dur_scan, per_sector=per_sector,
                  per_sector_quadrature_snr=quad, next_centers_14d=centers)
    json.dump(result, open(os.path.join(OUT, "ephemeris_depth.json"), "w"), indent=1, default=str)
    print(json.dumps({k: result[k] for k in ("refined","ls_main","ls_oddeven","ls_secondary","median_fold_depth_ppm","per_sector_quadrature_snr","next_centers_14d","tic_info","gaia_note","n_gaia_120")}, indent=1, default=str), flush=True)
    print("per-sector LS", {s: (round(v["ls"].get("depth_ppm",0)), round(v["ls"].get("se_ppm",0)), v["kind"]) for s, v in per_sector.items()}, flush=True)
    print("duration scan", [(d["duration_h"], round(d["depth_ppm"] or 0), round(d["snr"] or 0,2)) for d in dur_scan], flush=True)
    print("neighbours", [(round(n["sep_arcsec"],1), round(n["g"],2)) for n in neighbours[:10]], flush=True)
    print("EPH-DONE", flush=True)

def stage_centroid():
    import run_centroid_checks as rc
    orig = rc.get_tpf
    rc.get_tpf = lambda t, s: orig(t, s, tries=2, timeout_s=90)
    eph = json.load(open(os.path.join(OUT, "ephemeris_depth.json")))
    r = eph["refined"]
    cfg = dict(period=r["period"], t0=r["t0"], duration_d=r["duration_d"],
               depth_ppm=eph["ls_main"]["depth_ppm"], sectors=eph["candidate"]["sectors"])
    try:
        res = rc.run_one(TIC, cfg)
    except Exception:
        traceback.print_exc()
        res = dict(tic=TIC, ok=False, verdict="ERROR", verdict_reason=traceback.format_exc()[-800:])
    json.dump(rc.clean(res), open(os.path.join(OUT, "centroid_result.json"), "w"), indent=1)
    print("CENTROID", res.get("verdict"), res.get("verdict_reason"), res.get("combined"), flush=True)
    for s in res.get("sectors", []):
        print(" sector", s.get("sector"), s.get("ok"), s.get("note") or s.get("tpf_note"),
              s.get("dx_arcsec"), s.get("dy_arcsec"), s.get("diff_sx"), s.get("diff_sy"),
              s.get("depth_meas_ppm"), flush=True)
    # TESScut sector check (which sectors have FFI cutouts) - record only;
    # SPOC TPF centroid above is primary where TPFs exist.
    try:
        import lightkurve as lk
        sr = lk.search_tesscut("TIC %d" % TIC)
        secs = sorted(set(int(x) for x in sr.table["sequence_number"])) if len(sr) else []
        json.dump(dict(tesscut_sectors=secs, n=len(sr)), open(os.path.join(OUT, "tesscut_sectors.json"), "w"), indent=1)
        print("TESSCUT sectors", secs, flush=True)
    except Exception as e:
        json.dump(dict(error=str(e)[:400]), open(os.path.join(OUT, "tesscut_sectors.json"), "w"), indent=1)
        print("TESSCUT failed", e, flush=True)

def stage_tri():
    eph = json.load(open(os.path.join(OUT, "ephemeris_depth.json")))
    c = eph["candidate"]; r = eph["refined"]
    P, t0, dur = r["period"], r["t0"], r["duration_d"]
    depth_ppm = eph["ls_main"]["depth_ppm"]
    t, fl, er, exptime, used = V.stitched(TIC, c["sectors"])
    ph = ((t - t0 + P/2) % P) - P/2; win = np.abs(ph) <= 0.5
    bp, bf, ferr0 = V.bin_fold(ph[win], fl[win], er[win])
    print("tri input pts", len(t), "win", int(win.sum()), "binned", len(bp),
          "depth_ls", depth_ppm, "ferr0", ferr0, "exptime_d", exptime, flush=True)
    import validation_gaia_patch
    validation_gaia_patch.install(OUT)
    from triceratops.triceratops import target
    targ = target(ID=TIC, sectors=np.array(c["sectors"]))
    print("stars", len(targ.stars), flush=True)
    stars = targ.stars.copy()
    try:
        stars_sorted = stars.sort_values("sep") if "sep" in stars.columns else stars
        stars_sorted.head(15).to_csv(os.path.join(OUT, "triceratops_stars_nearest.csv"), index=False)
        print("star cols", list(stars.columns), flush=True)
        print(stars_sorted.head(8).to_string(), flush=True)
    except Exception as e:
        print("stars dump failed", e, flush=True)
    aps = None
    try:
        got = targ.get_spoc_apertures()
        if isinstance(got, (list, tuple)) and len(got) == len(c["sectors"]) and all(a is not None for a in got):
            aps = got; print("spoc apertures", flush=True)
        else:
            print("default 5x5 apertures", flush=True)
    except Exception as e:
        print("apertures failed", e, "default 5x5", flush=True)
    targ.calc_depths(float(depth_ppm/1e6), all_ap_pixels=aps)
    t_start = time.time()
    targ.calc_probs(bp, bf, ferr0, P_orb=float(P), exptime=exptime, N=50000, verbose=0, parallel=True)
    probs = targ.probs.sort_values("prob", ascending=False)
    probs.to_csv(os.path.join(OUT, "tic_%d_probs.csv" % TIC), index=False)
    top = []
    for row in probs.head(10).to_dict(orient="records"):
        top.append({k: (float(v) if isinstance(v, (np.floating, np.integer)) else v) for k, v in row.items()})
    res = dict(tic=TIC, period_days=P, t0_used=t0, duration_d=dur,
               depth_used_ppm=depth_ppm, depth_median_fold_ppm=eph["median_fold_depth_ppm"],
               depth_pipeline_ppm=c["depth_ppm"], sectors=c["sectors"], lc_files=used,
               n_points=int(len(t)), n_fold_points=int(len(bp)),
               median_cadence_days=exptime, flux_err_0=ferr0,
               apertures="spoc" if aps else "default5x5", n_stars=int(len(targ.stars)),
               FPP=float(targ.FPP), NFPP=float(targ.NFPP),
               FPP_degenerate=bool(getattr(targ, "FPP_degenerate", False)),
               top_scenarios=top, elapsed_s=time.time()-t_start, N=50000)
    json.dump(res, open(os.path.join(OUT, "triceratops_result.json"), "w"), indent=1, default=str)
    print("TRI FPP %.4f NFPP %.4f" % (res["FPP"], res["NFPP"]), flush=True)
    for row in top[:6]:
        print(" ", row.get("ID"), row.get("scenario"), round(float(row.get("prob", 0)), 4), flush=True)


def stage_tesscut():
    # Per-pixel box-template regression on TESScut FFI cutouts (deep-check
    # method for 319086376): local linear trend per transit segment.
    import lightkurve as lk
    eph = json.load(open(os.path.join(OUT, "ephemeris_depth.json")))
    r = eph["refined"]; P, t0, dur = r["period"], r["t0"], r["duration_d"]
    ra, dec = eph["ra"], eph["dec"]
    sr = lk.search_tesscut("TIC %d" % TIC)
    secs = sorted(set(int(x) for x in sr.table["sequence_number"])) if len(sr) else []
    print("TESSCUT sectors", secs, flush=True)
    results = {}
    for s in secs:
        try:
            idx = [i for i in range(len(sr)) if int(sr.table[i]["sequence_number"]) == s][0]
            tpf = sr[idx].download(cutout_size=(21, 21))
            qual = np.asarray(tpf.quality)
            flux = np.array(tpf.flux.value, float)
            try:
                bkg = np.array(tpf.flux_bkg.value, float)
                flux = flux - bkg
            except Exception:
                pass
            time = np.array(tpf.time.value, float)
            keep = (qual == 0) & np.isfinite(time)
            time, flux = time[keep], flux[keep]
            tx, ty = tpf.wcs.all_world2pix(ra, dec, 0)
            ph = ((time - t0 + P/2) % P) - P/2
            epoch = np.round((time - t0) / P).astype(int)
            m = np.abs(ph) <= 0.35
            time, flux, ph, epoch = time[m], flux[m], ph[m], epoch[m]
            epochs = sorted(set(epoch.tolist()))
            def regress(mask_epochs=None):
                mm = np.ones(len(time), bool) if mask_epochs is None else np.isin(epoch, mask_epochs)
                ep = epoch[mm]; phm = ph[mm]; fl = flux[mm]
                eps = sorted(set(ep.tolist())); ei = np.array([eps.index(e) for e in ep])
                inn = (np.abs(phm) <= dur/2).astype(float)
                X = np.zeros((len(ep), 1 + 2*len(eps)))
                X[:, 0] = inn
                rows = np.arange(len(ep))
                X[rows, 1 + ei] = 1.0
                X[rows, 1 + len(eps) + ei] = phm / dur
                pinv = np.linalg.pinv(X)
                Y = fl.reshape(len(ep), -1)
                Y = np.where(np.isfinite(Y), Y, 0.0)
                coef = pinv @ Y
                resid = Y - X @ coef
                sig = 1.4826 * np.median(np.abs(resid - np.median(resid, axis=0)), axis=0)
                se = sig * np.sqrt(max((pinv @ pinv.T)[0, 0], 0))
                depth_img = (-coef[0]).reshape(flux.shape[1:])
                se_img = se.reshape(flux.shape[1:])
                return depth_img, se_img, int(inn.sum()), len(eps)
            dimg, seimg, n_in, n_ep = regress()
            yy, xx = np.mgrid[0:dimg.shape[0], 0:dimg.shape[1]]
            def centroid(img):
                w = np.where(np.hypot(xx-tx, yy-ty) <= 5, np.clip(img, 0, None), 0.0)
                tot = w.sum()
                if tot <= 0: return None
                return float((w*xx).sum()/tot), float((w*yy).sum()/tot)
            cen = centroid(dimg)
            jacks = []
            for e in epochs:
                rest = [x for x in epochs if x != e]
                if len(rest) < 2: continue
                dj, _, _, _ = regress(rest)
                cj = centroid(dj)
                if cj: jacks.append(cj)
            jacks = np.array(jacks) if jacks else np.zeros((0, 2))
            # aperture depth r<=2.5 pix relative to out-of-transit level approx:
            # use depth image sum / mean flux image sum in aperture
            ap = np.hypot(xx-tx, yy-ty) <= 2.5
            out_m = np.abs(ph) > dur
            mean_img = np.nanmedian(flux[out_m], axis=0)
            ap_depth_ppm = float(1e6 * dimg[ap].sum() / mean_img[ap].sum()) if mean_img[ap].sum() > 0 else None
            top = np.unravel_index(np.argmax(np.where(np.hypot(xx-tx, yy-ty) <= 5, dimg/np.where(seimg>0, seimg, np.inf), -np.inf)), dimg.shape)
            res = dict(sector=s, ok=True, target_x=float(tx), target_y=float(ty),
                       n_in=n_in, n_epochs=n_ep, shape=list(dimg.shape),
                       centroid_x=cen[0] if cen else None, centroid_y=cen[1] if cen else None,
                       dx_arcsec=float((cen[0]-tx)*21) if cen else None,
                       dy_arcsec=float((cen[1]-ty)*21) if cen else None,
                       offset_arcsec=float(np.hypot(cen[0]-tx, cen[1]-ty)*21) if cen else None,
                       jackknife_std_arcsec=[float(np.std(jacks[:,0])*21), float(np.std(jacks[:,1])*21)] if len(jacks) > 1 else None,
                       n_jackknife=int(len(jacks)), aperture_depth_ppm=ap_depth_ppm,
                       top_pixel_yx=[int(top[0]), int(top[1])],
                       top_pixel_snr=float(dimg[top]/seimg[top]) if seimg[top] > 0 else None)
            np.savez(os.path.join(OUT, "tesscut_depthimg_s%d.npz" % s), depth=dimg, se=seimg)
        except Exception as e:
            traceback.print_exc()
            res = dict(sector=s, ok=False, error=str(e)[:400])
        results[str(s)] = res
        print("TESSCUT", s, json.dumps(res), flush=True)
    json.dump(dict(tesscut_sectors=secs, results=results),
              open(os.path.join(OUT, "tesscut_result.json"), "w"), indent=1)

def stage_excl():
    c = load_cand(); secs = per_sector_lc(c)
    t = np.concatenate([secs[s]["t"] for s in sorted(secs)])
    fl = np.concatenate([secs[s]["fl"] for s in sorted(secs)])
    er = np.concatenate([secs[s]["er"] for s in sorted(secs)])
    eph = json.load(open(os.path.join(OUT, "ephemeris_depth.json")))
    P, t0, dur = eph["refined"]["period"], eph["refined"]["t0"], 0.16
    out = {}
    for excl in [None, -208]:
        m = np.ones(len(t), bool)
        if excl is not None:
            m = np.abs(t - (t0 + excl * P)) > 0.35
        out[str(excl)] = dict(ls=ls_box(t[m], fl[m], er[m], P, t0, dur),
                              oddeven=ls_box(t[m], fl[m], er[m], P, t0, dur, mode="oddeven"))
    d = secs[36]; m = np.abs(d["t"] - (t0 - 208 * P)) > 0.35
    out["sector36_excl_-208"] = ls_box(d["t"][m], d["fl"][m], d["er"][m], P, t0, dur)
    json.dump(out, open(os.path.join(OUT, "epoch_exclusion.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "eph"
    {"eph": stage_eph, "centroid": stage_centroid, "tri": stage_tri, "tesscut": stage_tesscut, "excl": stage_excl}[stage]()
    print("DONE", stage, flush=True)
