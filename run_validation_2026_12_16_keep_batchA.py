#!/usr/bin/env python3
# Validation batch A 2026-12-16 KEEP 134632898,137634902,159873422
# Dec14 method: refine P/t0, measured depth, odd/even, secondary,
# per-sector, coherent/quadrature SNR, duration scan, catalog,
# centroid TPF, TRICERATOPS, Gaia, next transits. No spend/submit.
import json, os, sys, traceback
sys.setrecursionlimit(3000)
import numpy as np
REPO=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,REPO)
import run_validation_batch092924 as V
TICS=[134632898,137634902,159873422]
RUNS={134632898:"2026-12-16T040921",137634902:"2026-12-15T130915",159873422:"2026-12-15T152701"}
OUT=os.path.join(REPO,"runs","validation-2026-12-16-keep","batchA")
os.makedirs(OUT,exist_ok=True)
V.TICS=TICS; V.OUT=OUT
def load_cands():
 alerts={a["tic"]:a for a in json.load(open(os.path.join(REPO,"runs/pipeline/alerts.json")))}
 out={}
 for tic in TICS:
  rows=json.load(open(os.path.join(REPO,"runs/pipeline/runs",RUNS[tic],"candidates.json")))
  r=[x for x in rows if x["tic"]==tic][0]; b=r["best"]
  out[tic]=dict(tic=tic,period=b["period_days"],t0=b["t0"],duration_d=b["duration_days"],depth_ppm=b["depth_ppm"],sectors=r["sectors"],best_sector=r["best_sector"],tmag=r.get("tmag"),odd_even_ratio=r.get("odd_even_ratio"),per_sector=r.get("per_sector"),combined_snr=r.get("coarse_combined_snr"),implied_radius_rearth=alerts.get(tic,{}).get("implied_radius_rearth"),run_id=RUNS[tic])
 return out
V.load_cands=load_cands
def dstats(t,fl,P,t0,dur,parity=None,phase_off=0.0):
 ph=((t-t0+P/2)%P)-P/2-phase_off; ph=((ph+P/2)%P)-P/2
 epoch=np.round((t-t0)/P).astype(int)
 inn=np.abs(ph)<=dur/2; out=(np.abs(ph)>dur)&(np.abs(ph)<=3*dur)
 if parity is not None:
  inn&=(epoch%2==parity); out&=(epoch%2==parity)
 if inn.sum()<3 or out.sum()<10:
  return dict(depth_ppm=None,n_in=int(inn.sum()),n_out=int(out.sum()))
 d=float(np.median(fl[out])-np.median(fl[inn]))
 def me(x):
  s=1.4826*np.median(np.abs(x-np.median(x))); return 1.2533*s/np.sqrt(len(x))
 err=float(np.hypot(me(fl[inn]),me(fl[out])))
 return dict(depth_ppm=d*1e6,err_ppm=err*1e6,snr=d/err if err>0 else None,n_in=int(inn.sum()),n_out=int(out.sum()))
