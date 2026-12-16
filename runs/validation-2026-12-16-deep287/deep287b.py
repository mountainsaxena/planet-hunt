import numpy as np, glob, json
from astropy.io import fits
from astropy.timeseries import BoxLeastSquares
from scipy.optimize import least_squares
from scipy.signal import lombscargle
R={}; P=1.5468428385379343; Tmin=2610.9529980940483+0.0165*P
def load():
    data=[]
    for sec in [21,48]:
        f=glob.glob(f"data/mastDownload/HLSP/*287226313-s{sec:04d}*/*_lc.fits")[0]
        d=fits.open(f)[1].data; t=np.array(d["TIME"],float); y=np.array(d["PDCSAP_FLUX"],float); q=np.array(d["QUALITY"])
        m=np.isfinite(t)&np.isfinite(y)&(q==0); t,y=t[m],y[m]; y=y/np.median(y)-1; data.append((sec,t,y))
    return data
data=load(); t=np.concatenate([d[1] for d in data]); y=np.concatenate([d[2] for d in data]); sec=np.concatenate([np.full(len(d[1]),d[0]) for d in data])
sig=np.where(sec==21,285e-6,417e-6)
def harm_design(t,P,nh,sec):
    cols=[(sec==21).astype(float),(sec==48).astype(float)]
    for k in range(1,nh+1): cols+=[np.sin(2*np.pi*k*t/P),np.cos(2*np.pi*k*t/P)]
    return np.column_stack(cols)
def lsfit(A,y,sig):
    W=1/sig; c,*_=np.linalg.lstsq(A*W[:,None],y*W,rcond=None); r=y-A@c; return c,r,np.sum((r/sig)**2)
A=harm_design(t,P,3,sec); c,resid,chi2=lsfit(A,y,sig)
print("harm3 resid std ppm by sector",[round(float(np.std(resid[sec==s])*1e6)) for s in [21,48]],"chi2red",chi2/len(t))
for lab,m in [("both",np.ones(len(t),bool)),("s21",sec==21),("s48",sec==48)]:
    fr=np.linspace(2*np.pi*0.05,2*np.pi*10,300000)
    pw=lombscargle(t[m],resid[m],fr,normalize=True)
    idx=np.argsort(pw)[::-1]; peaks=[]
    for i in idx:
        f=fr[i]/(2*np.pi)
        if all(abs(f-q[0])>0.05 for q in peaks): peaks.append((round(float(f),4),round(float(1/f),4),round(float(pw[i]),3)))
        if len(peaks)>=10: break
    print("resid LS",lab,peaks); R["resid_ls_"+lab]=peaks
fr=np.linspace(2*np.pi*0.05,2*np.pi*10,300000); pw=lombscargle(t,y,fr,normalize=True)
idx=np.argsort(pw)[::-1]; peaks=[]
for i in idx:
    f=fr[i]/(2*np.pi)
    if all(abs(f-q[0])>0.03 for q in peaks): peaks.append((round(float(f),4),round(float(1/f),4),round(float(pw[i]),3)))
    if len(peaks)>=12: break
print("raw LS peaks",peaks); R["raw_ls"]=peaks
def prewhiten(t,y,sig,sec,niter=10):
    base=[(sec==21).astype(float),(sec==48).astype(float)]; freqs=[]; cur=y.copy()
    for it in range(niter):
        fr=np.linspace(2*np.pi*0.03,2*np.pi*8,250000)
        pw=lombscargle(t,cur,fr,normalize=True); f=fr[np.argmax(pw)]/(2*np.pi); freqs.append(f)
        cols=base.copy()
        for ff in freqs: cols+=[np.sin(2*np.pi*ff*t),np.cos(2*np.pi*ff*t)]
        A=np.column_stack(cols); c,r,chi2=lsfit(A,y,sig); cur=r
        amps=[float(np.hypot(c[2+2*k],c[3+2*k])*1e6) for k in range(len(freqs))]
        print(f"prewhite {it+1}: f={f:.5f} P={1/f:.5f} amps={[round(a) for a in amps]} resid_std={np.std(r)*1e6:.0f} chi2red={chi2/len(t):.2f}")
    return freqs,c,r,chi2
