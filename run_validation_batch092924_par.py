# Dec 15 2026 watcher validation: 9 new UNCERTAIN from run 2026-12-15T0200.
# Refine ephemeris first (Dec 14 lesson), refined centroid in parallel,
# then TRICERATOPS in 3 shards. Reuses run_validation_2026_12_15 (patched
# copy of the Dec 14 backlog validator).
import json, os, subprocess, sys, traceback
sys.setrecursionlimit(3000)
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_validation_batch092924 as V

def one(tic):
    import run_centroid_checks as rc
    orig = rc.get_tpf
    rc.get_tpf = lambda t, s: orig(t, s, tries=2, timeout_s=90)
    eph = json.load(open(os.path.join(V.OUT, "refined_ephemeris.json")))[str(tic)]
    c = V.load_cands()[tic]
    cfg = dict(period=eph["period"], t0=eph["t0"], duration_d=c["duration_d"],
               depth_ppm=eph["depth_ppm"], sectors=c["sectors"])
    path = os.path.join(V.OUT, "centroid_refined_tic_%d.json" % tic)
    if os.path.exists(path):
        print("skip", tic, flush=True); return tic
    try:
        res = rc.run_one(tic, cfg)
    except Exception:
        traceback.print_exc()
        res = dict(tic=tic, ok=False, verdict='ERROR', verdict_reason=traceback.format_exc()[-500:])
    res["refined_ephemeris"] = eph
    json.dump(rc.clean(res), open(path, 'w'), indent=1)
    print("DONE", tic, res.get("verdict"), flush=True)
    return tic

if __name__ == "__main__":
    cands = V.load_cands(); V.catalog(); eph = {}
    for tic in V.TICS:
        c = cands[tic]; t, fl, er, exp, used = V.stitched(tic, c["sectors"])
        P, t0, d = V.refine_ephemeris(t, fl, c["period"], c["t0"], c["duration_d"])
        eph[str(tic)] = dict(period=P, t0=t0, depth_ppm=float(d * 1e6),
                             period_pipeline=c["period"], t0_pipeline=c["t0"],
                             depth_pipeline_ppm=c["depth_ppm"])
        print("eph", tic, "P %.7f dP/P %+.5f t0off %+.4f depth %.0f pipe %.0f" %
              (P, P / c["period"] - 1, t0 - c["t0"], d * 1e6, c["depth_ppm"]), flush=True)
    json.dump(eph, open(os.path.join(V.OUT, "refined_ephemeris.json"), "w"), indent=1)
    with Pool(4, maxtasksperchild=1) as p:
        print(p.map(one, V.TICS), flush=True)
    results = [json.load(open(os.path.join(V.OUT, "centroid_refined_tic_%d.json" % t))) for t in V.TICS]
    json.dump(results, open(os.path.join(V.OUT, "centroid_refined_results.json"), "w"), indent=1)
    for r in results:
        comb = r.get("combined") or {}
        print("CENT", r["tic"], r.get("verdict"), comb.get("r_arcsec"),
              comb.get("sr_arcsec"), comb.get("n_sectors"), flush=True)
    procs = []
    for i in range(3):
        log = open(os.path.join(V.OUT, "run_tri_par%d.log" % i), "w")
        procs.append(subprocess.Popen(
            [sys.executable, os.path.join(V.REPO, "run_validation_batch092924_tri_par.py"), str(i), "3"],
            cwd=V.REPO, stdout=log, stderr=subprocess.STDOUT))
    codes = [p.wait() for p in procs]
    print("tri shard exit codes", codes, flush=True)
    merged = []
    for i in range(3):
        pth = os.path.join(V.OUT, "par%d" % i, "triceratops_results.json")
        if os.path.exists(pth):
            merged += json.load(open(pth))
    merged.sort(key=lambda r: V.TICS.index(r["tic"]) if r["tic"] in V.TICS else 99)
    json.dump(merged, open(os.path.join(V.OUT, "triceratops_results.json"), "w"), indent=1)
    for r in merged:
        print("TRI", r["tic"], r.get("FPP"), r.get("NFPP"), flush=True)
    print("ALL-DONE", flush=True)
