#!/usr/bin/env python3
# Batch B KEEP validation 2026-12-16: TICs 213005629, 414027683, 178006583.
# Dec 14 method: refine period/t0 across sectors first, measured folded depth,
# odd/even + secondary (LS box fits on pipeline-flattened LCs), TPF centroid,
# TRICERATOPS at honest LS depth, TOI/CTOI/SPOC catalog check, Gaia neighbours.
# Coherent SNR = LS depth / scaled error; quadrature SNR from per-sector LS SNRs.
# Stages: eph | centroid | tri <idx> | merge. No spend, no submission.
import csv, io, json, os, sys, time, traceback, urllib.parse, urllib.request
sys.setrecursionlimit(3000)
import numpy as np
REPO = os.path.expanduser('~/ml/planet-hunt'); sys.path.insert(0, REPO)
OUT = os.path.join(REPO, 'runs/validation-2026-12-16-keep/batchB')
os.makedirs(OUT, exist_ok=True)
import run_validation_batch092924 as V
TICS = [213005629, 414027683, 178006583]
RUNS = {213005629: '2026-12-15T214126', 414027683: '2026-12-16T040921',
        178006583: '2026-12-15T130915'}
V.TICS = TICS; V.OUT = OUT

def load_cands():
    out = {}
    for tic, run in RUNS.items():
        rows = json.load(open(os.path.join(REPO, 'runs/pipeline/runs', run, 'candidates.json')))
        r = [x for x in rows if x['tic'] == tic][0]; b = r['best']
        out[tic] = dict(tic=tic, run=run, tmag=r.get('tmag'), period=b['period_days'],
                        t0=b['t0'], duration_d=b['duration_days'], depth_ppm=b['depth_ppm'],
                        sectors=r['sectors'], best_sector=r['best_sector'],
                        per_sector=r.get('per_sector'), coarse_snr=r.get('coarse_combined_snr'),
                        odd_even_ratio_pipe=r.get('odd_even_ratio'),
                        per_sector_depth_ratio=r.get('per_sector_depth_ratio'),
                        verdict=r.get('verdict'))
    return out

def flattened(tic, sectors):
    from lightkurve import read, LightCurve
    from planet_hunt.search import clean_and_flatten
    T, F, E, S, used = [], [], [], [], []
    for s, f in V.lc_files(tic, sectors):
        lc = read(f); cols = list(lc.columns)
        col = 'pdcsap_flux' if 'pdcsap_flux' in cols else ('kspsap_flux' if 'kspsap_flux' in cols else 'flux')
        ecol = col + '_err' if col != 'flux' else 'flux_err'
        t = np.asarray(lc.time.value, float); fl = np.asarray(lc[col].value, float)
        er = np.asarray(lc[ecol].value, float) if ecol in cols else np.full(len(t), np.nan)
        if 'quality' in cols:
            k = np.asarray(lc['quality'].value) == 0; t, fl, er = t[k], fl[k], er[k]
        k = np.isfinite(t) & np.isfinite(fl) & (fl > 0); t, fl, er = t[k], fl[k], er[k]
        med = np.nanmedian(fl)
        raw = LightCurve(time=t, flux=fl / med, flux_err=er / med)
        flat = clean_and_flatten(raw)
        ft = np.asarray(flat.time.value, float); ff = np.asarray(flat.flux.value, float)
        fe = np.asarray(flat.flux_err.value, float)
        k = np.isfinite(ft) & np.isfinite(ff) & np.isfinite(fe) & (fe > 0)
        T.append(ft[k]); F.append(ff[k]); E.append(fe[k]); S.append(np.full(k.sum(), s))
        used.append(dict(sector=s, file=os.path.relpath(f, REPO), flux=col, n=int(k.sum())))
    return (np.concatenate(T), np.concatenate(F), np.concatenate(E),
            np.concatenate(S), used)

