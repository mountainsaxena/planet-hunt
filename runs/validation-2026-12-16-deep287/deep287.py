import numpy as np, glob, json, os
os.environ["OMP_NUM_THREADS"]="1"
from astropy.io import fits
from scipy.optimize import least_squares
from scipy.signal import lombscargle
OUT="runs/validation-2026-12-16-deep287"; R={}
P0=1.5467784924536543; T00=2610.9529980940483
def load(col="PDCSAP_FLUX"):
    data=[]
    for sec in [21,48]:
        f=glob.glob(f"data/mastDownload/HLSP/*287226313-s{sec:04d}*/*_lc.fits")[0]
        d=fits.open(f)[1].data
        t=np.array(d["TIME"],float); y=np.array(d[col],float); q=np.array(d["QUALITY"])
        e=np.array(d[col+"_ERR"],float) if col+"_ERR" in d.names else np.full_like(y,np.nan)
        m=np.isfinite(t)&np.isfinite(y)&(q==0)
        t,y,e=t[m],y[m],e[m]; med=np.median(y); y=y/med-1; e=e/med
        data.append(dict(sec=sec,t=t,y=y,e=e))
    return data
data=load(); t=np.concatenate([d["t"] for d in data]); y=np.concatenate([d["y"] for d in data])
sec=np.concatenate([np.full(len(d["t"]),d["sec"]) for d in data])
# robust sigma per sector from diffs
sig=np.zeros_like(y)
for d in data:
    s=np.median(np.abs(np.diff(d["y"])))/0.954; sig[sec==d["sec"]]=s; print("sector",d["sec"],"n",len(d["t"]),"diff-sigma ppm",s*1e6,"std ppm",np.std(d["y"])*1e6)
R["n"]={int(d["sec"]):len(d["t"]) for d in data}
# LS periodogram
freq=np.linspace(2*np.pi/12,2*np.pi/0.08,400000)
pow_=lombscargle(t,y-np.median(y),freq,normalize=True)
idx=np.argsort(pow_)[::-1]; peaks=[]
for i in idx:
    p=2*np.pi/freq[i]
    if all(abs(p-q)/q>0.02 for q in peaks): peaks.append(float(p))
    if len(peaks)>=8: break
print("LS top periods d",peaks); R["ls_peaks_d"]=peaks
def design_harm(t,P,nh,sec):
    cols=[(sec==21).astype(float),(sec==48).astype(float)]
    for k in range(1,nh+1):
        cols.append(np.sin(2*np.pi*k*t/P)); cols.append(np.cos(2*np.pi*k*t/P))
    return np.column_stack(cols)
def fit_harm(t,y,sig,sec,P,nh):
    A=design_harm(t,P,nh,sec); W=1/sig
    coef,*_=np.linalg.lstsq(A*W[:,None],y*W,rcond=None)
    resid=y-A@coef; chi2=np.sum((resid/sig)**2); bic=chi2+len(coef)*np.log(len(t))
    amps=[]
    for k in range(nh):
        a,b=coef[2+2*k],coef[3+2*k]; amps.append(float(np.hypot(a,b)*1e6))
    return coef,chi2,bic,amps,resid
for P,lab in [(P0,"P"),(2*P0,"2P"),(P0/2,"P/2")]:
    for nh in [1,2,3,4]:
        c,chi2,bic,amps,_=fit_harm(t,y,sig,sec,P,nh)
        print(f"harm {lab} nh={nh} chi2={chi2:.0f} dof={len(t)-len(c)} bic={bic:.0f} amps_ppm={[round(a) for a in amps]}")
        R[f"harm_{lab}_{nh}"]=dict(chi2=float(chi2),bic=float(bic),amps_ppm=amps)
