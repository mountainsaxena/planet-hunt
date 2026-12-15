#!/usr/bin/env python3
# TRICERATOPS rerun TIC 319086376 at corrected depths 620-760 ppm
# (deep_319086376.md) + 1049 ppm control, refit ephemeris, neighbor
# TIC 319086381 (14.2 arcsec, G 13.24) explicitly tracked.
# Folded flux: in-transit level shifted to target depth, noise preserved.
import json, os, sys, time
import numpy as np
REPO=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0,REPO)
OUT=os.path.join(REPO,"runs","validation-2026-12-15-batch092924")
import run_validation_batch092924 as V
import validation_gaia_patch
P,T0,DUR=6.554204474156485,2232.4425244461613,0.09225
t,fl,er,exptime,used=V.stitched(319086376,[7,34])
dmeas,ni=V.fold_depth(t,fl,P,T0,DUR)
print("median fold depth at refit ephemeris ppm",dmeas*1e6,"n_in",ni,flush=True)
ph=((t-T0+P/2)%P)-P/2; win=np.abs(ph)<=0.5
bp,bf,ferr0=V.bin_fold(ph[win],fl[win],er[win])
print("binned",len(bp),"ferr0",ferr0,"exptime",exptime,flush=True)
validation_gaia_patch.install(OUT)
from triceratops.triceratops import target
targ=target(ID=319086376,sectors=np.array([7,34]))
nb=targ.stars[targ.stars.ID==319086381]
print("neighbor row",nb.to_dict(orient="records"),flush=True)
results=[]
for depth_ppm in (620,690,760,1049):
    bf2=bf.copy(); intrans=np.abs(bp)<=DUR/2
    bf2[intrans]+= (dmeas-depth_ppm/1e6)
    t0=time.time()
    targ.calc_depths(depth_ppm/1e6,all_ap_pixels=None)
    targ.calc_probs(bp,bf2,ferr0,P_orb=P,exptime=exptime,N=50000,verbose=0,parallel=True)
    probs=targ.probs.sort_values("prob",ascending=False)
    probs.to_csv(os.path.join(OUT,"tic_319086376_probs_%dppm.csv"%depth_ppm),index=False)
    by=probs.groupby(["ID","scenario"]).prob.sum().sort_values(ascending=False)
    nb_prob=float(probs[probs.ID==319086381].prob.sum())
    top=[dict(ID=int(i[0]),scenario=i[1],prob=float(v)) for i,v in by.head(6).items()]
    res=dict(depth_ppm=depth_ppm,FPP=float(targ.FPP),NFPP=float(targ.NFPP),
             neighbor_319086381_prob=nb_prob,top=top,elapsed_s=time.time()-t0)
    results.append(res); print(res,flush=True)
out=dict(tic=319086376,period=P,t0=T0,duration_d=DUR,median_fold_depth_ppm=float(dmeas*1e6),
         n_fold_points=int(len(bp)),flux_err_0=float(ferr0),exptime_d=float(exptime),
         neighbor=dict(ID=319086381,sep_arcsec=14.225,GAIAmag=13.2525,
                       rows=nb.to_dict(orient="records")),
         note="in-transit folded level shifted to target depth; noise/ferr preserved; default 5x5 apertures",
         results=results)
json.dump(out,open(os.path.join(OUT,"triceratops_rerun_319086376.json"),"w"),indent=1,default=str)
print("DONE",flush=True)
