#!/usr/bin/env python3
"""Centroid (TPF difference-image) checks for the two strongest planet-hunt
candidates: TIC 191600157 and TIC 195084901.

Method (standard TESS vetting): for each sector, download the SPOC Target
Pixel File, fold on the pipeline ephemeris, and form the difference image
D = median(out-of-transit) - median(in-transit) over local windows around
each transit. The flux-weighted centroid of D locates the source of the
transit signal. It is compared with the target star catalog position (from
the TPF WCS) and with nearby Gaia stars. A significant offset toward a
neighbour that can produce the observed depth kills the candidate; a
centroid consistent with the target strengthens it.

Outputs: runs/centroid-checks/results.json, centroid_report.md, plots.
"""
import json
import os
import threading
import time
import warnings

warnings.filterwarnings("ignore")

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse

import lightkurve as lk
from astropy import units as u
from astropy.coordinates import SkyCoord
from astroquery.mast import Catalogs
from scipy import ndimage

PIX_SCALE = 21.0  # TESS arcsec / pixel

# Dec 17 2026: astropy/lightkurve MAST download progress (in a worker
# thread) can close sys.stdout; the next print then raised
# ValueError: I/O operation on closed file and killed validation
# shards 2/3. Shadow print with a self-healing version that reopens
# fd 1 (the log file) if stdout was closed under us.
def print(*args, **kwargs):
    import builtins, sys
    try:
        builtins.print(*args, **kwargs)
    except ValueError:
        try:
            sys.stdout = os.fdopen(os.dup(1), "w", buffering=1)
            builtins.print(*args, **kwargs)
        except Exception:
            pass

TARGETS = {
    191600157: dict(period=4.832074249936984, t0=1521.3856092624467,
                    duration_d=0.16, depth_ppm=2736.65,
                    sectors=[8, 9, 35, 62, 89]),
    195084901: dict(period=4.648170891493571, t0=1712.9154809217598,
                    duration_d=0.04, depth_ppm=3308.02,
                    sectors=[15, 41, 55, 56, 75, 76, 82]),
}

REPO = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(REPO, "runs", "centroid-checks")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(OUT, "plots"), exist_ok=True)


def _get_tpf_once(tic, sector):
    """Download the SPOC TPF for one sector; returns (tpf, note)."""
    try:
        sr = lk.search_targetpixelfile("TIC %d" % tic, sector=sector,
                                       mission="TESS")
    except Exception as e:
        return None, "search failed: %s" % e
    if len(sr) == 0:
        return None, "no TPF on MAST for this sector"
    try:
        table = sr.table
        cands = list(range(len(table)))
        try:
            spoc = [i for i in cands
                    if "spoc" in str(table[i]["author"]).lower()]
            if spoc:
                cands = spoc
        except Exception:
            pass
        if len(cands) > 1:
            try:
                exps = [abs(float(table[i]["exptime"]) - 120.0)
                        for i in cands]
                idx = cands[int(np.argmin(exps))]
            except Exception:
                idx = cands[0]
        else:
            idx = cands[0]
        note = "author=%s exptime=%s" % (table[idx]["author"],
                                          table[idx]["exptime"])
    except Exception:
        idx, note = 0, "first result"
    try:
        return sr[idx].download(show_progress=False), note
    except Exception as e:
        return None, "download failed: %s" % e


def get_tpf(tic, sector, tries=3, timeout_s=120):
    """Download the SPOC TPF for one sector, with retries.

    MAST search intermittently hangs or returns RemoteServiceError;
    bound each attempt with a hard timeout and retry with backoff.
    Returns (tpf, note).
    """
    last = "no attempt made"
    for attempt in range(1, tries + 1):
        result = {}
        def _run():
            try:
                result["out"] = _get_tpf_once(tic, sector)
            except Exception as e:
                result["out"] = (None, "error: %s" % e)
        t = threading.Thread(target=_run, daemon=True)
        t.start()
        t.join(timeout=timeout_s)
        if t.is_alive():
            last = "attempt timed out after %ds" % timeout_s
        else:
            tpf, note = result.get("out", (None, "no result"))
            if tpf is not None:
                if attempt > 1:
                    note += " (after %d attempts)" % attempt
                return tpf, note
            last = note
        if attempt < tries:
            time.sleep(30 * attempt)
    return None, "failed after %d attempts: %s" % (tries, last)