def diagnostics(cands):
 diag={}
 for tic in TICS:
  c=cands[tic]; t,fl,er,exp,used=V.stitched(tic,c["sectors"])
  P,t0,d=V.refine_ephemeris(t,fl,c["period"],c["t0"],c["duration_d"])
  P2,t02,d2=V.refine_ephemeris(t,fl,c["period"],c["t0"],c["duration_d"]/2)
  main=dstats(t,fl,P,t0,c["duration_d"])
  odd=dstats(t,fl,P,t0,c["duration_d"],parity=1)
  even=dstats(t,fl,P,t0,c["duration_d"],parity=0)
  sec=dstats(t,fl,P,t0,c["duration_d"],phase_off=P/2)
  sec_scan=[dict(phase=f,depth_ppm=dstats(t,fl,P,t0,c["duration_d"],phase_off=f*P)["depth_ppm"],snr=dstats(t,fl,P,t0,c["duration_d"],phase_off=f*P).get("snr")) for f in (0.2,0.3,0.4,0.5,0.6,0.7,0.8)]
  dur_scan=[]
  for dh in (0.96,1.44,1.92,2.88,3.84,4.8,5.76):
   s=dstats(t,fl,P,t0,dh/24.0)
   dur_scan.append(dict(duration_h=dh,depth_ppm=s["depth_ppm"],err_ppm=s.get("err_ppm"),snr=s.get("snr"),n_in=s["n_in"]))
  per_sec=[]
  for u in used:
   try:
    ts,fs,es,exps,us=V.stitched(tic,[u["sector"]])
    s=dstats(ts,fs,P,t0,c["duration_d"]); s["sector"]=u["sector"]; s["flux"]=u["flux"]; s["file"]=u["file"]
   except Exception as e:
    s=dict(sector=u["sector"],error=str(e))
   per_sec.append(s)
  quad_pipe=float(np.sqrt(sum((x.get("snr") or 0)**2 for x in (c["per_sector"] or []))))
  quad_ref=float(np.sqrt(sum(x["snr"]**2 for x in per_sec if x.get("snr") and x["snr"]>0)))
  oe=odd["depth_ppm"]/even["depth_ppm"] if odd["depth_ppm"] and even["depth_ppm"] else None
  diag[str(tic)]=dict(tic=tic,run_id=c["run_id"],tmag=c["tmag"],sectors=c["sectors"],best_sector=c["best_sector"],duration_h=c["duration_d"]*24,period_pipeline=c["period"],t0_pipeline=c["t0"],depth_pipeline_ppm=c["depth_ppm"],combined_snr_pipeline=c["combined_snr"],odd_even_ratio_pipeline=c["odd_even_ratio"],implied_radius_rearth=c["implied_radius_rearth"],period_refined=P,t0_refined=t0,dP_over_P=P/c["period"]-1,t0_offset_d=t0-c["t0"],depth_refined_ppm=float(d*1e6),refine_half_dur=dict(period=P2,t0=t02,depth_ppm=float(d2*1e6)),main=main,odd=odd,even=even,odd_even_ratio_refined=oe,secondary=sec,secondary_scan=sec_scan,duration_scan=dur_scan,per_sector_refined=per_sec,per_sector_pipeline=c["per_sector"],quadrature_snr_pipeline_persector=quad_pipe,quadrature_snr_refined_persector=quad_ref,n_points=int(len(t)),median_cadence_d=exp,lc_files=used)
  print("DIAG",tic,"P %.7f dP/P %+.6f depth %.0f pipe %.0f mainSNR %s quadPipe %.1f quadRef %.1f oe %s sec %s"%(P,P/c["period"]-1,d*1e6,c["depth_ppm"],("%.1f"%main["snr"]) if main.get("snr") else None,quad_pipe,quad_ref,oe,sec["depth_ppm"]),flush=True)
 json.dump(diag,open(os.path.join(OUT,"diagnostics.json"),"w"),indent=1,default=str)
 eph={k:dict(period=v["period_refined"],t0=v["t0_refined"],depth_ppm=v["depth_refined_ppm"],period_pipeline=v["period_pipeline"],t0_pipeline=v["t0_pipeline"],depth_pipeline_ppm=v["depth_pipeline_ppm"]) for k,v in diag.items()}
 json.dump(eph,open(os.path.join(OUT,"refined_ephemeris.json"),"w"),indent=1)
 return diag
def centroids(cands,diag):
 import run_centroid_checks as rc
 orig=rc.get_tpf; rc.get_tpf=lambda t,s: orig(t,s,tries=2,timeout_s=90)
 results=[]
 for tic in TICS:
  path=os.path.join(OUT,"centroid_refined_tic_%d.json"%tic)
  if os.path.exists(path):
   res=json.load(open(path)); print("centroid skip",tic,flush=True)
  else:
   c=cands[tic]; e=diag[str(tic)]
   cfg=dict(period=e["period_refined"],t0=e["t0_refined"],duration_d=c["duration_d"],depth_ppm=e["depth_refined_ppm"],sectors=c["sectors"])
   try: res=rc.run_one(tic,cfg)
   except Exception:
    traceback.print_exc(); res=dict(tic=tic,ok=False,verdict="ERROR",verdict_reason=traceback.format_exc()[-500:])
   json.dump(rc.clean(res),open(path,"w"),indent=1)
  results.append(res); comb=res.get("combined") or {}
  print("CENT",tic,res.get("verdict"),comb.get("r_arcsec"),comb.get("sr_arcsec"),comb.get("n_sectors"),flush=True)
 json.dump([json.load(open(os.path.join(OUT,"centroid_refined_tic_%d.json"%t))) for t in TICS],open(os.path.join(OUT,"centroid_refined_results.json"),"w"),indent=1)
 return results
