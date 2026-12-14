import json, os, sys
sys.setrecursionlimit(3000)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_validation_backlog_2026_12_14 as V
cands=V.load_cands()
cent=json.load(open(os.path.join(V.OUT,'centroid_refined_results.json')))
V.triceratops(cands, cent)
print('TRI-DONE', flush=True)