# refine P via harm nh=3 scan + parabolic
Ps=P0*(1+np.linspace(-0.002,0.002,801))
chi2s=np.array([fit_harm(t,y,sig,sec,P,3)[1] for P in Ps])
i=np.argmin(chi2s); print("harm P scan best",Ps[i],chi2s[i],"at P0",fit_harm(t,y,sig,sec,P0,3)[1])
# finer around best
Ps2=Ps[i]*(1+np.linspace(-2e-5,2e-5,401))
chi2s2=np.array([fit_harm(t,y,sig,sec,P,3)[1] for P in Ps2])
j=np.argmin(chi2s2); Pbest=float(Ps2[j])
# delta chi2=1 width (scaled by chi2red)
c,chi2,bic,amps,resid=fit_harm(t,y,sig,sec,Pbest,3)
scale=chi2/(len(t)-len(c)); print("Pbest harm3",Pbest,"chi2red",scale,"amps",amps,"resid std ppm",np.std(resid)*1e6)
within=Ps2[chi2s2<chi2s2[j]+scale]
sigP=float((within.max()-within.min())/2) if len(within)>1 else float("nan")
print("sigmaP approx (dchi2=scale)",sigP)
R["P_harm"]=Pbest; R["sigmaP_harm"]=sigP; R["harm3_chi2red"]=float(scale)
# phase of minimum of harm model
ph=np.linspace(0,1,2001); tt=T00+ph*Pbest
A=design_harm(tt,Pbest,3,np.full(len(tt),48))
model=A@c; imin=np.argmin(model); imax=np.argmax(model)
print("harm model min phase rel T00",ph[imin],model[imin]*1e6,"max phase",ph[imax],model[imax]*1e6,"p2p ppm",(model[imax]-model[imin])*1e6)
R["harm_min_phase"]=float(ph[imin]); R["harm_max_phase"]=float(ph[imax]); R["harm_p2p_ppm"]=float((model[imax]-model[imin])*1e6)
# FWHM crossings rel half depth between min and max plateau median phase .5-.78
plateau=np.median(model[(ph>0.5)&(ph<0.78)]); half=(model[imin]+plateau)/2
above=model>half
# width of contiguous below-half region containing imin (wrap)
k=imin
while not above[k%len(ph)]: k-=1
left=k; k=imin
while not above[k%len(ph)]: k+=1
right=k; fwhm=(right-left)/2000
print("plateau ppm",plateau*1e6,"half ppm",half*1e6,"FWHM phase",fwhm,"hours",fwhm*Pbest*24,"left ph",left/2000,"right ph",right/2000)
R["fwhm_h"]=float(fwhm*Pbest*24); R["plateau_ppm"]=float(plateau*1e6)
# trapezoid model fit free P,t0,depth,T14,ingress fraction; per-sector offset
def trap_model(par,t,sec):
    P,t0,depth,T14,fr=par; tau=max(fr*T14,1e-4); flat=max(T14-2*tau,0)
    ph=((t-t0+P/2)%P)-P/2; x=np.abs(ph); m=np.zeros_like(t)
    m[x<=flat/2]=-depth
    ramp=(x>flat/2)&(x<flat/2+tau); m[ramp]=-depth*(1-(x[ramp]-flat/2)/tau)
    return m
def fit_trap(fr_fixed=None,P_fixed=None):
    def resid(par):
        if fr_fixed is None: P,t0,depth,T14,fr,o21,o48=par
        else: P,t0,depth,T14,o21,o48=par; fr=fr_fixed
        if P_fixed: P=P_fixed
        m=trap_model([P,t0,depth,T14,fr],t,sec)+np.where(sec==21,o21,o48)
        return (y-m)/sig
    if fr_fixed is None:
        x0=[Pbest,T00+ph[imin]*Pbest,0.0029,0.36,0.45,0,0]; lo=[Pbest*0.999,T00-0.8,0,0.02,0,-0.002,-0.002]; hi=[Pbest*1.001,T00+0.8,0.02,0.75,0.5,0.002,0.002]
    else:
        x0=[Pbest,T00+ph[imin]*Pbest,0.0029,0.36,0,0]; lo=[Pbest*0.999,T00-0.8,0,0.02,-0.002,-0.002]; hi=[Pbest*1.001,T00+0.8,0.02,0.75,0.002,0.002]
    r=least_squares(resid,x0,bounds=(lo,hi),xtol=1e-12,ftol=1e-12)
    chi2=np.sum(r.fun**2); bic=chi2+len(r.x)*np.log(len(t))
    return r,chi2,bic
for lab,fr in [("free",None),("box fr=0.01",0.01),("U fr=0.1",0.1),("V fr=0.5",0.5)]:
    r,chi2,bic=fit_trap(fr)
    print("trap",lab,"par P,t0,depth_ppm,T14_h,fr/off",r.x[0],r.x[1],r.x[2]*1e6,r.x[3]*24, r.x[4] if fr is None else fr,"chi2",round(chi2),"bic",round(bic))
    R["trap_"+lab]=dict(x=[float(v) for v in r.x],chi2=float(chi2),bic=float(bic))