def ls_fit(t, fl, er, sec, indicators, window_mask):
    m = window_mask.copy()
    for it in range(2):
        secs = sorted(set(sec[m].tolist()))
        cols = [-ind[m].astype(float) for ind in indicators]
        cols += [(sec[m] == s).astype(float) for s in secs]
        A = np.column_stack(cols); y = fl[m]; w = 1.0 / er[m]
        Aw = A * w[:, None]; yw = y * w
        coef, *_ = np.linalg.lstsq(Aw, yw, rcond=None)
        resid = y - A @ coef
        dof = max(len(y) - A.shape[1], 1)
        chi2 = float(np.sum((resid * w) ** 2)); scale = chi2 / dof
        cov = np.linalg.inv(Aw.T @ Aw) * scale
        if it == 0:
            sig = 1.4826 * np.median(np.abs(resid - np.median(resid)))
            keep = np.abs(resid) < 5 * max(sig, 1e-9)
            if keep.sum() < len(y):
                idx = np.where(m)[0][keep]; m = np.zeros_like(m); m[idx] = True; continue
        break
    out = []
    for j in range(len(indicators)):
        d, e = float(coef[j]), float(np.sqrt(cov[j, j]))
        out.append(dict(depth_ppm=d * 1e6, err_ppm=e * 1e6,
                        snr=d / e if e > 0 else None,
                        n_in=int(indicators[j][m].sum())))
    return out, dict(n_window=int(m.sum()), chi2_dof=float(scale))

def diagnostics(tic, c, P, t0):
    dur = c['duration_d']
    t, fl, er, sec, used = flattened(tic, c['sectors'])
    ph = ((t - t0 + P / 2) % P) - P / 2
    epoch = np.round((t - t0) / P).astype(int)
    win = np.abs(ph) <= max(3 * dur, 0.35)
    inn = np.abs(ph) <= dur / 2
    main, meta = ls_fit(t, fl, er, sec, [inn], win)
    odd = inn & (epoch % 2 == 1); even = inn & (epoch % 2 == 0)
    oe, _ = ls_fit(t, fl, er, sec, [odd, even], win)
    ph2 = ((t - t0 - P / 2 + P / 2) % P) - P / 2
    sec_in = np.abs(ph2) <= dur / 2
    sec_win = (np.abs(ph2) <= max(3 * dur, 0.35)) & ~inn
    secondary, _ = ls_fit(t, fl, er, sec, [sec_in], sec_win)
    scan = []
    for frac in np.arange(0.08, 0.93, 0.04):
        phx = ((t - t0 - frac * P + P / 2) % P) - P / 2
        xin = np.abs(phx) <= dur / 2
        xwin = (np.abs(phx) <= max(3 * dur, 0.35)) & ~inn
        try:
            r, _ = ls_fit(t, fl, er, sec, [xin], xwin)
            scan.append(dict(phase=float(frac), depth_ppm=r[0]['depth_ppm'], snr=r[0]['snr']))
        except Exception:
            pass
    scan_sorted = sorted(scan, key=lambda r: -(r['snr'] or -9))
    per = []
    for s in c['sectors']:
        ms = sec == s
        if (inn & ms).sum() < 3:
            per.append(dict(sector=s, depth_ppm=None, err_ppm=None, snr=None, n_in=int((inn & ms).sum()))); continue
        r, _ = ls_fit(t[ms], fl[ms], er[ms], sec[ms], [inn[ms]], win[ms])
        per.append(dict(sector=s, **r[0]))
    quad = float(np.sqrt(sum((r['snr'] or 0) ** 2 for r in per)))
    durs = []
    for d in [0.04, 0.08, 0.12, 0.16, 0.20, 0.24]:
        inn_d = np.abs(ph) <= d / 2; win_d = np.abs(ph) <= max(3 * d, 0.35)
        r, _ = ls_fit(t, fl, er, sec, [inn_d], win_d)
        durs.append(dict(duration_h=d * 24, **r[0]))
    oe_diff_sig = None
    if oe[0]['err_ppm'] and oe[1]['err_ppm']:
        oe_diff_sig = float(abs(oe[0]['depth_ppm'] - oe[1]['depth_ppm']) /
                            np.hypot(oe[0]['err_ppm'], oe[1]['err_ppm']))
    return dict(lc_used=used, n_flat=int(len(t)), main=main[0], fit_meta=meta,
                odd=oe[0], even=oe[1], odd_even_diff_sigma=oe_diff_sig,
                odd_even_ratio_ls=(oe[0]['depth_ppm'] / oe[1]['depth_ppm']
                                   if oe[1]['depth_ppm'] else None),
                secondary=secondary[0], phase_scan_top=scan_sorted[:3],
                per_sector_ls=per, quadrature_snr=quad, duration_scan=durs)

