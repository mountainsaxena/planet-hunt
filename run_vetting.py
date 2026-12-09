"""Run the section 5 vetting checks on the 7 geometrically plausible
Test 1 candidates.

For each candidate: re-run the pipeline (section 5 step 2), then fold
shape, secondary eclipse, raw-transit inspection and stellar-parameter
checks (step 4), with a fresh catalog re-check (step 3) up front.
Writes runs/test1-vetting/vetting.json, vetting_report.md and plots.
A survivor is a candidate for further follow-up, never a discovery.
"""

import json
import math
import time
import traceback
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: no display on the Mini
import matplotlib.pyplot as plt
import numpy as np

from planet_hunt import vet
from planet_hunt.batch import run_star
from planet_hunt.fetch import fetch_lightcurves
from planet_hunt.search import clean_and_flatten

CANDIDATES = [
    238487061,
    346927081,
    324842897,
    238560388,
    114684259,
    246904264,
    157019050,
]


def plot_fold_and_secondary(flat, period, t0, duration_days, shape, out_path, title):
    """Two-panel figure: primary fold zoomed on the transit, and the
    phase-0.5 fold where a secondary eclipse would sit."""
    time = flat.time.value
    flux = flat.flux.value
    phase = ((time - t0 + 0.5 * period) % period) - 0.5 * period
    width = shape.get("fitted_width_hours", duration_days * 24.0) / 24.0
    box_depth = shape.get("box_depth_ppm", 0.0) / 1e6

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    # Primary fold.
    ax = axes[0]
    m = np.abs(phase) < 1.5 * width
    folded_phase = phase[m]
    folded_flux = flux[m]
    ax.scatter(folded_phase, folded_flux, s=1, alpha=0.25, color="gray")
    bin_w = width / 8.0
    edges = np.arange(-1.5 * width, 1.5 * width + bin_w, bin_w)
    bc, bf = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        vals = folded_flux[(folded_phase >= lo) & (folded_phase < hi)]
        if len(vals) >= 3:
            bc.append(0.5 * (lo + hi))
            bf.append(float(np.median(vals)))
    ax.scatter(bc, bf, s=22, color="tab:blue", zorder=3)
    xs = np.linspace(-1.5 * width, 1.5 * width, 200)
    ax.plot(xs, np.where(np.abs(xs) < width / 2.0, 1.0 - box_depth, 1.0),
            color="tab:red", lw=1.5, label="box fit")
    ax.set_xlabel("Phase (days from transit centre)")
    ax.set_ylabel("Normalised flux")
    ax.set_title(f"Primary fold ({shape.get('shape', '?')}-shaped)")
    ax.legend()
    # Secondary fold.
    ax = axes[1]
    ph = np.mod(time, period)
    sec_centre = (t0 % period + 0.5 * period) % period
    d = np.abs(ph - sec_centre)
    d = np.minimum(d, period - d)
    m = d < 3.0 * width
    sec_phase = np.where(ph[m] - sec_centre > period / 2.0, ph[m] - sec_centre - period, ph[m] - sec_centre)
    sec_flux = flux[m]
    ax.scatter(sec_phase, sec_flux, s=1, alpha=0.25, color="gray")
    bc, bf = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        vals = sec_flux[(sec_phase >= lo) & (sec_phase < hi)]
        if len(vals) >= 3:
            bc.append(0.5 * (lo + hi))
            bf.append(float(np.median(vals)))
    ax.scatter(bc, bf, s=22, color="tab:blue", zorder=3)
    ax.axvspan(-width / 2.0, width / 2.0, color="tab:orange", alpha=0.2)
    ax.set_xlabel("Phase (days from secondary centre)")
    ax.set_title("Secondary eclipse (phase 0.5)")
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_transit_gallery(collection, transits, period, duration_days, out_path, title):
    """Raw (unflattened, sector-median normalised) light curve around up
    to 12 evenly spaced transits. A real transit dips in the raw data
    too; a flattening artefact does not."""
    import math as _math

    picks = transits
    if len(picks) > 12:
        idx = np.linspace(0, len(picks) - 1, 12).round().astype(int)
        picks = [picks[i] for i in sorted(set(idx))]
    n = len(picks)
    if n == 0:
        return None
    cols = 4
    rows = int(_math.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(12, 3.0 * rows), sharex=True, sharey=True)
    axes = np.atleast_2d(axes)
    by_sector = {}
    for lc in collection:
        by_sector[lc.meta.get("SECTOR")] = lc
    for ax, tr in zip(axes.flat, picks):
        lc = by_sector.get(tr["sector"])
        if lc is None:
            ax.set_visible(False)
            continue
        raw = lc.remove_nans()
        t = raw.time.value
        f = raw.flux.value / np.nanmedian(raw.flux.value)
        centre = tr["centre_btjd"]
        m = np.abs(t - centre) < 0.25  # +/-6 h
        ax.scatter((t[m] - centre) * 24.0, f[m], s=4, alpha=0.5, color="gray")
        ax.axvspan(-duration_days * 12.0, duration_days * 12.0, color="tab:blue", alpha=0.12)
        ax.set_title(f"S{tr['sector']} e{tr['epoch']} {tr['depth_ppm']:.0f} ppm", fontsize=9)
        ax.set_xlabel("hours from centre")
    for ax in axes.flat[n:]:
        ax.set_visible(False)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def vet_candidate(tic, pilot_rec, catalog, root, plots_dir):
    """Vet one candidate. Never raises: failures are recorded in the
    returned dict."""
    started = time.time()
    out = {"tic": int(tic)}
    best = pilot_rec["best"]
    ps = [r for r in pilot_rec.get("per_sector", []) if r.get("sector") == pilot_rec.get("best_sector")]
    sector_period = ps[0]["period_days"] if ps and ps[0].get("period_days") else best["period_days"]
    out["pilot"] = {
        "period_days": best["period_days"],
        "depth_ppm": best["depth_ppm"],
        "duration_hours": best["duration_hours"],
        "combined_snr": pilot_rec.get("coarse_combined_snr"),
        "sectors": pilot_rec.get("sectors"),
        "best_sector": pilot_rec.get("best_sector"),
        "odd_even_ratio": pilot_rec.get("odd_even_ratio"),
        "per_sector_depth_ratio": pilot_rec.get("per_sector_depth_ratio"),
    }
    out["primary_depth_ppm"] = best["depth_ppm"]

    # Step 2: re-run the pipeline and check it reproduces.
    try:
        rr = run_star(tic, pilot_rec["tmag"], root)
        reproduced = (
            rr.get("status") == "ok"
            and rr.get("verdict") == "pass"
            and abs(rr["best"]["period_days"] - best["period_days"]) / best["period_days"] < 0.02
            and 0.67 < rr["best"]["depth_ppm"] / best["depth_ppm"] < 1.5
        )
        out["rerun"] = {
            "reproduced": bool(reproduced),
            "status": rr.get("status"),
            "verdict": rr.get("verdict"),
            "period_days": (rr.get("best") or {}).get("period_days"),
            "depth_ppm": (rr.get("best") or {}).get("depth_ppm"),
            "detail": rr.get("error", ""),
        }
    except Exception as exc:  # noqa: BLE001 - record, don't crash the batch
        out["rerun"] = {"reproduced": False, "detail": f"re-run raised: {exc}"}
    print(f"  re-run: reproduced={out['rerun']['reproduced']}", flush=True)

    try:
        collection, _stitched = fetch_lightcurves(tic, cache_dir=str(root / "data"))
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"fetch failed: {exc}"
        out["verdict"] = "UNCERTAIN"
        out["reasons"] = ["could not fetch light curves for vetting"]
        out["elapsed_s"] = time.time() - started
        return out

    flat_best = None
    for lc in collection:
        if lc.meta.get("SECTOR") == pilot_rec.get("best_sector"):
            flat_best = clean_and_flatten(lc)
            break
    if flat_best is None:
        out["error"] = f"best sector {pilot_rec.get('best_sector')} not found"
        out["verdict"] = "UNCERTAIN"
        out["reasons"] = ["best sector missing from fetched light curves"]
        out["elapsed_s"] = time.time() - started
        return out

    # Fold shape on the best sector with its own fit.
    shape = vet.fold_shape(flat_best, sector_period, best["t0"], best["duration_days"])
    out["fold_shape"] = shape
    print(f"  fold shape: {shape.get('shape')} (ratio {shape.get('shape_ratio')})", flush=True)

    # Secondary eclipse: best sector, plus the median across sectors.
    offset_best, _d, _s = vet.sector_fold_offset(
        flat_best.time.value, flat_best.flux.value, sector_period, best["duration_days"]
    )
    if offset_best is not None:
        sec_best = vet.secondary_eclipse(flat_best, sector_period, offset_best, best["duration_days"])
    else:
        sec_best = {"depth_ppm": None, "se_ppm": None, "snr": None, "n_in": 0}
    sec_all = []
    for lc in collection:
        try:
            fl = clean_and_flatten(lc)
        except Exception:  # noqa: BLE001 - skip the bad sector
            continue
        off, _dd, _ss = vet.sector_fold_offset(fl.time.value, fl.flux.value, sector_period, best["duration_days"])
        if off is None:
            continue
        sec_all.append(vet.secondary_eclipse(fl, sector_period, off, best["duration_days"]))
    sec_depths = [s["depth_ppm"] for s in sec_all if s.get("depth_ppm") is not None]
    sec_snrs = [s["snr"] for s in sec_all if s.get("snr") is not None]
    out["secondary"] = sec_best
    out["secondary_all_sectors"] = {
        "n_sectors": len(sec_all),
        "median_depth_ppm": float(np.median(sec_depths)) if sec_depths else None,
        "max_snr": float(np.max(sec_snrs)) if sec_snrs else None,
    }
    print(f"  secondary: {sec_best.get('depth_ppm')} ppm at {sec_best.get('snr')} sigma", flush=True)

    # Raw-transit inspection across all sectors.
    transits = vet.per_transit_check(collection, best["period_days"], best["duration_days"])
    out["transits"] = transits
    depths = np.array([t["depth_ppm"] for t in transits]) if transits else np.array([])
    if len(depths):
        med = float(np.median(depths))
        out["transit_summary"] = {
            "n_transits": len(transits),
            "median_depth_ppm": med,
            "median_depth_se_ppm": float(np.median([t["depth_se_ppm"] for t in transits if t.get("depth_se_ppm") is not None])) if any(t.get("depth_se_ppm") is not None for t in transits) else None,
            "depth_std_ppm": float(np.std(depths)),
            "n_missing": int(np.sum(depths < 0.2 * med)) if med > 0 else 0,
            "n_flare": int(sum(1 for t in transits if t.get("flare"))),
            "n_ramp": int(sum(1 for t in transits if t.get("ramp"))),
            "sectors_with_transits": sorted({t["sector"] for t in transits}),
        }
        # Odd/even split on the measured transits.
        odd = [t["depth_ppm"] for t in transits if t["epoch"] % 2 == 1]
        even = [t["depth_ppm"] for t in transits if t["epoch"] % 2 == 0]
        if odd and even:
            out["transit_summary"]["odd_median_ppm"] = float(np.median(odd))
            out["transit_summary"]["even_median_ppm"] = float(np.median(even))
    print(f"  transits: {out.get('transit_summary', {})}", flush=True)

    # Shallow-transit check against each sector's own pilot depth.
    sector_depths = {
        row["sector"]: row["depth_ppm"]
        for row in pilot_rec.get("per_sector", [])
        if row.get("depth_ppm")
    }
    out["shallow_transits"] = vet.shallow_transit_check(transits, sector_depths)

    # Stellar parameters and implied planet size.
    try:
        stellar = vet.stellar_params(tic)
    except Exception as exc:  # noqa: BLE001
        stellar = {"error": str(exc)}
    out["stellar"] = stellar
    out["implied_radius_rearth"] = vet.implied_radius_rearth(best["depth_ppm"], stellar.get("rad_rsun"))
    dur_exp = vet.expected_central_duration_days(
        best["period_days"], stellar.get("rad_rsun"), stellar.get("mass_msun")
    )
    out["expected_central_duration_hours"] = dur_exp * 24.0 if dur_exp else None
    out["duration_ratio"] = (
        best["duration_days"] / dur_exp if dur_exp and dur_exp > 0 else None
    )
    print(f"  stellar: {stellar}; Rp={out['implied_radius_rearth']} R_earth; dur ratio={out['duration_ratio']}", flush=True)

    # Catalog re-check (shared across candidates).
    out["catalog"] = {
        "toi": [m for m in catalog.get("toi", []) if m["tic"] == int(tic)],
        "confirmed": [m for m in catalog.get("confirmed", []) if m["tic"] == int(tic)],
        "ctoi": [m for m in catalog.get("ctoi", []) if m["tic"] == int(tic)],
        "errors": catalog.get("errors", []),
    }

    # Plots.
    try:
        plot_fold_and_secondary(
            flat_best, sector_period, best["t0"], best["duration_days"], shape,
            str(plots_dir / f"tic_{tic}_fold.png"),
            f"TIC {tic} -- P={best['period_days']:.4f} d, depth={best['depth_ppm']:.0f} ppm",
        )
        out["fold_plot"] = f"plots/tic_{tic}_fold.png"
    except Exception as exc:  # noqa: BLE001
        out["fold_plot_error"] = str(exc)
    try:
        gallery = plot_transit_gallery(
            collection, transits, best["period_days"], best["duration_days"],
            str(plots_dir / f"tic_{tic}_transits.png"),
            f"TIC {tic} -- raw light curve around each transit",
        )
        out["transit_gallery_plot"] = f"plots/tic_{tic}_transits.png" if gallery else None
    except Exception as exc:  # noqa: BLE001
        out["transit_gallery_error"] = str(exc)

    verdict, reasons = vet.decide(out)
    out["verdict"] = verdict
    out["reasons"] = reasons
    out["elapsed_s"] = time.time() - started
    print(f"  VERDICT: {verdict} -- {'; '.join(reasons)}", flush=True)
    return out


