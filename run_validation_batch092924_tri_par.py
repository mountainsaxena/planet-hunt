import json, os, sys
sys.setrecursionlimit(3000)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_validation_batch092924 as V
import validation_gaia_patch
idx = int(sys.argv[1]); n = int(sys.argv[2])
V.TICS = V.TICS[idx::n]
V.OUT = os.path.join(V.REPO, 'runs', 'validation-2026-12-15-batch092924', 'par%d' % idx)
os.makedirs(V.OUT, exist_ok=True)
print('subset', idx, V.TICS, flush=True)
validation_gaia_patch.install(V.OUT)
cands = V.load_cands()
cent = json.load(open(os.path.join(V.REPO, 'runs', 'validation-2026-12-15-batch092924', 'centroid_refined_results.json')))
V.triceratops(cands, cent)
print('TRI-DONE', idx, flush=True)