freqs,c,r_pw,chi2pw=prewhiten(t,y,sig,sec,10)
R["prewhiten_freqs"]=[float(f) for f in freqs]
for lab,rr in [("harm3resid",resid),("prewhiten10resid",r_pw)]:
    bls=BoxLeastSquares(t,rr,dy=sig)
    per=bls.autopower(duration=[0.05,0.08,0.12,0.16],minimum_period=0.5,maximum_period=12,frequency_factor=5)
    i=np.argmax(per.power)
    print(lab,"BLS best P",per.period[i],"dur",per.duration[i],"depth ppm",per.depth[i]*1e6,"snr",per.depth_snr[i])
    pg=bls.power([P],duration=[0.05,0.08,0.12,0.16,0.24,0.36])
    print(lab,"BLS at P depths ppm",[round(float(d*1e6)) for d in pg.depth],"snr",[round(float(s),1) for s in pg.depth_snr])
    R[lab+"_bls"]=dict(P=float(per.period[i]),dur=float(per.duration[i]),depth_ppm=float(per.depth[i]*1e6),snr=float(per.depth_snr[i]))
def trap(t,T14,fr,tc):
    tau=max(fr*T14,1e-4); flat=max(T14-2*tau,0); ph=((t-tc+P/2)%P)-P/2; x=np.abs(ph); m=np.zeros_like(t)
    m[x<=flat/2]=-1; ramp=(x>flat/2)&(x<flat/2+tau); m[ramp]=-(1-(x[ramp]-flat/2)/tau); return m
def joint(fr_fixed=None,T14_fixed=None):
    def residf(par):
        if fr_fixed is None: T14,fr,dtc=par
        elif T14_fixed: dtc=par[0]; T14,fr=T14_fixed,fr_fixed
        else: T14,dtc=par; fr=fr_fixed
        A2=np.column_stack([A,trap(t,T14,fr,Tmin+dtc)])
        cc,rr,_=lsfit(A2,y,sig); return rr/sig
    if fr_fixed is None: x0=[0.12,0.1,0]; lo=[0.02,0,-0.3]; hi=[0.6,0.5,0.3]
    elif T14_fixed: x0=[0]; lo=[-0.3]; hi=[0.3]
    else: x0=[0.12,0]; lo=[0.02,-0.3]; hi=[0.6,0.3]
    r=least_squares(residf,x0,bounds=(lo,hi)); chi2=np.sum(r.fun**2)
    if fr_fixed is None: T14,fr,dtc=r.x
    elif T14_fixed: dtc=r.x[0]; T14,fr=T14_fixed,fr_fixed
    else: T14,dtc=r.x; fr=fr_fixed
    A2=np.column_stack([A,trap(t,T14,fr,Tmin+dtc)]); cc,rr,_=lsfit(A2,y,sig)
    print(f"joint harm3+trap fr={fr:.3f} T14_h={T14*24:.2f} dtc_d={dtc:.4f} depth_ppm={-cc[-1]*1e6:.0f} chi2={chi2:.0f} dchi2_vs_harm={chi2-43626:.0f}")
    return dict(fr=float(fr),T14_h=float(T14*24),dtc=float(dtc),depth_ppm=float(-cc[-1]*1e6),chi2=float(chi2))
R["joint_free"]=joint(); R["joint_U"]=joint(fr_fixed=0.1); R["joint_box3h"]=joint(fr_fixed=0.05,T14_fixed=0.125); R["joint_V"]=joint(fr_fixed=0.5)
for s in [21,48]:
    m=sec==s; tt,yy=t[m],y[m]; mid=np.median(tt)
    for lab,mm in [("first",tt<mid),("second",tt>=mid)]:
        A2=harm_design(tt[mm],P,3,np.full(mm.sum(),s)); cc,rr,chi2=lsfit(A2,yy[mm],np.full(mm.sum(),sig[m][0]))
        amps=[float(np.hypot(cc[2+2*k],cc[3+2*k])*1e6) for k in range(3)]
        print("sector",s,lab,"amps",[round(a) for a in amps],"resid std",round(float(np.std(rr)*1e6)))
json.dump(R,open("runs/validation-2026-12-16-deep287/deep287b.json","w"),indent=1,default=str)
print("DONE")
