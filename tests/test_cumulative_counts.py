import csv, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from planet_hunt.pipeline import _cumulative_counts
with tempfile.TemporaryDirectory() as td:
    root=Path(td); (root/"targets").mkdir()
    rows=[{"tic":1,"verdict":"pass","vetting_verdict":"KEEP"},{"tic":2,"verdict":"pass","vetting_verdict":"REJECT"},{"tic":3,"verdict":"noise","vetting_verdict":""}]
    with open(root/"targets"/"searched.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    d=root/"runs"/"pipeline"/"runs"/"r1"; d.mkdir(parents=True)
    (d/"summary.json").write_text(json.dumps({"verdict_counts":{"fetch_failed":2}}))
    c=_cumulative_counts(root)
    assert c["total"]==3 and sum(c["verdict_counts"].values())==3
    assert c["verdict_counts"]["pass"]==2 and c["n_vetted"]==2 and c["fetch_failed"]==2
print("ok")