def target_pixel(tpf):
    """Catalog pixel position of the target star (0-based, array coords)."""
    try:
        ra, dec = float(tpf.ra), float(tpf.dec)
    except Exception:
        ra = float(tpf.header["RA_OBJ"])
        dec = float(tpf.header["DEC_OBJ"])
    x, y = tpf.wcs.all_world2pix(ra, dec, 0)
    return float(x), float(y), ra, dec


def transit_windows(time, period, t0, duration_d):
    """In-transit cadences (within +-0.4*duration of a centre) and nearby
    out-of-transit cadences (1-2 durations away, local windows so slow
    systematics cancel in the difference image)."""
    phase = ((time - t0 + 0.5 * period) % period) - 0.5 * period
    d = duration_d
    in_m = np.abs(phase) < 0.4 * d
    out_m = (np.abs(phase) > 1.0 * d) & (np.abs(phase) < 2.0 * d)
    return in_m, out_m


def wcentroid(image, weight_mask):
    """Flux-weighted centroid over weight_mask, weights = clip(image, 0, None)."""
    w = np.where(weight_mask, np.clip(image, 0, None), 0.0)
    tot = float(w.sum())
    if tot <= 0:
        return np.nan, np.nan, 0.0
    yy, xx = np.mgrid[0:image.shape[0], 0:image.shape[1]]
    return float((w * xx).sum() / tot), float((w * yy).sum() / tot), tot


def diff_centroid(flux, in_idx, out_idx, weight_mask, n_boot=200, seed=0):
    """Difference image D = median(out) - median(in); centroid + bootstrap sigma."""
    d_img = (np.nanmedian(flux[out_idx], axis=0)
             - np.nanmedian(flux[in_idx], axis=0))
    cx, cy, tot = wcentroid(d_img, weight_mask)
    rng = np.random.default_rng(seed)
    ni, no = len(in_idx), len(out_idx)
    boots = []
    for _ in range(n_boot):
        bi = rng.choice(in_idx, size=ni, replace=True)
        bo = rng.choice(out_idx, size=no, replace=True)
        db = (np.nanmedian(flux[bo], axis=0)
              - np.nanmedian(flux[bi], axis=0))
        bx, by, _ = wcentroid(db, weight_mask)
        if np.isfinite(bx):
            boots.append((bx, by))
    boots = np.array(boots)
    if len(boots) > 10:
        sx, sy = float(np.std(boots[:, 0])), float(np.std(boots[:, 1]))
    else:
        sx = sy = np.nan
    return dict(cx=cx, cy=cy, sx=sx, sy=sy, weight=tot,
                n_in=ni, n_out=no, n_boot=len(boots), d_img=d_img)


def gaia_neighbours(ra, dec, radius_arcsec=90.0):
    """Gaia DR3 sources around the target, nearest first."""
    coord = SkyCoord(ra=ra * u.deg, dec=dec * u.deg)
    try:
        tab = Catalogs.query_region(coord, radius=radius_arcsec * u.arcsec,
                                    catalog="Gaia")
    except Exception as e:
        return [], "query failed: %s" % e
    if len(tab) == 0:
        return [], "no Gaia sources in radius"
    out = []
    for row in tab:
        sep = coord.separation(
            SkyCoord(ra=float(row["ra"]) * u.deg,
                     dec=float(row["dec"]) * u.deg)).arcsec
        out.append(dict(ra=float(row["ra"]), dec=float(row["dec"]),
                        g=float(row["phot_g_mean_mag"]),
                        sep_arcsec=float(sep),
                        source_id=str(row["source_id"])))
    out.sort(key=lambda r: r["sep_arcsec"])
    return out, "ok"


