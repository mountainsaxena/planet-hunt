# Gaia background fallback for TRICERATOPS when ESA Gaia TAP is down.
# Adapted from run_validation_rerun_gaia_2026_12_14.py (Dec 14, GAVO DR3 mirror).
import csv, io, json, os, urllib.parse, urllib.request
import numpy as np

def install(out_dir):
    import triceratops.triceratops as Tmod
    from triceratops import funcs as F
    log_path = os.path.join(out_dir, 'gaia_background_log.json')
    try:
        log = json.load(open(log_path)) if os.path.exists(log_path) else []
    except Exception:
        log = []
    def ari_background(RA, Dec, ID, field=0.1, mag_limit=21.0, verbose=1):
        radius = np.sqrt(field / np.pi)
        q = ("SELECT phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,parallax,parallax_error "
             "FROM gaia.dr3lite WHERE 1=CONTAINS(POINT('ICRS',ra,dec),"
             "CIRCLE('ICRS',%s,%s,%s)) AND phot_g_mean_mag<%s" % (RA, Dec, radius, mag_limit))
        data = urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=q)).encode()
        req = urllib.request.Request('https://dc.g-vo.org/tap/sync', data=data)
        with urllib.request.urlopen(req, timeout=120) as r:
            text = r.read().decode('utf-8', 'replace')
        if not text.startswith('phot_g_mean_mag'):
            raise RuntimeError('GAVO Gaia failed: ' + text[:300])
        rows = list(csv.DictReader(io.StringIO(text)))
        def col(k):
            return np.array([float(r[k]) if r[k] not in ('', None) else np.nan for r in rows])
        Gmag, BPmag, RPmag = col('phot_g_mean_mag'), col('phot_bp_mean_mag'), col('phot_rp_mean_mag')
        plx, perr = col('parallax'), col('parallax_error'); plx_snr = plx / perr
        Tmag = F.gaia_to_Tmag(Gmag, BPmag, RPmag)
        def seq(xc, yc):
            x, y = F.mamajek_column(xc), F.mamajek_column(yc)
            k = np.isfinite(x) & np.isfinite(y); x, y = x[k], y[k]
            o = np.argsort(x); x, y = x[o], y[o]
            k = np.concatenate(([True], np.diff(x) > 1e-9)); return x[k], y[k]
        def interp(xc, yc, xv):
            tx, ty = seq(xc, yc); return np.interp(xv, tx, ty)
        cx, cy = seq('BpRp', 'Teff')
        Teff = np.interp(BPmag - RPmag, cx, cy, left=cy[0], right=cy[-1])
        mass = interp('Teff', 'Msun', Teff); rad = interp('Teff', 'R_Rsun', Teff)
        M_G = interp('Teff', 'M_G', Teff); M_J = interp('Teff', 'M_J', Teff)
        M_Ks = interp('Teff', 'M_Ks', Teff); JH = interp('Teff', 'JH', Teff)
        logg = np.log10(F.G * (mass * F.Msun) / (rad * F.Rsun) ** 2)
        use = np.isfinite(plx) & (plx > 0) & (plx_snr > 5.0)
        dmod = np.where(use, 5.0 * np.log10(1000.0 / np.where(plx > 0, plx, np.nan)) - 5.0, Gmag - M_G)
        good = np.isfinite(Teff) & np.isfinite(mass) & np.isfinite(dmod) & np.isfinite(Tmag)
        rows2 = np.column_stack([mass[good], logg[good], np.log10(Teff[good]), np.zeros(np.sum(good)),
                                 Tmag[good], (M_J + dmod)[good], (M_J - JH + dmod)[good], (M_Ks + dmod)[good]])
        from pandas import DataFrame
        df = DataFrame(rows2, columns=['Mact', 'logg', 'logTe', '[M/H]', 'TESS', 'J', 'H', 'Ks'])
        fname = os.path.join(out_dir, '%d_gaia_background.csv' % ID)
        df.to_csv(fname, index=False)
        entry = dict(tic=int(ID), ra=float(RA), dec=float(Dec), radius_deg=float(radius),
                     n_queried=int(len(rows)), n_characterized=int(len(df)),
                     source='GAVO TAP gaia.dr3lite Gaia DR3 (ESA archive down)', file=fname)
        log.append(entry); json.dump(log, open(log_path, 'w'), indent=1)
        print('GAIA-BACKGROUND', entry, flush=True)
        return fname
    esa_ok = False
    try:
        q = urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv',
                                        QUERY='SELECT TOP 5 source_id,phot_g_mean_mag FROM gaiadr3.gaia_source WHERE phot_g_mean_mag<10'))
        with urllib.request.urlopen('https://gea.esac.esa.int/tap-server/tap/sync?' + q, timeout=30) as r:
            body = r.read().decode('utf-8', 'replace')
        esa_ok = body.startswith('source_id')
        print('ESA Gaia probe ok=', esa_ok, flush=True)
    except Exception as e:
        print('ESA Gaia probe error', e, flush=True)
    if not esa_ok:
        Tmod.query_gaia_background = ari_background
        print('Using GAVO DR3 mirror fallback', flush=True)
    return esa_ok
