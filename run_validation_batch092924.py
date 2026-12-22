#!/usr/bin/env python3
# Centroid + TRICERATOPS for 9 UNCERTAIN from run 2026-12-14T0430.
# Reuses run_centroid_checks.run_one and 67765541 TRICERATOPS setup;
# folded LC binned <=2500 pts, N=200k, calc_depths on measured depth.
import csv, glob, json, os, re, signal, sys, time, traceback
import numpy as np
REPO=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,REPO)
OUT=os.path.join(REPO,'runs','validation-2026-12-15-batch092924'); os.makedirs(OUT,exist_ok=True)
TICS=[138424760,318051423,21749463,138576031,138301779,319086376,174420567,190931918]
def load_cands():
 rows=[]
 for run in ('2026-12-15T092924',): rows+=json.load(open(os.path.join(REPO,'runs/pipeline/runs',run,'candidates.json')))
 alerts={a['tic']:a for a in json.load(open(os.path.join(REPO,'runs/pipeline/alerts.json')))}
 out={}
 for r in rows:
  if r['tic'] in TICS:
   b=r['best']
   out[r['tic']]=dict(tic=r['tic'],period=b['period_days'],t0=b['t0'],duration_d=b['duration_days'],depth_ppm=b['depth_ppm'],sectors=r['sectors'],best_sector=r['best_sector'],odd_even_ratio=r.get('odd_even_ratio'),alert=alerts.get(r['tic'],{}))
 assert len(out)==len(TICS), sorted(out)
 return out
def tic_set(pattern):
 files=sorted(glob.glob(os.path.join(REPO,pattern)))
 if not files: return None,set()
 s=set()
 # ExoMiner FFI catalog has a '#' comment header, then uid,target_id,...
 # Old code took the first comment line as the CSV header and read 0
 # rows (every ExoMiner check was vacuous). Strip comments and accept
 # target_id / TIC ID / tic case-insensitively.
 with open(files[-1]) as fh:
  lines=[l for l in fh if not l.startswith('#')]
 for row in csv.DictReader(lines):
  low={(k or '').strip().lower():v for k,v in row.items()}
  v=low.get('target_id') or low.get('tic id') or low.get('tic') or low.get('tic_id')
  try: s.add(int(float(v)))
  except Exception: pass
 return os.path.basename(files[-1]),s
def catalog():
 tf,toi=tic_set('targets/toi-*.csv'); cf,ctoi=tic_set('targets/ctoi-*.csv')
 ef,exo=tic_set('targets/exominer_ffi-*.csv')
 spoc=set(json.load(open(os.path.join(REPO,'targets/spoc_tce_tics.json'))))
 hits={str(t):dict(toi=t in toi,ctoi=t in ctoi,spoc_tce=t in spoc,exominer_ffi=t in exo) for t in TICS}
 meta=dict(toi_file=tf,n_toi=len(toi),ctoi_file=cf,n_ctoi=len(ctoi),n_spoc_tce=len(spoc),exominer_file=ef,n_exominer=len(exo),hits=hits)
 json.dump(meta,open(os.path.join(OUT,'catalog_check.json'),'w'),indent=1)
 print('catalog',tf,len(toi),cf,len(ctoi),'spoc',len(spoc),ef,len(exo),flush=True)
 for t in TICS: print(' TIC',t,hits[str(t)],flush=True)
 return meta
def load_list(p):
 try: return json.load(open(p)) if os.path.exists(p) else []
 except Exception: return []
def centroids(cands):
 import run_centroid_checks as rc
 path=os.path.join(OUT,'centroid_results.json'); results=load_list(path)
 done={r['tic'] for r in results}
 for tic in TICS:
  if tic in done: print('centroid skip',tic,flush=True); continue
  c=cands[tic]
  cfg=dict(period=c['period'],t0=c['t0'],duration_d=c['duration_d'],depth_ppm=c['depth_ppm'],sectors=c['sectors'])
  try: res=rc.run_one(tic,cfg)
  except Exception:
   traceback.print_exc(); res=dict(tic=tic,ok=False,verdict='ERROR',verdict_reason=traceback.format_exc()[-500:])
  results=[r for r in results if r.get('tic')!=tic]+[res]
  json.dump(rc.clean(results),open(path,'w'),indent=1)
  print('centroid',tic,res.get('verdict'),flush=True)
 return results