def ephemeris_check(tpfs, period, t0, duration_d):
    """Fold all sectors SAP flux on the pipeline ephemeris; measure the
    phase offset of the dip. Returns (t0_used, offset_days, note)."""
    ph_all, fl_all = [], []
    for tpf in tpfs:
        try:
            lc = tpf.to_lightcurve(aperture_mask=tpf.pipeline_mask)
            lc = lc.remove_nans().normalize()
            ph = ((lc.time.value - t0 + 0.5 * period) % period) - 0.5 * period
            ph_all.append(ph)
            fl_all.append(lc.flux.value)
        except Exception:
            continue
    if not ph_all:
        return t0, np.nan, "no light curves for fold check"
    ph = np.concatenate(ph_all)
    fl = np.concatenate(fl_all)
    bw = max(duration_d / 4.0, 0.01)  # bin width in days
    edges = np.arange(-2.5 * duration_d, 2.5 * duration_d + bw, bw)
    cents, med = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (ph >= a) & (ph < b)
        if m.sum() >= 5:
            cents.append(0.5 * (a + b))
            med.append(np.nanmedian(fl[m]))
    if not cents:
        return t0, np.nan, "fold bins empty"
    cents = np.array(cents)
    med = np.array(med)
    i = int(np.argmin(med))
    offset = float(cents[i])
    if abs(offset) > 0.25 * duration_d:
        return t0 + offset, offset, ("dip offset %.3f d (%.2f x duration); "
                                     "t0 corrected" % (offset, abs(offset) / duration_d))
    return t0, offset, "dip at phase %.3f d, within tolerance" % offset


def combine_sectors(sectors):
    """Inverse-variance weighted mean shift over good sectors."""
    good = [s for s in sectors if s.get("ok")
            and np.isfinite(s["diff_sx"]) and np.isfinite(s["diff_sy"])
            and s["diff_sx"] > 0 and s["diff_sy"] > 0]
    if not good:
        return None
    wx = np.array([1.0 / s["diff_sx"] ** 2 for s in good])
    wy = np.array([1.0 / s["diff_sy"] ** 2 for s in good])
    dx = float(np.sum(wx * np.array([s["dx_arcsec"] for s in good]))
               / np.sum(wx))
    dy = float(np.sum(wy * np.array([s["dy_arcsec"] for s in good]))
               / np.sum(wy))
    sx = float(np.sqrt(1.0 / np.sum(wx))) * PIX_SCALE
    sy = float(np.sqrt(1.0 / np.sum(wy))) * PIX_SCALE
    r = float(np.hypot(dx, dy))
    if r > 0:
        sr = float(np.sqrt((dx * sx) ** 2 + (dy * sy) ** 2) / r)
    else:
        sr = float(np.hypot(sx, sy))
    return dict(dx_arcsec=dx, dy_arcsec=dy, sx_arcsec=sx, sy_arcsec=sy,
                r_arcsec=r, sr_arcsec=sr, n_sectors=len(good),
                r_pix=r / PIX_SCALE)


def judge(combined, neighbours, depth_ppm, wmask_cx=None):
    """Verdict from the combined shift + neighbour plausibility."""
    if combined is None or combined["n_sectors"] < 2:
        return ("INCONCLUSIVE",
                "fewer than 2 sectors with a usable TPF centroid")
    r, sr = combined["r_arcsec"], combined["sr_arcsec"]
    if sr > 0.5 * PIX_SCALE:
        return ("INCONCLUSIVE",
                "combined centroid uncertainty %.1f arcsec is too large "
                "to settle the source" % sr)
    sig = r / sr if sr > 0 else 0.0
    if r > 3 * sr and r > 0.5 * PIX_SCALE:
        return ("OFFSET",
                "centroid shift %.1f +/- %.1f arcsec (%.1f sigma, %.2f pix) "
                "is significantly offset from the target"
                % (r, sr, sig, combined["r_pix"]))
    if r < 2 * sr and r < 0.3 * PIX_SCALE:
        return ("ON-TARGET",
                "centroid shift %.1f +/- %.1f arcsec (%.1f sigma, %.2f pix) "
                "is consistent with the target star"
                % (r, sr, sig, combined["r_pix"]))
    return ("INCONCLUSIVE",
            "centroid shift %.1f +/- %.1f arcsec (%.1f sigma) is neither "
            "clearly on-target nor clearly offset" % (r, sr, sig))


