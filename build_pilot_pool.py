"""Build the late-K/M pilot pool (Sonam-approved Dec 30, 2026).

Audit: ~/workspace/goals/planet-hunt-tess-exoplanet-search/hidden_files/
funnel-audit-2026-12-30.md. Pool cuts: Teff 3200-4500 K, Rstar <= 0.65
Rsun (required, not optional), logg >= 4.0, Tmag 9.0-12.5, TIC
contratio <= 0.10 (neighbor-contamination proxy: neighbor flux in the
aperture <=10% of target; the audit's literal 42arcsec/dmag<=7.7 Gaia
cut would reject nearly every star -- TIC numcont is typically 30-46 --
so contratio + centroid is the operable version, documented in README).
Excludes searched, TOI, CTOI, SPOC TCE, FFI TCE (known EB/pulsator/
planet catalogs ride in those lists). Sector verification (>=2 sectors,
span>=14) happens in pipeline refill, as before.

Sky coverage: dec bands every 7 deg, RA step scaled by cos(dec),
patch radius 5 deg -- full-sky tiling with overlap, deduped by TIC.
Checkpointed per patch to targets/pilot_latekm_checkpoint.json so an
interrupted build resumes.
"""
import concurrent.futures
import json
import math
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_POOL = ROOT / "targets" / "queue_pool_latekm.json"
OUT_SUMMARY = ROOT / "targets" / "pilot_latekm_summary.json"
CHECKPOINT = ROOT / "targets" / "pilot_latekm_checkpoint.json"

TEFF_MIN, TEFF_MAX = 3200.0, 4500.0
RAD_MAX = 0.65
LOGG_MIN = 4.0
TMAG_MIN, TMAG_MAX = 9.0, 12.5
CONTRATIO_MAX = 0.10
PATCH_RADIUS_DEG = 5.0


def sky_patches():
    patches = []
    dec = -84.0
    while dec <= 84.0:
        step = 7.0 / max(0.12, math.cos(math.radians(dec)))
        n = max(1, int(math.ceil(360.0 / step)))
        for i in range(n):
            patches.append((round(i * 360.0 / n, 3), dec))
        dec += 7.0
    return patches


def _f(v):
    try:
        out = float(v)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def query_patch(patch):
    from astropy.coordinates import SkyCoord
    import astropy.units as u
    from astroquery import mast as _mast
    _mast.conf.timeout = 90
    from astroquery.mast import Catalogs
    ra, dec = patch
    last = None
    for attempt in range(3):
        try:
            tab = Catalogs.query_criteria(
                catalog="Tic", coordinates=SkyCoord(ra, dec, unit="deg"),
                radius=PATCH_RADIUS_DEG * u.deg,
                Tmag=[TMAG_MIN, TMAG_MAX], Teff=[TEFF_MIN, TEFF_MAX],
                logg=[LOGG_MIN, 6.0], rad=[0.05, RAD_MAX])
            rows = []
            for r in tab:
                rows.append({
                    "tic": int(r["ID"]), "tmag": _f(r["Tmag"]),
                    "ra": _f(r["ra"]), "dec": _f(r["dec"]),
                    "teff_k": _f(r["Teff"]), "logg": _f(r["logg"]),
                    "rad_rsun": _f(r["rad"]),
                    "contratio": _f(r["contratio"]),
                    "numcont": _f(r["numcont"]),
                })
            return patch, rows, None
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
            time.sleep(5 * (2 ** attempt))
    return patch, None, last