def write_report(results, catalog, out_dir):
    lines = ["# Test 1 vetting report", "",
             "Section 5 vetting of the 7 geometrically plausible Test 1 passes. "
             "A survivor is a candidate for further follow-up, never a discovery.",
             "",
             "Final run. Earlier runs found and fixed four bugs in the vetting "
             "code itself: the sector phase offset used fixed 50-bin folds "
             "that dilute short transits at long periods; the TIC catalog "
             "reply is a VOTable, not CSV; the NASA Exoplanet Archive TAP "
             "rejects uppercase parameter names and the TOI table has no "
             "'disposition' column (it is tfopwg_disp) while ps.tic_id is "
             "VARCHAR; and per-transit re-centring picked the single deepest "
             "point, which is a noise outlier for shallow transits. The "
             "missing-transit test is noise-aware, a V-shaped fold needs the "
             "triangle to actually fit better, and the shallow-transit test "
             "compares each transit with its own sector's depth.",
             "", "## Summary", "",
             "| TIC | P (d) | Depth (ppm) | Shape | Secondary | Transits | Rp (R_earth) | Verdict |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        shape = (r.get("fold_shape") or {}).get("shape", "?")
        sec = r.get("secondary") or {}
        sec_s = f"{sec.get('depth_ppm'):.0f} ppm / {sec.get('snr')}σ" if sec.get("depth_ppm") is not None else "n/a"
        ts = r.get("transit_summary") or {}
        tr_s = f"{ts.get('n_transits', 0)} ({ts.get('n_missing', 0)} missing)" if ts else "n/a"
        rp = r.get("implied_radius_rearth")
        lines.append(
            f"| {r['tic']} | {r['pilot']['period_days']:.4f} | {r['pilot']['depth_ppm']:.0f} | "
            f"{shape} | {sec_s} | {tr_s} | {rp:.1f} | {r.get('verdict', '?')} |"
            if rp is not None else
            f"| {r['tic']} | {r['pilot']['period_days']:.4f} | {r['pilot']['depth_ppm']:.0f} | "
            f"{shape} | {sec_s} | {tr_s} | n/a | {r.get('verdict', '?')} |"
        )
    lines += ["",
              "## Catalog re-check",
              "",
              f"TOI matches: {catalog.get('toi') or 'none'}",
              f"Confirmed-planet matches: {catalog.get('confirmed') or 'none'}",
              f"CTOI matches: {catalog.get('ctoi') or 'none'}",
              f"Query errors: {catalog.get('errors') or 'none'}",
              ""]
    for r in results:
        lines += [f"## TIC {r['tic']} — {r.get('verdict', '?')}", ""]
        p = r["pilot"]
        lines.append(
            f"Pilot: P={p['period_days']:.4f} d, depth={p['depth_ppm']:.0f} ppm, "
            f"duration={p['duration_hours']:.2f} h, combined SNR={p['combined_snr']:.1f}, "
            f"sectors={p['sectors']}, best sector={p['best_sector']}."
        )
        lines.append(f"Re-run reproduced: {r.get('rerun', {}).get('reproduced')} "
                     f"({r.get('rerun', {}).get('detail', '')}).")
        shape = r.get("fold_shape") or {}
        lines.append(
            f"Fold shape: {shape.get('shape')} (fitted width {shape.get('fitted_width_hours')} h, "
            f"centre/shoulder ratio {shape.get('shape_ratio')}, "
            f"box chi2 {shape.get('box_chi2')} vs triangle {shape.get('triangle_chi2')})."
        )
        sec = r.get("secondary") or {}
        lines.append(
            f"Secondary eclipse (best sector): {sec.get('depth_ppm')} ppm at "
            f"{sec.get('snr')} sigma; all-sector median "
            f"{(r.get('secondary_all_sectors') or {}).get('median_depth_ppm')} ppm, "
            f"max SNR {(r.get('secondary_all_sectors') or {}).get('max_snr')}."
        )
        ts = r.get("transit_summary") or {}
        lines.append(
            f"Transits measured: {ts.get('n_transits')} across sectors "
            f"{ts.get('sectors_with_transits')}; median depth {ts.get('median_depth_ppm')} ppm "
            f"(median per-transit SE {ts.get('median_depth_se_ppm')} ppm), "
            f"std {ts.get('depth_std_ppm')} ppm, naive missing count {ts.get('n_missing')}, "
            f"flares {ts.get('n_flare')}, ramps {ts.get('n_ramp')}; "
            f"odd median {ts.get('odd_median_ppm')} ppm, even median {ts.get('even_median_ppm')} ppm."
        )
        sh = r.get("shallow_transits") or {}
        lines.append(
            f"Shallow transits vs own sector depth: {sh.get('n_shallow')} of "
            f"{sh.get('n_well_measured')} well-measured transits >3 sigma shallow."
        )
        st = r.get("stellar") or {}
        lines.append(
            f"Stellar: Teff={st.get('teff_k')} K, log g={st.get('logg')}, "
            f"R={st.get('rad_rsun')} R_sun, M={st.get('mass_msun')} M_sun, "
            f"contratio={st.get('contratio')}; implied Rp={r.get('implied_radius_rearth')} R_earth; "
            f"expected central duration {r.get('expected_central_duration_hours')} h "
            f"(measured/expected {r.get('duration_ratio')})."
        )
        lines.append(f"Catalog: {r.get('catalog')}.")
        lines.append(f"Plots: {r.get('fold_plot')}, {r.get('transit_gallery_plot')}.")
        lines.append(f"Verdict: **{r.get('verdict', '?')}** — {'; '.join(r.get('reasons', []))}.")
        lines.append("")
    (out_dir / "vetting_report.md").write_text("\n".join(lines))
    return out_dir / "vetting_report.md"


def main():
    root = Path(__file__).resolve().parent
    out_dir = root / "runs" / "test1-vetting"
    plots_dir = out_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    pilot = {c["tic"]: c for c in json.loads((root / "runs" / "test1" / "candidates.json").read_text())}
    print("Catalog re-check for the 7 candidates...", flush=True)
    catalog = vet.catalog_recheck(CANDIDATES)
    print(f"  TOI: {catalog['toi']}; confirmed: {catalog['confirmed']}; "
          f"CTOI: {catalog['ctoi']}; errors: {catalog['errors']}", flush=True)
    results = []
    for tic in CANDIDATES:
        print(f"=== TIC {tic} ===", flush=True)
        try:
            results.append(vet_candidate(tic, pilot[tic], catalog, root, plots_dir))
        except Exception:
            print(f"  UNEXPECTED ERROR vetting TIC {tic}:\n{traceback.format_exc()}", flush=True)
            results.append({"tic": int(tic), "verdict": "UNCERTAIN",
                            "reasons": ["vetting crashed; see log"], "error": traceback.format_exc()})
    (out_dir / "vetting.json").write_text(json.dumps(results, indent=2))
    report_path = write_report(results, catalog, out_dir)
    counts = {}
    for r in results:
        counts[r.get("verdict", "?")] = counts.get(r.get("verdict", "?"), 0) + 1
    print(f"Done. Verdicts: {counts}", flush=True)
    print(f"Report: {report_path}", flush=True)


if __name__ == "__main__":
    main()