def analyse_neighbours(neighbours, target_g, wcs, ap_mask, depth_ppm,
                       diff_cx, diff_cy):
    """For each Gaia source near the stamp: pixel position, in-aperture
    flux fraction, eclipse depth it would need to explain the signal."""
    rows = []
    # Flux of everything inside the aperture (G-band proxy)
    in_ap = []
    for n in neighbours:
        x, y = wcs.all_world2pix(n["ra"], n["dec"], 0)
        n = dict(n)
        n["x"], n["y"] = float(x), float(y)
        ix, iy = int(round(n["x"])), int(round(n["y"]))
        n["in_aperture"] = bool(0 <= ix < ap_mask.shape[1]
                                and 0 <= iy < ap_mask.shape[0]
                                and ap_mask[iy, ix])
        if n["in_aperture"]:
            in_ap.append(n)
        rows.append(n)
    f_tot = sum(10.0 ** (-0.4 * n["g"]) for n in in_ap) or np.nan
    for n in rows:
        f = 10.0 ** (-0.4 * n["g"]) / f_tot if np.isfinite(f_tot) else np.nan
        n["flux_frac_aperture"] = float(f)
        req = (depth_ppm / 1e6) / f if f and f > 0 else np.nan
        n["required_eclipse_depth"] = float(req)
        n["can_produce"] = bool(np.isfinite(req) and req < 1.0)
        if diff_cx is not None:
            n["dist_to_diff_centroid_pix"] = float(
                np.hypot(n["x"] - diff_cx, n["y"] - diff_cy))
    return rows


