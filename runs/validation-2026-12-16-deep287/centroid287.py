import numpy as np, json, warnings; warnings.filterwarnings("ignore")
import lightkurve as lk
P=1.5468428385379343; Tmin=2610.9529980940483+0.0165*P; R={}
# harmonic template from deep287 fit: refit quickly on PDCSAP to get coefs
import glob
from astropy.io import fits
ts=[];ys=[];ss=[]
for sec in [21,48]:
    f=glob.glob(f"data/mastDownload/HLSP/*287226313-s{sec:04d}*/*_lc.fits")[0]; d=fits.open(f)[1].data
    t=np.array(d["TIME"],float); y=np.array(d["PDCSAP_FLUX"],float); q=np.array(d["QUALITY"])
    m=np.isfinite(t)&np.isfinite(y)&(q==0); ts.append(t[m]); ys.append(y[m]/np.median(y[m])-1); ss.append(np.full(m.sum(),sec))
t=np.concatenate(ts); y=np.concatenate(ys); sec=np.concatenate(ss)
cols=[(sec==21).astype(float),(sec==48).astype(float)]
for k in [1,2,3]: cols+=[np.sin(2*np.pi*k*t/P),np.cos(2*np.pi*k*t/P)]
A=np.column_stack(cols); coef,*_=np.linalg.lstsq(A,y,rcond=None)
def template(tt):
    out=np.zeros_like(tt)
    for i,k in enumerate([1,2,3]): out+=coef[2+2*i]*np.sin(2*np.pi*k*tt/P)+coef[3+2*i]*np.cos(2*np.pi*k*tt/P)
    return out
for sector in [21,48]:
    sr=lk.search_targetpixelfile("TIC 287226313",sector=sector,mission="TESS")
    print(sector,sr)
    tpf=sr[0].download()
    print("tpf shape",tpf.flux.shape,"aperture",tpf.pipeline_mask.sum())
    tt=np.array(tpf.time.value,float); fl=np.array(tpf.flux.value,float)  # cad, y, x
    q=np.array(tpf.quality) if hasattr(tpf,"quality") else np.zeros(len(tt),int)
    m=np.isfinite(tt)&(q==0); tt,fl=tt[m],fl[m]
    # background subtract per cadence median of border pixels
    border=np.zeros(fl.shape[1:],bool); border[0,:]=border[-1,:]=True; border[:,0]=border[:,-1]=True
    bkg=np.nanmedian(fl[:,border],axis=1); fl=fl-bkg[:,None,None]
    templ=template(tt); epoch=np.round((tt-Tmin)/P).astype(int)
    def regress(mask):
        # design: const, template, linear trend (scaled), low-freq sin/cos 6.4d & 10.5d
        X=np.column_stack([np.ones(mask.sum()),templ[mask],(tt[mask]-tt[mask].mean())/10,
            np.sin(2*np.pi*tt[mask]/6.408),np.cos(2*np.pi*tt[mask]/6.408),
            np.sin(2*np.pi*tt[mask]/10.53),np.cos(2*np.pi*tt[mask]/10.53)])
        Y=fl[mask].reshape(mask.sum(),-1)
        ok=np.isfinite(Y).all(axis=0)
        coefp=np.full(Y.shape[1],np.nan)
        sol,*_=np.linalg.lstsq(X,Y[:,ok],rcond=None); coefp[ok]=sol[1]
        return coefp.reshape(fl.shape[1:])
    img=regress(np.ones(len(tt),bool))
    # centroid of positive part within 5x5 around brightest pixel
    iy,ix=np.unravel_index(np.nanargmax(np.nanmedian(fl,axis=0)),fl.shape[1:])
    print("brightest pix",ix,iy)
    def centroid(im):
        sub=im[max(0,iy-2):iy+3,max(0,ix-2):ix+3].copy(); sub=np.clip(sub,0,None)
        yy,xx=np.mgrid[max(0,iy-2):iy+3,max(0,ix-2):ix+3]
        return float(np.sum(xx*sub)/np.sum(sub)),float(np.sum(yy*sub)/np.sum(sub))
    cx,cy=centroid(img)
    ra,dec=float(tpf.ra),float(tpf.dec); tx,ty=tpf.wcs.all_world2pix(ra,dec,0)
    print(f"sector {sector} template-coef centroid pix ({cx:.2f},{cy:.2f}) target pix ({tx:.2f},{ty:.2f}) offset pix ({cx-tx:.2f},{cy-ty:.2f}) arcsec ({(cx-tx)*21:.1f},{(cy-ty)*21:.1f})")
    print("coef image (e-/s per unit template, template peak ~0.0015):")
    for row in img[::-1]: print(" ".join(f"{v:9.0f}" if np.isfinite(v) else "      nan" for v in row))
    # jackknife by epoch
    cents=[]
    for e in sorted(set(epoch)):
        mm=epoch!=e
        if mm.sum()<200: continue
        cents.append(centroid(regress(mm)))
    cents=np.array(cents); n=len(cents)
    jk=np.sqrt((n-1)*np.sum((cents-cents.mean(axis=0))**2,axis=0)) if n>2 else [np.nan,np.nan]
    print("jackknife centroid std pix",jk,"arcsec",jk*21,"n_epochs",n)
    R[str(sector)]=dict(centroid_pix=[cx,cy],target_pix=[float(tx),float(ty)],offset_arcsec=[float((cx-tx)*21),float((cy-ty)*21)],jackknife_arcsec=[float(jk[0]*21),float(jk[1]*21)],brightest_pix=[int(ix),int(iy)])
json.dump(R,open("runs/validation-2026-12-16-deep287/centroid287.json","w"),indent=1)
print("DONE")
