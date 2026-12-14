import json, os, sys, traceback; sys.setrecursionlimit(3000)
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_validation_backlog_2026_12_14 as V
TPF_TICS=V.TICS
def one(tic):
 import run_centroid_checks as rc
 orig=rc.get_tpf
 rc.get_tpf=lambda t,s: orig(t,s,tries=2,timeout_s=90)
 eph=json.load(open(os.path.join(V.OUT,"refined_ephemeris.json")))[str(tic)]
 c=V.load_cands()[tic]
 cfg=dict(period=eph["period"],t0=eph["t0"],duration_d=c["duration_d"],depth_ppm=eph["depth_ppm"],sectors=c["sectors"])
 path=os.path.join(V.OUT,"centroid_refined_tic_%d.json"%tic)
 if os.path.exists(path):
  print("skip",tic,flush=True); return tic
 try: res=rc.run_one(tic,cfg)
 except Exception:
  traceback.print_exc(); res=dict(tic=tic,ok=False,verdict="ERROR",verdict_reason=traceback.format_exc()[-500:])
 res["refined_ephemeris"]=eph
 json.dump(rc.clean(res),open(path,"w"),indent=1)
 print("DONE",tic,res.get("verdict"),flush=True)
 return tic
if __name__=="__main__":
 cands=V.load_cands(); V.catalog(); eph={}
 for tic in V.TICS:
  c=cands[tic]; t,fl,er,exp,used=V.stitched(tic,c["sectors"])
  P,t0,d=V.refine_ephemeris(t,fl,c["period"],c["t0"],c["duration_d"])
  eph[str(tic)]=dict(period=P,t0=t0,depth_ppm=float(d*1e6),period_pipeline=c["period"],t0_pipeline=c["t0"],depth_pipeline_ppm=c["depth_ppm"])
  print("eph",tic,"P %.7f dP/P %+.5f t0off %+.4f depth %.0f pipe %.0f"%(P,P/c["period"]-1,t0-c["t0"],d*1e6,c["depth_ppm"]),flush=True)
 json.dump(eph,open(os.path.join(V.OUT,"refined_ephemeris.json"),"w"),indent=1)
 with Pool(5, maxtasksperchild=1) as p: print(p.map(one,TPF_TICS),flush=True)
 results=[json.load(open(os.path.join(V.OUT,"centroid_refined_tic_%d.json"%t))) for t in TPF_TICS]
 json.dump(results,open(os.path.join(V.OUT,"centroid_refined_results.json"),"w"),indent=1)
 for r in results:
  comb=r.get("combined") or {}
  print("CENT",r["tic"],r.get("verdict"),comb.get("r_arcsec"),comb.get("sr_arcsec"),comb.get("n_sectors"),flush=True)
 V.triceratops(cands,results)
 print("ALL-DONE",flush=True)
