"""Run the section 5 vetting checks on Test 2's geometrically plausible passes.

Selects verdict == 'pass' candidates from runs/test2/candidates.json with
dur/P <= 0.12, top 20 by combined SNR, and vets each with the same checks
as Test 1 (fold shape, secondary eclipse, raw-transit inspection,
stellar parameters, fresh catalog re-check). Writes
runs/test2-vetting/vetting.json, vetting_report.md and plots/.
A survivor is a candidate for further follow-up, never a discovery.
"""
import json
import sys
import time
import traceback
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from planet_hunt import vet
from run_vetting import vet_candidate

CANDIDATES_JSON = PROJECT_ROOT / "runs" / "test2" / "candidates.json"
OUT_DIR = PROJECT_ROOT / "runs" / "test2-vetting"
MAX_VET = 20
DUR_P_MAX = 0.12


def select_candidates():
    recs = json.loads(CANDIDATES_JSON.read_text())
    plausible = []
    for r in recs:
        if r.get("verdict") != "pass":
            continue
        best = r.get("best") or {}
        p = best.get("period_days")
        d = best.get("duration_hours")
        if not p or not d:
            continue
        dur_p = (d / 24.0) / p
        if dur_p <= DUR_P_MAX:
            plausible.append((r.get("coarse_combined_snr") or 0.0, dur_p, r))
    plausible.sort(key=lambda t: -t[0])
    chosen = plausible[:MAX_VET]
    print(f"Plausible passes: {len(plausible)}; vetting top {len(chosen)} by combined SNR", flush=True)
    for snr, dur_p, r in chosen:
        b = r["best"]
        print(f"  TIC {r['tic']}: P={b['period_days']:.4f} d depth={b['depth_ppm']:.0f} ppm SNR={snr:.1f} dur/P={dur_p:.3f}", flush=True)
    return [r for _, _, r in chosen]