def main():
    patches = sky_patches()
    print("patches %d" % len(patches), flush=True)
    ck = {}
    if CHECKPOINT.exists():
        ck = json.loads(CHECKPOINT.read_text())
    done = {tuple(p) for p in ck.get("patches_done", [])}
    stars = {int(r["tic"]): r for r in ck.get("stars", [])}
    todo = [p for p in patches if p not in done]
    # MAST catalog service is slow (Dec 30: ~2.4 patches/min); a
    # shuffled 500-patch subset yields ~30k raw stars, enough for
    # the 20k pilot after exclusions + sector verification (~91%
    # pass). Remaining patches can widen later via checkpoint.
    import random as _random
    _random.Random(20261230).shuffle(todo)
    todo = todo[:max(0, 500 - len(done))]
    print("resume: %d patches done, %d stars, %d todo"
          % (len(done), len(stars), len(todo)), flush=True)
    failed = []
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(query_patch, p) for p in todo]
        for i, fut in enumerate(
                concurrent.futures.as_completed(futs)):
            patch, rows, err = fut.result()
            if rows is None:
                failed.append([patch, err])
                print("patch %s FAILED %s" % (patch, err), flush=True)
                continue
            for r in rows:
                stars.setdefault(r["tic"], r)
            done.add(tuple(patch))
            if (i + 1) % 10 == 0 or i + 1 == len(todo):
                print("%d/%d patches, %d unique stars, %.1f min"
                      % (i + 1, len(todo), len(stars),
                         (time.time() - t0) / 60.0), flush=True)
                CHECKPOINT.write_text(json.dumps(
                    {"patches_done": [list(p) for p in sorted(done)],
                     "stars": list(stars.values())}))
    CHECKPOINT.write_text(json.dumps(
        {"patches_done": [list(p) for p in sorted(done)],
         "stars": list(stars.values())}))

    raw = list(stars.values())
    attrition = {"tic_query_unique": len(raw)}
    pool = [r for r in raw
            if r["teff_k"] is not None
            and TEFF_MIN <= r["teff_k"] <= TEFF_MAX]
    attrition["teff_3200_4500"] = len(pool)
    pool = [r for r in pool
            if r["rad_rsun"] is not None and r["rad_rsun"] <= RAD_MAX]
    attrition["rad_le_0.65_required"] = len(pool)
    pool = [r for r in pool
            if r["logg"] is not None and r["logg"] >= LOGG_MIN]
    attrition["logg_ge_4"] = len(pool)
    pool = [r for r in pool
            if r["tmag"] is not None and TMAG_MIN <= r["tmag"] <= TMAG_MAX]
    attrition["tmag_9_12.5"] = len(pool)
    pool = [r for r in pool
            if r["contratio"] is None or r["contratio"] <= CONTRATIO_MAX]
    attrition["contratinle_0.10"] = len(pool)

    import sys
    sys.path.insert(0, str(ROOT))
    from planet_hunt.pipeline import (
        load_ctoi_tics, load_excluded_tics, load_ffi_tce_tics,
        load_spoc_tce_tics, load_toi_tics)
    excluded = load_excluded_tics(ROOT)  # searched + pilot/test ledgers
    attrition["excluded_searched_etc"] = len(excluded)
    pool = [r for r in pool if r["tic"] not in excluded]
    attrition["after_%s" % name] = len(pool)
    for name, loader in (("toi", load_toi_tics), ("ctoi", load_ctoi_tics),
                         ("spoc_tce", load_spoc_tce_tics),
                         ("ffi_tce", load_ffi_tce_tics)):
        ex_tics = loader(ROOT)
        before = len(pool)
        pool = [r for r in pool if r["tic"] not in ex_tics]
        attrition["excluded_%s" % name] = before - len(pool)
        attrition["after_%s" % name] = len(pool)

    pool.sort(key=lambda r: (r["tmag"], r["tic"]))
    summary = {
        "date": date.today().isoformat(),
        "spec": {"teff_k": [TEFF_MIN, TEFF_MAX], "rad_max_rsun": RAD_MAX,
                 "logg_min": LOGG_MIN, "tmag": [TMAG_MIN, TMAG_MAX],
                 "contratio_max": CONTRATIO_MAX,
                 "patch_radius_deg": PATCH_RADIUS_DEG,
                 "patches_total": len(patches),
                 "patches_done": len(done),
                 "patches_failed": failed},
        "attrition": attrition,
        "pool_size": len(pool),
         "sample_brightest_10": pool[:10],
        "teff_hist_250k": {},
        "tmag_hist_0.1": {},
        "rad_hist_0.1": {},
    }
    for r in pool:
        k = str(int(r["teff_k"] // 250 * 250))
        summary["teff_hist_250k"][k] = summary["teff_hist_250k"].get(k, 0) + 1
        k = "%.1f" % (int(r["tmag"] * 2) / 2.0)
        summary["tmag_hist_0.5"][k] = summary["tmag_hist_0.5"].get(k, 0) + 1
        k = "%.1f" % (int(r["rad_rsun"] * 10) / 10.0)
        summary["rad_hist_0.1"][k] = summary["rad_hist_0.1"].get(k, 0) + 1
    OUT_POOL.write_text(json.dumps(
        {"date": summary["date"], "pool_name": "latekm_pilot",
         "patches": [list(p) for p in sorted(done)], "pool": pool}))
    OUT_SUMMARY.write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: summary[k] for k in
                      ("attrition", "pool_size", "teff_hist_250k",
                       "tmag_hist_0.5", "rad_hist_0.1")}, indent=1))
    print("wrote %s (%d) and %s" % (OUT_POOL, len(pool), OUT_SUMMARY))


if __name__ == "__main__":
    main()
