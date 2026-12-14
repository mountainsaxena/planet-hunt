import json, os, sys
sys.setrecursionlimit(3000)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_validation_backlog_2026_12_14 as V
idx=int(sys.argv[1]); n=int(sys.argv[2])
V.TICS=V.TICS[idx::n]
V.OUT=os.path.join(V.REPO,'runs','validation-backlog-2026-12-14','par%d'%idx)
os.makedirs(V.OUT,exist_ok=True)
print('subset',idx,V.TICS,flush=True)
cands=V.load_cands()
cent=json.load(open(os.path.join(V.REPO,'runs','validation-backlog-2026-12-14','centroid_refined_results.json')))
# seed KEEP result already computed sequentially
main_res=json.load(open(os.path.join(V.REPO,'runs','validation-backlog-2026-12-14','triceratops_results.json')))
seed=[r for r in main_res if r['tic'] in V.TICS and r.get('FPP') is not None]
if seed: json.dump(seed,open(os.path.join(V.OUT,'triceratops_results.json'),'w'),indent=1)
V.triceratops(cands, cent)
print('TRI-DONE',idx,flush=True)
