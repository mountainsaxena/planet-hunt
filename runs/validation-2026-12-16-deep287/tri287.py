import json, os, sys, time
import numpy as np
REPO=os.getcwd(); sys.path.insert(0,REPO)
OUT=os.path.join(REPO,"runs","validation-2026-12-16-deep287")
import run_validation_2026_12_15 as V
import validation_gaia_patch
P,T0,DUR=1.5468428385379343,2610.9785,0.6125  # trap T14 14.7h
t,fl,er,exptime,used=V.stitched(287226313,[21,48])
print("stitched",len(t),used,"exptime",exptime,flush=True)
dmeas,ni=V.fold_depth(t,fl,P,T0,DUR)
print("median fold depth trap window ppm",dmeas*1e6,"n_in",ni,flush=True)
ph=((t-T0+P/2)%P)-P/2; win=np.abs(ph)<=0.5
bp,bf,ferr0=V.bin_fold(ph[win],fl[win],er[win])
print("binned",len(bp),"ferr0",ferr0,flush=True)
validation_gaia_patch.install(OUT)
from triceratops.triceratops import target
targ=target(ID=287226313,sectors=np.array([21,48]))
print(targ.stars.head(10).to_string(),flush=True)
results=[]
for depth_ppm in (1931,2644,2964):
    bf2=bf.copy()  # actual folded flux, no shifting
    t0=time.time()
    targ.calc_depths(depth_ppm/1e6,all_ap_pixels=None)
    targ.calc_probs(bp,bf2,ferr0,P_orb=P,exptime=exptime,N=50000,verbose=0,parallel=True)
    probs=targ.probs.sort_values("prob",ascending=False)
    probs.to_csv(os.path.join(OUT,"tic_287226313_probs_%dppm.csv"%depth_ppm),index=False)
    by=probs.groupby(["ID","scenario"]).prob.sum().sort_values(ascending=False)
    top=[dict(ID=int(i[0]),scenario=i[1],prob=float(v)) for i,v in by.head(8).items()]
    res=dict(depth_ppm=depth_ppm,FPP=float(targ.FPP),NFPP=float(targ.NFPP),top=top,elapsed_s=time.time()-t0)
    results.append(res); print(res,flush=True)
out=dict(tic=287226313,period=P,t0=T0,duration_d=DUR,median_fold_depth_ppm=float(dmeas*1e6),n_fold_points=int(len(bp)),flux_err_0=float(ferr0),exptime_d=float(exptime),note="depth = trapezoid-fit depth 2644ppm and p2p 2964ppm; TRICERATOPS is shape/duration-blind: calc_probs uses depth+period+scene, not ingress/duration/phase curve",results=results)
json.dump(out,open(os.path.join(OUT,"triceratops_rerun_287226313.json"),"w"),indent=1,default=str)
print("DONE",flush=True)
