import numpy as np, json
from astropy.time import Time
from astropy.coordinates import SkyCoord, EarthLocation, AltAz, get_body
import astropy.units as u
R={}
P=1.5468428385379343; sigP=1.28e-5; Tmin_btjd=2610.9529980940483+0.0165*P
Ms,Rs,Teff=1.25,1.45438,6326.65; rho_tic=0.406328
G=6.674e-11; Msun=1.9885e30; Rsun=6.957e8
rho_star=Ms/Rs**3; print("rho from M,R (solar)",rho_star,"TIC rho",rho_tic,"g/cc",rho_star*1.408)
a_AU=(Ms*(P/365.25)**2)**(1/3); a_Rsun=a_AU*215.032; a_over_R=a_Rsun/Rs
print(f"a={a_AU:.4f} AU={a_Rsun:.2f} Rsun a/R={a_over_R:.2f}")
for depth_ppm in [1931,2644,2964]:
    k=np.sqrt(depth_ppm/1e6); Rp_re=k*Rs*109.076
    for b in [0,0.5,0.9]:
        T14=P/np.pi*np.arcsin(np.sqrt((1+k)**2-b**2)/a_over_R)*24
        T23=P/np.pi*np.arcsin(np.sqrt(max((1-k)**2-b**2,0))/a_over_R)*24 if b<1-k else 0
        print(f"depth {depth_ppm} k={k:.3f} Rp={Rp_re:.1f}Re b={b} T14={T14:.2f}h T23={T23:.2f}h ingress={(T14-T23)/2:.2f}h")
    R[f"depth{depth_ppm}"]=dict(k=float(k),Rp_re=float(Rp_re))
# implied rho from observed FWHM 8.91h / trap T14 14.7h, b=0,k=0.051: rho_circ approx via a/R from duration
for lab,Th in [("FWHM",8.91),("trapT14",14.71),("boxT14",8.71)]:
    # sin(pi T/P)=sqrt((1+k)^2-b^2)/(a/R)
    s=np.sin(np.pi*(Th/24)/P); aR_imp=(1.051)/s; rho_imp=3*np.pi/(G*(P*86400)**2)*aR_imp**3/1408  # solar units (rho_sun=1408 kg/m3)
    print(lab,Th,"h implied a/R",round(float(aR_imp),2),"implied rho solar",round(float(rho_imp),4),"ratio to TIC",round(float(rho_imp/rho_tic),3))
    R[lab]=dict(aR_implied=float(aR_imp),rho_implied_solar=float(rho_imp))
# eccentric boost needed
for boost in [8.91/2.99,14.71/2.99]:
    # sqrt((1+e)/(1-e))=boost
    e=(boost**2-1)/(boost**2+1); print("duration boost",round(boost,2),"needs e>=",round(float(e),3),"at apastron")
# phase curve expectations
k=np.sqrt(2644e-6); Rp_m=k*Rs*Rsun; a_m=a_Rsun*Rsun
Teq=Teff*np.sqrt(Rs/(2*a_Rsun)); print("Teq K",Teq,"Rp Rj",k*Rs*9.73)
print("reflected max ppm Ag=1",(Rp_m/a_m)**2*1e6,"Ag=0.3",0.3*(Rp_m/a_m)**2*1e6)
# thermal TESS band approx Planck ratio 800nm
def planck_ratio(Tp,Ts,lam=800e-9):
    h,c,kb=6.626e-34,3e8,1.381e-23; x=lambda T: h*c/(lam*kb*T)
    return (np.exp(x(Ts))-1)/(np.exp(x(Tp))-1)
for Tp in [Teq,2500,3000]:
    print("thermal secondary ppm Tp",round(Tp),round(float(k**2*planck_ratio(Tp,Teff)*1e6)))
# ellipsoidal
for alpha in [0.15,0.3,1.0]:
    print("ellipsoidal A2=675ppm alpha",alpha,"M2/M1",round(float(675e-6/(alpha*(1/a_over_R)**3)),3))
print("v_eq if Prot=P km/s",2*np.pi*Rs*Rsun/(P*86400)/1000)
print("logg implied",np.log10(G*Ms*Msun/(Rs*Rsun)**2*100))
# windows next 2 weeks from Dec16 2026: epoch of Tmin
t_ref=Time("2026-12-16T00:00:00",scale="utc")
btjd_ref=t_ref.jd-2457000; epoch0=int(np.ceil((btjd_ref-Tmin_btjd)/P))
print("BTJD Dec16",btjd_ref,"first epoch",epoch0,"sigma_t days at epoch",epoch0*sigP,"hours",epoch0*sigP*24)
sites=dict(Bellevue=(47.64,-122.16,100),NewMexico_T21=(32.90,-105.53,2225),Spain_Nerpio=(38.16,-2.32,1650),SidingSpring=(-31.27,149.07,1165))
coord=SkyCoord(144.169528357905*u.deg,50.6279263088542*u.deg)
rows=[]
for ep in range(epoch0,epoch0+11):
    tc_btjd=Tmin_btjd+ep*P; tc=Time(tc_btjd+2457000,format="jd",scale="utc")
    if tc>Time("2026-12-31T00:00:00",scale="utc"): break
    row=dict(epoch=int(ep),center_utc=str(tc.iso),center_pt=str(tc.to_datetime(timezone=None)))
    # PT conversion manual PST UTC-8
    from datetime import timedelta; row["center_pst"]=(tc.to_datetime()-timedelta(hours=8)).strftime("%Y-%m-%d %H:%M")
    moon=get_body("moon",tc); sun=get_body("sun",tc)
    row["moon_illum_pct"]=round(float((1-np.cos(np.radians(moon.separation(sun).deg)))/2*100))
    row["moon_sep_deg"]=round(float(moon.separation(coord).deg),1)
    for name,(lat,lon,h) in sites.items():
        loc=EarthLocation(lat=lat*u.deg,lon=lon*u.deg,height=h*u.m)
        alts=[]
        for dh in [-6,-3,0,3,6]:
            aa=coord.transform_to(AltAz(obstime=tc+dh*u.hour,location=loc)); alts.append(round(float(aa.alt.deg)))
        sunalt=float(sun.transform_to(AltAz(obstime=tc,location=loc)).alt.deg)
        row[name+"_alt_-6-3_0+3+6"]=alts; row[name+"_sunalt"]=round(sunalt)
    rows.append(row); print(row)
R["windows"]=rows; R["sigma_t_hours_2026"]=float(epoch0*sigP*24)
json.dump(R,open("runs/validation-2026-12-16-deep287/physics_windows287.json","w"),indent=1,default=str)
print("DONE")