def plot_candidate(tic, cfg, sectors, combined, neighbours, t0_used, path):
    """Three-panel figure: stamp + centroid, per-sector shifts, folded LC."""
    best = max((s for s in sectors if s.get("ok")),
               key=lambda s: s["n_in"], default=None)
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    # Panel 1: best-sector mean out image, aperture, target, centroid, Gaia.
    ax = axes[0]
    if best is not None:
        img = best["_out_img"]
        vmin = np.nanpercentile(img, 5)
        vmax = np.nanpercentile(img, 99)
        ax.imshow(img, origin="lower", cmap="viridis",
                  vmin=max(vmin, 1), vmax=vmax)
        ap = best["_ap"]
        yy, xx = np.where(ap)
        ax.scatter(xx, yy, s=28, facecolors="none", edgecolors="white",
                   linewidths=0.8, label="pipeline aperture")
        ax.scatter([best["target_x"]], [best["target_y"]], marker="*",
                   s=220, c="red", edgecolors="white", zorder=5,
                   label="target (catalog)")
        if combined is not None:
            cx = best["target_x"] + combined["dx_arcsec"] / PIX_SCALE
            cy = best["target_y"] + combined["dy_arcsec"] / PIX_SCALE
            ax.scatter([cx], [cy], marker="x", s=160, c="cyan",
                       linewidths=2, zorder=5, label="diff centroid")
            ell = Ellipse((cx, cy),
                          width=2 * combined["sx_arcsec"] / PIX_SCALE,
                          height=2 * combined["sy_arcsec"] / PIX_SCALE,
                          fill=False, ec="cyan", lw=1.5)
            ax.add_patch(ell)
        for n in neighbours:
            if n["sep_arcsec"] < 60:
                ax.scatter([n["x"]], [n["y"]], s=60, marker="o",
                           facecolors="none", edgecolors="yellow", lw=1.2)
                ax.annotate("G%.1f" % n["g"], (n["x"], n["y"]),
                            color="yellow", fontsize=8,
                            xytext=(3, 3), textcoords="offset points")
        ax.set_title("Sector %d stamp (best sector)" % best["sector"])
    ax.set_xlabel("column (pix)")
    ax.set_ylabel("row (pix)")
    ax.legend(fontsize=7, loc="upper left")
    # Panel 2: per-sector shifts.
    ax = axes[1]
    for s in sectors:
        if not s.get("ok"):
            continue
        ax.errorbar([s["dx_arcsec"]], [s["dy_arcsec"]],
                    xerr=[s["diff_sx"] * PIX_SCALE],
                    yerr=[s["diff_sy"] * PIX_SCALE],
                    fmt="o", capsize=3, label="S%d" % s["sector"])
    if combined is not None:
        ax.errorbar([combined["dx_arcsec"]], [combined["dy_arcsec"]],
                    xerr=[combined["sx_arcsec"]],
                    yerr=[combined["sy_arcsec"]], fmt="s", ms=8,
                    c="red", capsize=4, label="combined")
    ax.axhline(0, color="grey", lw=0.8)
    ax.axvline(0, color="grey", lw=0.8)
    th = plt.Circle((0, 0), 0.3 * PIX_SCALE, fill=False, ls="--",
                    ec="green", label="0.3 pix")
    ax.add_patch(th)
    ax.set_xlabel("dx from target (arcsec)")
    ax.set_ylabel("dy from target (arcsec)")
    ax.set_title("Difference-image centroid shift")
    ax.legend(fontsize=7)
    ax.set_aspect("equal", adjustable="datalim")
    # Panel 3: folded SAP light curve (all sectors, binned).
    ax = axes[2]
    ph_all, fl_all = [], []
    for s in sectors:
        if not s.get("ok"):
            continue
        try:
            lc = s["_tpf"].to_lightcurve(
                aperture_mask=s["_tpf"].pipeline_mask)
            lc = lc.remove_nans().normalize()
            ph = ((lc.time.value - t0_used + 0.5 * cfg["period"])
                  % cfg["period"]) - 0.5 * cfg["period"]
            ph_all.append(ph / cfg["period"])
            fl_all.append(lc.flux.value)
        except Exception:
            continue
    if ph_all:
        ph = np.concatenate(ph_all)
        fl = np.concatenate(fl_all)
        bins = np.linspace(-0.06, 0.06, 49)
        cents, med = [], []
        for a, b in zip(bins[:-1], bins[1:]):
            m = (ph >= a) & (ph < b)
            if m.sum() >= 5:
                cents.append(0.5 * (a + b))
                med.append(np.nanmedian(fl[m]))
        ax.plot(cents, med, "o-", ms=3)
        ax.axhline(1.0, color="grey", lw=0.8)
        ax.set_xlabel("phase")
        ax.set_ylabel("normalised flux")
        ax.set_title("Folded SAP flux (P=%.4f d)" % cfg["period"])
    fig.suptitle("TIC %d centroid check" % tic, fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def clean(obj):
    """Make an object JSON-serialisable (numpy -> plain types)."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()
                if not str(k).startswith("_")}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float) and (np.isnan(obj) or np.isinf(obj)):
        return None
    return obj


def run_one(tic, cfg):
    print("=== TIC %d ===" % tic, flush=True)
    period, t0, dur = cfg["period"], cfg["t0"], cfg["duration_d"]
    # Download TPFs first (also needed for the ephemeris check).
    tpfs, sector_res = {}, []
    for s in cfg["sectors"]:
        print("  sector %d: downloading TPF..." % s, flush=True)
        tpf, note = get_tpf(tic, s)
        if tpf is None:
            print("    no TPF: %s" % note, flush=True)
            sector_res.append(dict(sector=s, ok=False, tpf_note=note))
        else:
            print("    ok: %s" % note, flush=True)
            tpfs[s] = tpf
    if not tpfs:
        return dict(tic=tic, ok=False,
                    note="no TPF available in any sector")
    t0_used, off, enote = ephemeris_check(list(tpfs.values()), period, t0,
                                          dur)
    print("  ephemeris: %s" % enote, flush=True)
    for s in cfg["sectors"]:
        if s not in tpfs:
            continue
        print("  sector %d: measuring centroid..." % s, flush=True)
        r = process_sector_with_tpf(tpfs[s], s, period, t0_used, dur)
        sector_res.append(r)
        if r.get("ok"):
            print("    shift %+.2f/+%.2f arcsec (sig %.2f/%.2f pix), "
                  "depth %.0f ppm" % (r["dx_arcsec"], r["dy_arcsec"],
                                       r["diff_sx"], r["diff_sy"],
                                       r["depth_meas_ppm"]), flush=True)
        else:
            print("    skipped: %s" % r.get("note"), flush=True)
    good = [r for r in sector_res if r.get("ok")]
    combined = combine_sectors(sector_res)
    if not good:
        print("  no usable sectors", flush=True)
        return dict(tic=tic, ok=False, period_days=period, t0_pipeline=t0,
                    t0_used=t0_used, ephemeris_note=enote,
                    sectors=sector_res, combined=None, neighbours=[],
                    verdict="INCONCLUSIVE",
                    verdict_reason="no sector produced a usable TPF centroid")
    # Gaia neighbours around the target.
    ra, dec = good[0]["ra"], good[0]["dec"]
    neighbours, gnote = gaia_neighbours(ra, dec)
    print("  gaia: %s (%d sources)" % (gnote, len(neighbours)), flush=True)
    best = max(good, key=lambda r: r["n_in"]) if good else None
    target_g = neighbours[0]["g"] if neighbours else None
    nb_rows = []
    if best is not None and neighbours:
        dcx = dcy = None
        if combined is not None:
            dcx = best["target_x"] + combined["dx_arcsec"] / PIX_SCALE
            dcy = best["target_y"] + combined["dy_arcsec"] / PIX_SCALE
        nb_rows = analyse_neighbours(neighbours, target_g,
                                     best["_tpf"].wcs, best["_ap"],
                                     cfg["depth_ppm"], dcx, dcy)
    verdict, why = judge(combined, nb_rows, cfg["depth_ppm"])
    # If the shift is significantly offset, check whether it points at a
    # neighbour that can produce the depth; strengthen the verdict text.
    if verdict == "OFFSET" and combined is not None and nb_rows:
        dcx = best["target_x"] + combined["dx_arcsec"] / PIX_SCALE
        dcy = best["target_y"] + combined["dy_arcsec"] / PIX_SCALE
        near = [n for n in nb_rows
                if n.get("dist_to_diff_centroid_pix") is not None
                and n["dist_to_diff_centroid_pix"] < 1.5
                and n["can_produce"]]
        if near:
            n = near[0]
            why += ("; difference centroid lands %.2f pix from Gaia "
                    "G=%.1f neighbour (sep %.1f arcsec), which would need "
                    "a %.0f%% eclipse to produce the %.0f ppm depth"
                    % (n["dist_to_diff_centroid_pix"], n["g"],
                       n["sep_arcsec"],
                       100 * n["required_eclipse_depth"],
                       cfg["depth_ppm"]))
    print("  VERDICT %s: %s" % (verdict, why), flush=True)
    plot_path = os.path.join(OUT, "plots", "tic_%d_centroid.png" % tic)
    try:
        plot_candidate(tic, cfg, sector_res, combined, nb_rows, t0_used,
                       plot_path)
        print("  plot: %s" % plot_path, flush=True)
    except Exception as e:
        print("  plot failed: %s" % e, flush=True)
        plot_path = None
    return dict(tic=tic, ok=True, period_days=period, t0_pipeline=t0,
                t0_used=t0_used, ephemeris_note=enote,
                duration_d=dur, depth_ppm=cfg["depth_ppm"],
                sectors=sector_res, combined=combined,
                neighbours=nb_rows, gaia_note=gnote,
                verdict=verdict, verdict_reason=why,
                plot=os.path.basename(plot_path) if plot_path else None)


def process_sector_with_tpf(tpf, sector, period, t0, duration_d):
    """process_sector, but with an already-downloaded TPF."""
    res = dict(sector=sector, ok=False)
    try:
        qual = np.asarray(tpf.quality)
        tpf = tpf[qual == 0]
    except Exception:
        pass
    try:
        flux = np.array(tpf.flux, dtype=float)
    except Exception:
        flux = np.array(tpf.flux.value, dtype=float)
    time = np.array(tpf.time.value, dtype=float)
    tot = np.nansum(flux, axis=(1, 2))
    keep = np.isfinite(time) & np.isfinite(tot) & (tot > 0)
    flux, time = flux[keep], time[keep]
    if len(time) < 100:
        res["note"] = "too few good cadences (%d)" % len(time)
        return res
    tx, ty, ra, dec = target_pixel(tpf)
    ap = np.asarray(tpf.pipeline_mask, dtype=bool)
    wmask = ndimage.binary_dilation(ap, iterations=1)
    in_m, out_m = transit_windows(time, period, t0, duration_d)
    in_idx = np.where(in_m)[0]
    out_idx = np.where(out_m)[0]
    if len(in_idx) < 10 or len(out_idx) < 50:
        res["note"] = ("too few in/out cadences: %d/%d"
                       % (len(in_idx), len(out_idx)))
        return res
    dc = diff_centroid(flux, in_idx, out_idx, wmask)
    out_img = np.nanmedian(flux[out_idx], axis=0)
    in_img = np.nanmedian(flux[in_idx], axis=0)
    ocx, ocy, _ = wcentroid(out_img, ap)
    icx, icy, _ = wcentroid(in_img, ap)
    f_out = float(np.nansum(out_img[ap]))
    f_in = float(np.nansum(in_img[ap]))
    depth_meas = 1e6 * (f_out - f_in) / f_out if f_out > 0 else np.nan
    res.update(dict(ok=True, target_x=tx, target_y=ty, ra=ra, dec=dec,
                    diff_cx=dc["cx"], diff_cy=dc["cy"],
                    diff_sx=dc["sx"], diff_sy=dc["sy"],
                    dx_pix=dc["cx"] - tx, dy_pix=dc["cy"] - ty,
                    dx_arcsec=(dc["cx"] - tx) * PIX_SCALE,
                    dy_arcsec=(dc["cy"] - ty) * PIX_SCALE,
                    out_cx=ocx, out_cy=ocy, in_cx=icx, in_cy=icy,
                    depth_meas_ppm=depth_meas,
                    n_in=dc["n_in"], n_out=dc["n_out"],
                    n_cad=len(time), shape=list(flux.shape[1:])))
    res["_tpf"] = tpf
    res["_d_img"] = dc["d_img"]
    res["_out_img"] = out_img
    res["_wmask"] = wmask
    res["_ap"] = ap
    return res


def fmt(x, nd=2):
    return ("%." + str(nd) + "f") % x if x is not None and np.isfinite(x) \
        else "n/a"


def write_report(results):
    lines = ["# Centroid checks — TIC 191600157 and TIC 195084901",
             "",
             "Difference-image centroid test on SPOC Target Pixel Files: "
             "D = median(out-of-transit) - median(in-transit) over local "
             "windows; the flux-weighted centroid of D locates the transit "
             "source. Compared with the target catalog position (TPF WCS) "
             "and nearby Gaia DR3 stars. TESS pixel = 21 arcsec. "
             "Uncertainties are 1-sigma from 200 bootstrap resamples of "
             "the in/out cadences.",
             ""]
    for r in results:
        tic = r["tic"]
        lines.append("## TIC %d — %s" % (tic, r.get("verdict", "?")))
        lines.append("")
        if not r.get("ok"):
            lines.append("No usable data: %s" % r.get("note", ""))
            lines.append("")
            continue
        lines.append("Period %.4f d, t0 (pipeline) %.4f BTJD, t0 used %.4f. "
                     "%s" % (r["period_days"], r["t0_pipeline"],
                                r["t0_used"], r["ephemeris_note"]))
        lines.append("")
        lines.append("| sector | shift dx (arcsec) | shift dy (arcsec) | "
                     "sigma (pix) | depth seen (ppm) | n_in/n_out |")
        lines.append("|---|---|---|---|---|---|")
        for s in r["sectors"]:
            if s.get("ok"):
                lines.append("| %d | %s | %s | %s/%s | %s | %d/%d |"
                             % (s["sector"], fmt(s["dx_arcsec"]),
                                fmt(s["dy_arcsec"]),
                                fmt(s["diff_sx"]), fmt(s["diff_sy"]),
                                fmt(s["depth_meas_ppm"], 0),
                                s["n_in"], s["n_out"]))
            else:
                lines.append("| %d | — | — | — | — | %s |"
                             % (s["sector"], s.get("tpf_note",
                                                   s.get("note", ""))))
        lines.append("")
        c = r.get("combined")
        if c:
            lines.append("Combined shift: **%s +/- %s arcsec** "
                         "(dx %s +/- %s, dy %s +/- %s; %.2f pix, "
                         "%.1f sigma, %d sectors)."
                         % (fmt(c["r_arcsec"]), fmt(c["sr_arcsec"]),
                            fmt(c["dx_arcsec"]), fmt(c["sx_arcsec"]),
                            fmt(c["dy_arcsec"]), fmt(c["sy_arcsec"]),
                            c["r_pix"],
                            c["r_arcsec"] / c["sr_arcsec"]
                            if c["sr_arcsec"] > 0 else 0,
                            c["n_sectors"]))
        lines.append("")
        lines.append("**Verdict: %s** — %s" % (r["verdict"],
                                               r["verdict_reason"]))
        lines.append("")
        nb = [n for n in r.get("neighbours", [])
              if n["sep_arcsec"] < 60]
        if nb:
            lines.append("Gaia neighbours within 60 arcsec (G, separation, "
                         "flux fraction in aperture, eclipse depth needed "
                         "to explain the signal):")
            lines.append("")
            lines.append("| Gaia source | G | sep (arcsec) | in aperture | "
                         "flux frac | eclipse needed | can produce |")
            lines.append("|---|---|---|---|---|---|---|")
            for n in nb:
                lines.append("| %s | %.2f | %.1f | %s | %.3f | %s | %s |"
                             % (n["source_id"], n["g"], n["sep_arcsec"],
                                "yes" if n["in_aperture"] else "no",
                                n["flux_frac_aperture"],
                                ("%.0f%%"
                                 % (100 * n["required_eclipse_depth"])
                                 if np.isfinite(
                                     n["required_eclipse_depth"]) else "n/a"),
                                "yes" if n["can_produce"] else "no"))
            lines.append("")
        if r.get("plot"):
            lines.append("Plot: `plots/%s`" % r["plot"])
            lines.append("")
    with open(os.path.join(OUT, "centroid_report.md"), "w") as f:
        f.write("\n".join(lines))


def main():
    results = []
    for tic, cfg in TARGETS.items():
        try:
            results.append(run_one(tic, cfg))
        except Exception as e:
            import traceback
            traceback.print_exc()
            results.append(dict(tic=tic, ok=False,
                                note="run failed: %s" % e))
    with open(os.path.join(OUT, "results.json"), "w") as f:
        json.dump(clean(results), f, indent=1)
    write_report(results)
    print("=== SUMMARY ===")
    for r in results:
        print("TIC %d: %s" % (r["tic"], r.get("verdict", "?")))


if __name__ == "__main__":
    main()