def tic_catalog(tic):
    try:
        from astroquery.mast import Catalogs
        tab = Catalogs.query_object('TIC %d' % tic, catalog='TIC', radius=0.001)
        for row in tab:
            if int(row['ID']) == tic:
                keys = ['ra', 'dec', 'Tmag', 'Teff', 'rad', 'mass', 'lum', 'plx',
                        'contratio', 'disposition', 'gaia']
                out = {}
                for k in keys:
                    if k not in tab.colnames:
                        out[k] = None; continue
                    try:
                        out[k] = float(row[k])
                    except Exception:
                        out[k] = str(row[k])
                return out
    except Exception as e:
        return dict(error=str(e)[:300])
    return dict(error='TIC not found in query')

def gaia_neighbours(ra, dec, depth_ppm, radius_arcsec=120.0):
    rows = None; source = None
    try:
        radius = radius_arcsec / 3600.0
        q = ("SELECT source_id,ra,dec,phot_g_mean_mag,phot_bp_mean_mag,"
             "phot_rp_mean_mag,parallax,parallax_error,pmra,pmdec "
             "FROM gaia.dr3lite WHERE 1=CONTAINS(POINT('ICRS',ra,dec),"
             "CIRCLE('ICRS',%s,%s,%s)) AND phot_g_mean_mag<21" % (ra, dec, radius))
        data = urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL',
                                           FORMAT='csv', QUERY=q)).encode()
        req = urllib.request.Request('https://dc.g-vo.org/tap/sync', data=data)
        with urllib.request.urlopen(req, timeout=120) as r:
            text = r.read().decode('utf-8', 'replace')
        if text.startswith('source_id'):
            rows = list(csv.DictReader(io.StringIO(text))); source = 'GAVO TAP gaia.dr3lite (Gaia DR3)'
    except Exception as e:
        source = 'GAVO failed: %s' % e
    if rows is None:
        from astroquery.mast import Catalogs
        from astropy.coordinates import SkyCoord
        import astropy.units as u
        tab = Catalogs.query_region(SkyCoord(ra=ra * u.deg, dec=dec * u.deg),
                                    radius=radius_arcsec * u.arcsec, catalog='Gaia')
        rows = [dict(source_id=str(r['source_id']), ra=float(r['ra']), dec=float(r['dec']),
                     phot_g_mean_mag=float(r['phot_g_mean_mag'])) for r in tab]
        source = 'MAST Gaia catalog'
    def f(r, k):
        try: return float(r[k])
        except Exception: return None
    out = []
    for r in rows:
        rra, rdec, g = f(r, 'ra'), f(r, 'dec'), f(r, 'phot_g_mean_mag')
        if rra is None or g is None: continue
        sep = float(np.hypot((rra - ra) * np.cos(np.radians(dec)), rdec - dec) * 3600)
        out.append(dict(source_id=str(r.get('source_id')), ra=rra, dec=rdec, g=g,
                        bp=f(r, 'phot_bp_mean_mag'), rp=f(r, 'phot_rp_mean_mag'),
                        parallax=f(r, 'parallax'), sep_arcsec=sep))
    out.sort(key=lambda r: r['sep_arcsec'])
    if out:
        g0 = out[0]['g']
        for r in out:
            fr = 10 ** (-0.4 * (r['g'] - g0))
            r['flux_ratio_to_target'] = float(fr)
            r['needed_eclipse_frac'] = float((depth_ppm / 1e6) / (fr / (1 + fr))) if depth_ppm else None
    return dict(source=source, n=len(out), neighbours=out[:25])