def sector_from_filename(name):
 # Anchored -sNNNN- / _sNNNN_ token only. The old s0*(digits)[-_] regex
 # matched the timestamp in tess2022057073128-s0049-...-s_lc.fits, reading
 # sector 2022057073128 and silently dropping every 2-min SPOC LC.
 m=re.search(r'(?:^|[-_])s0*(\d{1,3})(?:[-_]|$)',os.path.basename(name)) or re.search(r'ffi_s0*(\d{1,3})',name)
 return int(m.group(1)) if m else None
def lc_files(tic,sectors):
 files=glob.glob(os.path.join(REPO,'data/mastDownload/**/*%016d*_lc.fits'%tic),recursive=True)
 files+=glob.glob(os.path.join(REPO,'data/mastDownload/**/*%016d*_llc.fits'%tic),recursive=True)
 by={}
 for f in sorted(set(files)):
  s=sector_from_filename(f)
  if s is None: continue
  if s not in sectors: continue
  low=f.lower(); rank=0 if '/tess/' in low else 1 if 'tess-spoc' in low else 2 if 'qlp' in low else 3
  if s not in by or rank<by[s][0]: by[s]=(rank,f)
 return [(s,by[s][1]) for s in sorted(by)]
def ensure_cached(tic,sectors):
 # Dec 22 2026: daily cache prune (>24h) deletes alert LCs before the
 # backlog validator reaches them (99/160 'no cached LCs' errors), and
 # errored targets stay eligible, so the same backlog reselected daily.
 # Re-download any missing sector from MAST (best pipeline per sector,
 # same selection as planet_hunt.fetch) into data/mastDownload, then
 # let lc_files() pick the files up. Partial failures are logged and
 # validation proceeds on whatever sectors are readable.
 cached={sec for sec,_ in lc_files(tic,sectors)}
 missing=[sec for sec in sectors if sec not in cached]
 if not missing: return
 print('cache miss TIC %d sectors %s: re-downloading from MAST'%(tic,missing),flush=True)
 try:
  from lightkurve import search_lightcurve
  from planet_hunt.fetch import select_per_sector,mast_timeout,FLUX_COLUMN
  with mast_timeout(300):
   result=search_lightcurve('TIC %d'%tic,mission='TESS')
  picks=dict(select_per_sector(result))
  for sec in missing:
   if sec not in picks:
    print(' TIC %d sector %d: no MAST product, skipping'%(tic,sec),flush=True); continue
   row=result[picks[sec]]; author=str(row.table[0]['author'])
   # lightkurve's read-back after download raises a spurious 'corrupt
   # file' error for these HLSP products even though the FITS landed
   # fine and stitched() reads it (verified Dec 22 2026 on QLP and
   # TESS-SPOC). Judge success by the file appearing in cache, not by
   # download() returning; retry once with the default flux column
   # (planet_hunt.fetch._download_one fallback) before giving up.
   try:
    row.download(download_dir=os.path.join(REPO,'data'),flux_column=FLUX_COLUMN.get(author),show_progress=False)
   except Exception:
    if sec not in {x for x,_ in lc_files(tic,[sec])}:
     try:
      row.download(download_dir=os.path.join(REPO,'data'),show_progress=False)
     except Exception as exc:
      if sec not in {x for x,_ in lc_files(tic,[sec])}:
       print(' TIC %d sector %d: re-download failed (%s), skipping'%(tic,sec,exc),flush=True)
 except Exception as exc:
  print(' TIC %d: MAST re-download failed (%s); using cached sectors only'%(tic,exc),flush=True)
