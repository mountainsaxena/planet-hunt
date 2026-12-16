import json,os,sys
sys.path.insert(0,os.getcwd())
import numpy as np
import run_validation_2026_12_16_keep_batchA as A
import run_validation_batch092924 as V
from planet_hunt.search import clean_and_flatten,bin_for_search
from lightkurve import LightCurve,read
from astropy.timeseries import BoxLeastSquares
def flat_stitched(tic,sectors):
 T,F,E,used=[],[],[],[]
 for s,f in V.lc_files(tic,sectors):
  lc=read(f); cols=list(lc.columns)
  if "pdcsap_flux" in cols: fl=np.asarray(lc["pdcsap_flux"].value,float); er=np.asarray(lc["pdcsap_flux_err"].value,float); kind="pdcsap"
  elif "kspsap_flux" in cols: fl=np.asarray(lc["kspsap_flux"].value,float); er=np.asarray(lc["kspsap_flux_err"].value,float); kind="kspsap"
  else: fl=np.asarray(lc.flux.value,float); er=np.asarray(lc.flux_err.value,float); kind="flux"
  t=np.asarray(lc.time.value,float)
  if "quality" in cols:
   k=np.asarray(lc["quality"].value)==0; t,fl,er=t[k],fl[k],er[k]
  k=np.isfinite(t)&np.isfinite(fl)&(fl>0); t,fl,er=t[k],fl[k],er[k]
  med=np.nanmedian(fl)
  raw=LightCurve(time=t,flux=fl/med,flux_err=er/med)
  try:
   flat=bin_for_search(clean_and_flatten(raw))
  except Exception as e:
   print(tic,s,"flatten fail",e,flush=True); continue
  tt=np.asarray(flat.time.value,float); ff=np.asarray(flat.flux.value,float); ee=np.asarray(flat.flux_err.value,float)
  k=np.isfinite(tt)&np.isfinite(ff)&np.isfinite(ee)&(ee>0); tt,ff,ee=tt[k],ff[k],ee[k]
  T.append(tt);F.append(ff);E.append(ee);used.append(dict(sector=s,flux=kind,n=int(len(tt))))
 return np.concatenate(T),np.concatenate(F),np.concatenate(E),used
cands=A.load_cands(); out={}
for tic in A.TICS:
 c=cands[tic]; t,fl,er,used=flat_stitched(tic,c["sectors"])
 print(tic,"flat n",len(t),used,flush=True)
 res={}
 for label,P0,t00 in [("pipe",c["period"],c["t0"])]:
  res[label]=A.dstats(t,fl,P0,t00,c["duration_d"])
 P,t0,d=V.refine_ephemeris(t,fl,c["period"],c["t0"],c["duration_d"])
 res["refine_flat"]=dict(period=P,t0=t0,depth_ppm=float(d*1e6),stats=A.dstats(t,fl,P,t0,c["duration_d"]),odd=A.dstats(t,fl,P,t0,c["duration_d"],parity=1),even=A.dstats(t,fl,P,t0,c["duration_d"],parity=0),secondary=A.dstats(t,fl,P,t0,c["duration_d"],phase_off=P/2))
 # coherent BLS scan +-1.5% fine grid
 bls=BoxLeastSquares(t,fl,dy=er)
 grid=np.linspace(c["period"]*0.985,c["period"]*1.015,4000)
 best=None
 for dur in (0.03,0.05,0.08,0.12,0.16,0.2):
  r=bls.power(grid,dur,objective="snr")
  i=int(np.argmax(r.power))
  cand=dict(period=float(r.period[i]),duration_d=dur,snr=float(r.power[i]),depth_ppm=float(r.depth[i]*1e6),t0=float(r.transit_time[i]))
  print(tic,"BLS dur",dur,cand,flush=True)
  if best is None or cand["snr"]>best["snr"]: best=cand
 res["bls_coherent"]=best
 res["bls_stats"]=A.dstats(t,fl,best["period"],best["t0"],best["duration_d"])
 res["used"]=used; res["n_flat"]=int(len(t))
 # per-sector at BLS ephemeris using flat per sector approx via time ranges not stored; skip
 out[str(tic)]=res
 print(tic,json.dumps(res,default=str)[:1200],flush=True)
json.dump(out,open(os.path.join(A.OUT,"coherent_check.json"),"w"),indent=1,default=str)
print("DONE")
