import json,os,sys; import numpy as np; sys.path.insert(0,os.getcwd())
import run_validation_2026_12_15 as V, validation_gaia_patch
OUT=os.path.join(os.getcwd(),"runs","validation-2026-12-16-deep287")
t,fl,er,exptime,used=V.stitched(287226313,[21,48])
validation_gaia_patch.install(OUT)
from triceratops.triceratops import target
targ=target(ID=287226313,sectors=np.array([21,48]))
variants=[
 ("prior_exact",1.5467784924536543,2610.9529980940483,1931,None),
 ("myt0_2644",1.5468428385379343,2610.9785,2644,None),
 ("myt0_2644_ferr409",1.5468428385379343,2610.9785,2644,0.0004095163857028684),
 ("priort0_1931_ferr300",1.5467784924536543,2610.9529980940483,1931,0.0002999916853701128),
 ("myt0_1931",1.5468428385379343,2610.9785,1931,None),
]
res=[]
for lab,P,T0,depth_ppm,ferr_forced in variants:
    ph=((t-T0+P/2)%P)-P/2; win=np.abs(ph)<=0.5
    bp,bf,ferr0=V.bin_fold(ph[win],fl[win],er[win])
    if ferr_forced: ferr0=ferr_forced
    targ.calc_depths(depth_ppm/1e6,all_ap_pixels=None)
    targ.calc_probs(bp,bf,ferr0,P_orb=P,exptime=exptime,N=50000,verbose=0,parallel=True)
    probs=targ.probs.sort_values("prob",ascending=False)
    by=probs.groupby(["ID","scenario"]).prob.sum().sort_values(ascending=False)
    top=[dict(ID=int(i[0]),scenario=i[1],prob=float(v)) for i,v in by.head(4).items()]
    r=dict(variant=lab,P=P,t0=T0,depth_ppm=depth_ppm,n_bp=int(len(bp)),ferr0=float(ferr0),FPP=float(targ.FPP),NFPP=float(targ.NFPP),top=top)
    res.append(r); print(r,flush=True)
json.dump(res,open(os.path.join(OUT,"triceratops_variants_287226313.json"),"w"),indent=1,default=str)
print("DONE")