def stitched(tic,sectors):
 ensure_cached(tic,sectors)
 from lightkurve import read
 T,F,E,used=[],[],[],[]
 for s,f in lc_files(tic,sectors):
  lc=read(f); cols=list(lc.columns)
  if 'pdcsap_flux' in cols: fl=np.asarray(lc['pdcsap_flux'].value,float); er=np.asarray(lc['pdcsap_flux_err'].value,float); kind='pdcsap'
  elif 'kspsap_flux' in cols: fl=np.asarray(lc['kspsap_flux'].value,float); er=np.asarray(lc['kspsap_flux_err'].value,float); kind='kspsap'
  else: fl=np.asarray(lc.flux.value,float); er=np.asarray(lc.flux_err.value,float); kind='flux'
  t=np.asarray(lc.time.value,float)
  if 'quality' in cols:
   k=np.asarray(lc['quality'].value)==0; t,fl,er=t[k],fl[k],er[k]
  k=np.isfinite(t)&np.isfinite(fl)&(fl>0); t,fl,er=t[k],fl[k],er[k]
  if len(t)<50: continue
  med=np.nanmedian(fl); T.append(t); F.append(fl/med); E.append(er/med)
  used.append(dict(sector=s,file=os.path.relpath(f,REPO),flux=kind,n=int(len(t))))
 if not T: raise RuntimeError('no LCs for TIC %d after MAST re-download'%tic)
 t,fl,er=np.concatenate(T),np.concatenate(F),np.concatenate(E)
 dt=np.diff(np.sort(t)); dt=dt[(dt>0)&(dt<0.1)]
 return t,fl,er,float(np.median(dt)),used
def fold_depth(t,fl,P,t0,dur):
 ph=((t-t0+P/2)%P)-P/2; inn=np.abs(ph)<=dur/2; out=(np.abs(ph)>dur)&(np.abs(ph)<=3*dur)
 if inn.sum()<5 or out.sum()<20: return float('nan'),int(inn.sum())
 return float(np.median(fl[out])-np.median(fl[inn])),int(inn.sum())
def scan_t0(t,fl,P,t0,dur):
 best=(0.0,-1e18)
 for off in np.linspace(-dur,dur,41):
  d,ni=fold_depth(t,fl,P,t0+off,dur)
  if np.isfinite(d) and d*np.sqrt(max(ni,1))>best[1]: best=(float(off),d*np.sqrt(max(ni,1)))
 return t0+best[0],best[0]
def bin_fold(ph,fl,er,max_pts=1500):
 o=np.argsort(ph); ph,fl,er=ph[o],fl[o],er[o]
 if len(ph)<=max_pts: return ph,fl,float(np.nanmedian(er))
 edges=np.linspace(ph.min(),ph.max(),max_pts+1)
 idx=np.clip(np.digitize(ph,edges)-1,0,max_pts-1); bp,bf,be=[],[],[]
 for i in range(max_pts):
  m=idx==i; n=int(m.sum())
  if not n: continue
  med=np.median(fl[m]); scat=1.4826*np.median(np.abs(fl[m]-med))
  bp.append(float(np.mean(ph[m]))); bf.append(float(med))
  be.append(max(scat,float(np.nanmedian(er[m])))/np.sqrt(n))
 return np.array(bp),np.array(bf),float(np.median(be))