def stage_eph():
    cands = load_cands()
    V.catalog()
    results = {}
    for tic in TICS:
        c = cands[tic]
        print('EPH', tic, flush=True)
        t, fl, er, exptime, used = V.stitched(tic, c['sectors'])
        P, t0, dmed = V.refine_ephemeris(t, fl, c['period'], c['t0'], c['duration_d'])
        diag = diagnostics(tic, c, P, t0)
        cat = tic_catalog(tic)
        ra, dec = cat.get('ra'), cat.get('dec')
        gaia = gaia_neighbours(ra, dec, diag['main']['depth_ppm']) if ra else dict(error='no RA/Dec')
        res = dict(candidate=c, period_refined=P, t0_refined=t0,
                   dP_frac=P / c['period'] - 1, t0_offset_d=t0 - c['t0'],
                   depth_median_fold_ppm=float(dmed * 1e6), diagnostics=diag,
                   tic_catalog=cat, gaia=gaia, stitched_used=used,
                   median_cadence_d=exptime)
        results[str(tic)] = res
        print(' TIC %d P %.7f dP/P %+.5f t0off %+.4f meddepth %.0f LS %.0f+-%.0f SNR %.2f quad %.2f oe %.0f/%.0f sec %.0f+-%.0f RA %s Dec %s Tmag %s' % (
            tic, P, res['dP_frac'], res['t0_offset_d'], dmed * 1e6,
            diag['main']['depth_ppm'], diag['main']['err_ppm'], diag['main']['snr'],
            diag['quadrature_snr'], diag['odd']['depth_ppm'], diag['even']['depth_ppm'],
            diag['secondary']['depth_ppm'], diag['secondary']['err_ppm'],
            ra, dec, cat.get('Tmag')), flush=True)
        json.dump(results, open(os.path.join(OUT, 'ephemeris_diagnostics.json'), 'w'), indent=1, default=str)
    print('EPH-DONE', flush=True)

def stage_centroid():
    import run_centroid_checks as rc
    orig = rc.get_tpf
    rc.get_tpf = lambda t, s: orig(t, s, tries=2, timeout_s=90)
    eph = json.load(open(os.path.join(OUT, 'ephemeris_diagnostics.json')))
    results = []
    for tic in TICS:
        path = os.path.join(OUT, 'centroid_tic_%d.json' % tic)
        if os.path.exists(path):
            res = json.load(open(path)); print('centroid skip', tic, res.get('verdict'), flush=True)
        else:
            e = eph[str(tic)]; c = e['candidate']
            cfg = dict(period=e['period_refined'], t0=e['t0_refined'],
                       duration_d=c['duration_d'],
                       depth_ppm=e['diagnostics']['main']['depth_ppm'],
                       sectors=c['sectors'])
            try:
                res = rc.run_one(tic, cfg)
            except Exception:
                traceback.print_exc()
                res = dict(tic=tic, ok=False, verdict='ERROR',
                           verdict_reason=traceback.format_exc()[-500:])
            if 'verdict' not in res:
                res['verdict'] = 'INCONCLUSIVE'
                res['verdict_reason'] = res.get('note', 'no usable TPF centroid')
            json.dump(rc.clean(res), open(path, 'w'), indent=1)
            print('CENT', tic, res.get('verdict'), res.get('verdict_reason'), flush=True)
        results.append(rc.clean(res))
    json.dump(results, open(os.path.join(OUT, 'centroid_results.json'), 'w'), indent=1)
    print('CENTROID-DONE', flush=True)