def tic_coords():
 out={}
 try:
  from astroquery.mast import Catalogs
  for tic in TICS:
   try:
    tab=Catalogs.query_criteria(catalog="Tic",ID=tic); r=tab[0]
    def f(k):
     try: return float(r[k])
     except Exception: return None
    out[str(tic)]=dict(ra=f("ra"),dec=f("dec"),tmag=f("Tmag"),teff=f("Teff"),rad=f("rad"),mass=f("mass"),contratio=f("contratio"))
   except Exception as e: out[str(tic)]=dict(error=str(e))
   print("COORD",tic,out[str(tic)],flush=True)
 except Exception as e: print("coord failed",e,flush=True)
 json.dump(out,open(os.path.join(OUT,"tic_coords.json"),"w"),indent=1,default=str)
 return out
def next_transits(diag,coords):
 from astropy.time import Time
 from astropy.coordinates import SkyCoord,EarthLocation,AltAz,get_body
 import astropy.units as u
 from datetime import datetime,timedelta,timezone
 try:
  from zoneinfo import ZoneInfo; PT=ZoneInfo("America/Los_Angeles")
 except Exception: PT=timezone(timedelta(hours=-8))
 start=datetime(2026,12,16,6,49,tzinfo=PT)
 loc=EarthLocation(lat=47.61*u.deg,lon=-122.20*u.deg,height=30*u.m)
 out={}
 for tic in TICS:
  e=diag[str(tic)]; P,t0=e["period_refined"],e["t0_refined"]
  t0t=Time(t0+2457000.0,format="jd",scale="tdb")
  st=Time(start.astimezone(timezone.utc))
  k=int(np.ceil((st.jd-t0t.jd)/P)); rows=[]; co=coords.get(str(tic),{})
  for i in range(k,k+6):
   tc=t0t+(i*P)*u.day
   if tc.jd>st.jd+14: break
   row=dict(epoch=i,center_pt=tc.utc.to_datetime(timezone=PT).strftime("%Y-%m-%d %H:%M %Z"),center_utc=tc.utc.to_datetime(timezone=timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
   if co.get("ra") is not None:
    sc=SkyCoord(ra=co["ra"]*u.deg,dec=co["dec"]*u.deg)
    aa=sc.transform_to(AltAz(obstime=tc,location=loc))
    sun=get_body("sun",tc,loc); moon=get_body("moon",tc,loc)
    row.update(alt_deg=float(aa.alt.deg),az_deg=float(aa.az.deg),sun_alt_deg=float(sun.transform_to(AltAz(obstime=tc,location=loc)).alt.deg),moon_sep_deg=float(sc.separation(moon).deg),moon_illum=float((1-np.cos(np.radians(sun.separation(moon).deg)))/2))
   rows.append(row)
  out[str(tic)]=rows; print("NEXT",tic,[r["center_pt"] for r in rows],flush=True)
 json.dump(out,open(os.path.join(OUT,"next_transits.json"),"w"),indent=1)
 return out
def main():
 which=sys.argv[1] if len(sys.argv)>1 else "all"
 cands=load_cands(); V.catalog()
 diag=diagnostics(cands) if which in ("all","diag") else json.load(open(os.path.join(OUT,"diagnostics.json")))
 coords=tic_coords() if which in ("all","diag") else json.load(open(os.path.join(OUT,"tic_coords.json")))
 if which in ("all","diag"): next_transits(diag,coords)
 cent=[]
 if which in ("all","centroid"): cent=centroids(cands,diag)
 if which in ("all","tri"):
  import validation_gaia_patch; validation_gaia_patch.install(OUT)
  if not cent: cent=json.load(open(os.path.join(OUT,"centroid_refined_results.json")))
  V.triceratops(cands,cent)
 print("ALL-DONE",which,flush=True)
if __name__=="__main__": main()