def _alarm(sig,frm): raise TimeoutError('per-target 900s timeout')
def triceratops(cands,cent_results):
 path=os.path.join(OUT,'triceratops_results.json'); results=load_list(path)
 done={r['tic'] for r in results if r.get('FPP') is not None}
 cent={r['tic']:r for r in cent_results}
 for tic in TICS:
  if tic in done: print('tri skip',tic,flush=True); continue
  c=cands[tic]; t_start=time.time(); signal.signal(signal.SIGALRM,_alarm); signal.alarm(900)
  try:
   t,fl,er,exptime,used=stitched(tic,c['sectors'])
   P_used,t0_used,dmeas=refine_ephemeris(t,fl,c["period"],c["t0"],c["duration_d"])
   src="refined ephemeris dP/P %+.5f"%(P_used/c["period"]-1)
   depth=dmeas if np.isfinite(dmeas) and dmeas>0 else c['depth_ppm']/1e6
   ph=((t-t0_used+P_used/2)%P_used)-P_used/2; win=np.abs(ph)<=0.5
   bp,bf,ferr0=bin_fold(ph[win],fl[win],er[win])
   print('TIC %d pts %d win %d binned %d depth_meas %.0f pipe %.0f ferr0 %.6f t0 %s'%(tic,len(t),int(win.sum()),len(bp),depth*1e6,c['depth_ppm'],ferr0,src),flush=True)
   from triceratops.triceratops import target
   targ=target(ID=tic,sectors=np.array(c['sectors']))
   print(' stars',len(targ.stars),flush=True)
   aps=None
   try:
    got=targ.get_spoc_apertures()
    if isinstance(got,(list,tuple)) and len(got)==len(c['sectors']) and all(a is not None for a in got): aps=got; print(' spoc apertures',flush=True)
    else: print(' default 5x5 apertures',flush=True)
   except Exception as e: print(' apertures failed',e,'default 5x5',flush=True)
   targ.calc_depths(float(depth),all_ap_pixels=aps)
   targ.calc_probs(bp,bf,ferr0,P_orb=float(P_used),exptime=exptime,N=50000,verbose=0,parallel=True)
   probs=targ.probs.sort_values('prob',ascending=False)
   probs.to_csv(os.path.join(OUT,'tic_%d_probs.csv'%tic),index=False)
   top=[]
   for r in probs.head(6).to_dict(orient='records'):
    top.append({k:(float(v) if isinstance(v,(np.floating,np.integer)) else v) for k,v in r.items()})
   res=dict(tic=tic,period_days=P_used,period_pipeline=c["period"],t0_used=t0_used,t0_pipeline=c['t0'],t0_source=src,depth_measured_ppm=float(depth*1e6),depth_pipeline_ppm=c['depth_ppm'],sectors=c['sectors'],lc_files=used,n_points=int(len(t)),n_fold_points=int(len(bp)),median_cadence_days=exptime,flux_err_0=ferr0,apertures='spoc' if aps else 'default5x5',FPP=float(targ.FPP),NFPP=float(targ.NFPP),FPP_degenerate=bool(getattr(targ,'FPP_degenerate',False)),top_scenarios=top,elapsed_s=time.time()-t_start)
   print(' FPP %.4f NFPP %.4f top %s'%(res['FPP'],res['NFPP'],[(r.get('star_ID') or r.get('ID'),r.get('scenario'),round(float(r.get('prob',0)),4)) for r in top[:3]]),flush=True)
  except Exception:
   traceback.print_exc(); res=dict(tic=tic,FPP=None,NFPP=None,error=traceback.format_exc()[-800:],elapsed_s=time.time()-t_start)
  results=[r for r in results if r.get('tic')!=tic]+[res]
  signal.alarm(0); json.dump(results,open(path,'w'),indent=1,default=str)
 return results
def main():
 which=sys.argv[1] if len(sys.argv)>1 else 'all'
 cands=load_cands(); catalog()
 cent=load_list(os.path.join(OUT,'centroid_results.json'))
 if which in ('all','centroid'): cent=centroids(cands)
 if which in ('all','triceratops'): triceratops(cands,cent)
 print('DONE',which,flush=True)

def refine_ephemeris(t,fl,P0,t00,dur):
 def score(P,t0):
  d,ni=fold_depth(t,fl,P,t0,dur)
  return d*np.sqrt(max(ni,1)) if np.isfinite(d) else -1e18
 bestP,bestt0,bests=P0,t00,score(P0,t00); span=0.003
 for it in range(5):
  for f in np.linspace(1-span,1+span,121 if it==0 else 81):
   P=P0*f if it==0 else bestP*f
   for off in np.linspace(-dur,dur,21):
    s=score(P,t00+off)
    if s>bests: bestP,bestt0,bests=P,t00+off,s
  span/=8.0
 for off in np.linspace(-dur/5,dur/5,41):
  s=score(bestP,bestt0+off)
  if s>bests: bestt0,bests=bestt0+off,s
 d,ni=fold_depth(t,fl,bestP,bestt0,dur)
 return bestP,bestt0,d

if __name__==chr(95)+chr(95)+chr(109)+chr(97)+chr(105)+chr(110)+chr(95)+chr(95): main()