def stage_tri(idx):
    import validation_gaia_patch
    tic = TICS[idx]
    sub = os.path.join(OUT, 'par%d' % idx); os.makedirs(sub, exist_ok=True)
    validation_gaia_patch.install(sub)
    eph = json.load(open(os.path.join(OUT, 'ephemeris_diagnostics.json')))[str(tic)]
    c = eph['candidate']; P = eph['period_refined']; t0 = eph['t0_refined']
    depth_ls = eph['diagnostics']['main']['depth_ppm']
    t_start = time.time()
    try:
        t, fl, er, exptime, used = V.stitched(tic, c['sectors'])
        ph = ((t - t0 + P / 2) % P) - P / 2; win = np.abs(ph) <= 0.5
        bp, bf, ferr0 = V.bin_fold(ph[win], fl[win], er[win])
        depth = max(depth_ls, 50.0) / 1e6
        print('TRI %d depth_ls %.0f med %.0f pipe %.0f binned %d ferr0 %.6f' % (
            tic, depth_ls, eph['depth_median_fold_ppm'], c['depth_ppm'], len(bp), ferr0), flush=True)
        from triceratops.triceratops import target
        targ = target(ID=tic, sectors=np.array(c['sectors']))
        print(' stars', len(targ.stars), flush=True)
        aps = None
        try:
            got = targ.get_spoc_apertures()
            if isinstance(got, (list, tuple)) and len(got) == len(c['sectors']) and all(a is not None for a in got):
                aps = got; print(' spoc apertures', flush=True)
            else:
                print(' default 5x5 apertures', flush=True)
        except Exception as e:
            print(' apertures failed', e, 'default 5x5', flush=True)
        targ.calc_depths(float(depth), all_ap_pixels=aps)
        targ.calc_probs(bp, bf, ferr0, P_orb=float(P), exptime=exptime,
                        N=50000, verbose=0, parallel=True)
        probs = targ.probs.sort_values('prob', ascending=False)
        probs.to_csv(os.path.join(sub, 'tic_%d_probs.csv' % tic), index=False)
        top = [{k: (float(v) if isinstance(v, (np.floating, np.integer)) else v)
                for k, v in r.items()} for r in probs.head(8).to_dict(orient='records')]
        scen = {}
        for r in probs.to_dict(orient='records'):
            scen[r['scenario']] = scen.get(r['scenario'], 0.0) + float(r['prob'])
        tp = float(probs[(probs['ID'] == tic) & (probs['scenario'] == 'TP')]['prob'].sum())
        res = dict(tic=tic, period_days=P, t0_used=t0, depth_used_ppm=float(depth * 1e6),
                   depth_ls_ppm=depth_ls, depth_median_fold_ppm=eph['depth_median_fold_ppm'],
                   depth_pipeline_ppm=c['depth_ppm'], sectors=c['sectors'],
                   n_stars=int(len(targ.stars)), apertures='spoc' if aps else 'default5x5',
                   FPP=float(targ.FPP), NFPP=float(targ.NFPP),
                   FPP_degenerate=bool(getattr(targ, 'FPP_degenerate', False)),
                   TP=tp, scenario_probs=scen, top_scenarios=top,
                   elapsed_s=time.time() - t_start)
        print('TRI-RESULT %d FPP %.4f NFPP %.4f TP %.4f top %s' % (
            tic, res['FPP'], res['NFPP'], tp,
            [(r.get('ID'), r.get('scenario'), round(float(r.get('prob', 0)), 4)) for r in top[:3]]), flush=True)
    except Exception:
        traceback.print_exc()
        res = dict(tic=tic, FPP=None, NFPP=None, TP=None,
                   error=traceback.format_exc()[-1000:], elapsed_s=time.time() - t_start)
    json.dump([res], open(os.path.join(sub, 'triceratops_results.json'), 'w'), indent=1, default=str)
    print('TRI-DONE', idx, flush=True)

def stage_merge():
    merged = []
    for i in range(len(TICS)):
        p = os.path.join(OUT, 'par%d' % i, 'triceratops_results.json')
        if os.path.exists(p): merged += json.load(open(p))
    merged.sort(key=lambda r: TICS.index(r['tic']))
    json.dump(merged, open(os.path.join(OUT, 'triceratops_results.json'), 'w'), indent=1)
    for r in merged:
        print('TRI', r['tic'], r.get('FPP'), r.get('NFPP'), r.get('TP'), flush=True)

if __name__ == '__main__':
    stage = sys.argv[1] if len(sys.argv) > 1 else 'eph'
    if stage == 'eph': stage_eph()
    elif stage == 'centroid': stage_centroid()
    elif stage == 'tri': stage_tri(int(sys.argv[2]))
    elif stage == 'merge': stage_merge()
    else: raise SystemExit('unknown stage ' + stage)