def write_report(results, catalog, out_dir):
    lines = ["# Test 2 vetting report", "",
             "Section 5 vetting of the geometrically plausible Test 2 passes "
             "(dur/P <= 0.12, top 20 by combined SNR). "
             "A survivor is a candidate for further follow-up, never a discovery.", "",
             "## Summary", "",
             "| TIC | P (d) | Depth (ppm) | Shape | Secondary | Transits | Rp (R_earth) | Verdict |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        shape = (r.get("fold_shape") or {}).get("shape", "?")
        sec = r.get("secondary") or {}
        sec_s = f"{sec.get('depth_ppm'):.0f} ppm / {sec.get('snr')} sig" if sec.get("depth_ppm") is not None else "n/a"
        ts = r.get("transit_summary") or {}
        tr_s = f"{ts.get('n_transits', 0)} ({ts.get('n_missing', 0)} missing)" if ts else "n/a"
        rp = r.get("implied_radius_rearth")
        lines.append(f"| {r['tic']} | {r['pilot']['period_days']:.4f} | {r['pilot']['depth_ppm']:.0f} | {shape} | {sec_s} | {tr_s} | {rp:.1f} | {r.get('verdict', '?')} |" if rp is not None else
                     f"| {r['tic']} | {r['pilot']['period_days']:.4f} | {r['pilot']['depth_ppm']:.0f} | {shape} | {sec_s} | {tr_s} | n/a | {r.get('verdict', '?')} |")
    lines += ["", "## Catalog re-check", "",
              f"TOI matches: {catalog.get('toi') or 'none'}",
              f"Confirmed-planet matches: {catalog.get('confirmed') or 'none'}",
              f"CTOI matches: {catalog.get('ctoi') or 'none'}",
              f"Query errors: {catalog.get('errors') or 'none'}", ""]
    for r in results:
        lines += [f"## TIC {r['tic']} — {r.get('verdict', '?')}", ""]
        p = r["pilot"]
        lines.append(f"Pilot: P={p['period_days']:.4f} d, depth={p['depth_ppm']:.0f} ppm, duration={p['duration_hours']:.2f} h, combined SNR={p['combined_snr']:.1f}, sectors={p['sectors']}, best sector={p['best_sector']}.")
        lines.append(f"Re-run reproduced: {r.get('rerun', {}).get('reproduced')} ({r.get('rerun', {}).get('detail', '')}).")
        shape = r.get("fold_shape") or {}
        lines.append(f"Fold shape: {shape.get('shape')} (fitted width {shape.get('fitted_width_hours')} h, centre/shoulder ratio {shape.get('shape_ratio')}, box chi2 {shape.get('box_chi2')} vs triangle {shape.get('triangle_chi2')}).")
        sec = r.get("secondary") or {}
        lines.append(f"Secondary eclipse (best sector): {sec.get('depth_ppm')} ppm at {sec.get('snr')} sigma; all-sector median { (r.get('secondary_all_sectors') or {}).get('median_depth_ppm')} ppm, max SNR {(r.get('secondary_all_sectors') or {}).get('max_snr')}.")
        ts = r.get("transit_summary") or {}
        lines.append(f"Transits measured: {ts.get('n_transits')} across sectors {ts.get('sectors_with_transits')}; median depth {ts.get('median_depth_ppm')} ppm (median per-transit SE {ts.get('median_depth_se_ppm')} ppm), std {ts.get('depth_std_ppm')} ppm, naive missing count {ts.get('n_missing')}, flares {ts.get('n_flare')}, ramps {ts.get('n_ramp')}; odd median {ts.get('odd_median_ppm')} ppm, even median {ts.get('even_median_ppm')} ppm.")
        sh = r.get("shallow_transits") or {}
        lines.append(f"Shallow transits vs own sector depth: {sh.get('n_shallow')} of {sh.get('n_well_measured')} well-measured transits >3 sigma shallow.")
        st = r.get("stellar") or {}
        lines.append(f"Stellar: Teff={st.get('teff_k')} K, log g={st.get('logg')}, R={st.get('rad_rsun')} R_sun, M={st.get('mass_msun')} M_sun, contratio={st.get('contratio')}; implied Rp={r.get('implied_radius_rearth')} R_earth; expected central duration {r.get('expected_central_duration_hours')} h (measured/expected {r.get('duration_ratio')}).")
        lines.append(f"Catalog: {r.get('catalog')}.")
        lines.append(f"Plots: {r.get('fold_plot')}, {r.get('transit_gallery_plot')}.")
        lines.append(f"Verdict: **{r.get('verdict', '?')}** — {'; '.join(r.get('reasons', []))}.")
        lines.append("")
    (out_dir / "vetting_report.md").write_text("\n".join(lines))
    return out_dir / "vetting_report.md"


def main():
    plots_dir = OUT_DIR / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    chosen = select_candidates()
    pilot = {c["tic"]: c for c in json.loads(CANDIDATES_JSON.read_text())}
    tics = [r["tic"] for r in chosen]
    print("Catalog re-check for the vetted candidates...", flush=True)
    catalog = vet.catalog_recheck(tics)
    print(f"  TOI: {catalog['toi']}; confirmed: {catalog['confirmed']}; CTOI: {catalog['ctoi']}; errors: {catalog['errors']}", flush=True)
    results = []
    for tic in tics:
        print(f"=== TIC {tic} ===", flush=True)
        try:
            results.append(vet_candidate(tic, pilot[tic], catalog, PROJECT_ROOT, plots_dir))
        except Exception:
            print(f"  UNEXPECTED ERROR vetting TIC {tic}:\n{traceback.format_exc()}", flush=True)
            results.append({"tic": int(tic), "verdict": "UNCERTAIN",
                            "reasons": ["vetting crashed; see log"], "error": traceback.format_exc()})
    (OUT_DIR / "vetting.json").write_text(json.dumps(results, indent=2))
    report_path = write_report(results, catalog, OUT_DIR)
    counts = {}
    for r in results:
        counts[r.get("verdict", "?")] = counts.get(r.get("verdict", "?"), 0) + 1
    print(f"Done. Verdicts: {counts}", flush=True)
    print(f"Report: {report_path}", flush=True)


if __name__ == "__main__":
    main()