# sinusoid-only vs trap BIC already; null
chi20=np.sum(((y-np.where(sec==21,np.median(y[sec==21]),np.median(y[sec==48])))/sig)**2)
print("null chi2",chi20); R["null_chi2"]=float(chi20)
# per-sector harm amps + phase, per-cycle amplitude (harm1+2 fixed P, fit per epoch block)
for s in [21,48]:
    m=sec==s; c,chi2,bic,amps,_=fit_harm(t[m],y[m],sig[m],sec[m],Pbest,3)
    print("sector harm",s,"amps",[round(a) for a in amps],"chi2red",chi2/(m.sum()-len(c)))
    R[f"sector{s}_amps"]=amps
# odd/even cycles harm + box depth at dip center
tmin=T00+ph[imin]*Pbest; epoch=np.round((t-tmin)/Pbest).astype(int)
for lab,m in [("odd",epoch%2==1),("even",epoch%2==0)]:
    c,chi2,bic,amps,_=fit_harm(t[m],y[m],sig[m],sec[m],Pbest,3)
    print(lab,"n",int(m.sum()),"amps",[round(a) for a in amps])
    R[lab+"_amps"]=amps
# per-cycle: fit harm3 template scale + offset per epoch with >=20 pts
A=design_harm(t,Pbest,3,sec); coef,_,_,_,_=fit_harm(t,y,sig,sec,Pbest,3)
templ=A[:,2:]@coef[2:]
cyc=[]
for e in sorted(set(epoch)):
    m=epoch==e
    if m.sum()<20: continue
    X=np.column_stack([np.ones(m.sum()),templ[m]]); W=1/sig[m]
    cc,*_=np.linalg.lstsq(X*W[:,None],y[m]*W,rcond=None)
    cov=np.linalg.inv((X*W[:,None]).T@(X*W[:,None])); err=np.sqrt(cov[1,1])
    cyc.append((int(e),int(sec[m][0]),int(m.sum()),float(cc[1]),float(err)))
print("per-cycle template scale (epoch,sec,n,scale,err):")
for c_ in cyc: print(c_)
R["per_cycle"]=cyc
scales=np.array([c_[3] for c_ in cyc]); errs=np.array([c_[4] for c_ in cyc])
print("scale mean",scales.mean(),"std",scales.std(),"median err",np.median(errs),"chi2 const",np.sum(((scales-np.average(scales,weights=1/errs**2))/errs)**2),"dof",len(scales)-1)
# secondary box scan at phases, width=FWHM and 3h, using harm-residual? raw with local baseline: box LS as prior diag
def box_depth(center_phase,width_d,mask=None):
    ph=((t-tmin)/Pbest)%1.0; d=np.abs(((ph-center_phase+0.5)%1)-0.5)*Pbest
    inn=d<width_d/2; out=(d>width_d)&(d<0.75)
    if mask is not None: inn&=mask; out&=mask
    X=np.zeros((inn.sum()+out.sum(),2)); X[:inn.sum(),0]=1; X[inn.sum():,1]=1
    yy=np.concatenate([y[inn],y[out]]); ss=np.concatenate([sig[inn],sig[out]])
    cc,*_=np.linalg.lstsq(X/ss[:,None],yy/ss,rcond=None)
    # jackknife by epoch approx: use scaled err
    resid=yy-X@cc; scale=np.sqrt(np.sum((resid/ss)**2)/(len(yy)-2))
    err=scale*np.sqrt(1/np.sum(1/ss[:inn.sum()]**2)+1/np.sum(1/ss[inn.sum():]**2))
    return float((cc[1]-cc[0])*1e6),float(err*1e6),int(inn.sum())
print("box depths width 3h / FWHM by phase rel dip center:")
scan=[]
for cp in np.arange(0,1.0,0.05):
    d1=box_depth(cp,3/24); d2=box_depth(cp,fwhm*Pbest)
    scan.append((float(cp),d1,d2)); print(f"ph {cp:.2f} 3h {d1[0]:.0f}+-{d1[1]:.0f}  FWHM {d2[0]:.0f}+-{d2[1]:.0f}")
R["box_scan"]=scan
# SAP check harm amps
data_sap=load("SAP_FLUX"); ts=np.concatenate([d["t"] for d in data_sap]); ys=np.concatenate([d["y"] for d in data_sap]); secs=np.concatenate([np.full(len(d["t"]),d["sec"]) for d in data_sap])
sigs=np.where(secs==21,sig[sec==21][0],sig[sec==48][0])
c,chi2,bic,amps,_=fit_harm(ts,ys,sigs,secs,Pbest,3); print("SAP harm amps",[round(a) for a in amps])
R["sap_amps"]=amps
json.dump(R,open(OUT+"/deep287.json","w"),indent=1,default=str)
print("DONE")
