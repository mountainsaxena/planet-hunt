"""Merge the two Test 2 worker outputs into runs/test2/.

Reads runs/test2-a/candidates.json + runs/test2-b/candidates.json,
recomputes the ranking, writes runs/test2/candidates.json (atomic),
candidates.csv, top-10 phase-fold plots and test2_summary.json.
"""
import csv
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from planet_hunt.batch import make_fold_plot, rank_key, results_table

N_PLOTS = 10


def load_existing(path):
    if path.exists():
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            return []
    return []


def save_json_atomic(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def main():
    out_dir = PROJECT_ROOT / "runs" / "test2"
    out_dir.mkdir(parents=True, exist_ok=True)
    import argparse
    _ap = argparse.ArgumentParser()
    _ap.add_argument("workers", nargs="*", default=["test2-a", "test2-b", "test2-c"])
    _a = _ap.parse_args()
    results = []
    per_worker = {}
    for w in _a.workers:
        jp = PROJECT_ROOT / "runs" / w / "candidates.json"
        rs = load_existing(jp)
        per_worker[w] = len(rs)
        results.extend(rs)
        print(f"{w}: {len(rs)} results", flush=True)
    tics = [r["tic"] for r in results]
    assert len(tics) == len(set(tics)), "duplicate TICs across workers!"
    save_json_atomic(out_dir / "candidates.json", results)
    ranked = sorted(results, key=rank_key)
    rows = results_table(results)
    _fn = []
    for _r in rows:
        for _k in _r.keys():
            if _k not in _fn:
                _fn.append(_k)
    csv_path = out_dir / "candidates.csv"
    with open(csv_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=_fn)
        writer.writeheader()
        writer.writerows(rows)
    plots_dir = out_dir / "plots"
    plots_dir.mkdir(exist_ok=True)
    plots = []
    for r in ranked:
        if len(plots) >= N_PLOTS:
            break
        if r.get("status") != "ok" or not r.get("best"):
            continue
        try:
            out_path = plots_dir / f"tic_{r['tic']}_fold.png"
            make_fold_plot(r["tic"], r, out_path, PROJECT_ROOT)
            plots.append(str(out_path))
            print(f"Plot: {out_path}", flush=True)
        except Exception as exc:  # noqa: BLE001 - a failed plot must not fail the merge
            print(f"Plot failed for TIC {r['tic']}: {exc}", flush=True)
    verdict_counts = {}
    for r in results:
        v = r.get("verdict", r.get("status", "unknown"))
        verdict_counts[v] = verdict_counts.get(v, 0) + 1
    summary = {
        "n_targets": len(results),
        "n_ok": sum(1 for r in results if r.get("status") == "ok"),
        "verdict_counts": verdict_counts,
        "per_worker": per_worker,
        "total_elapsed_min": sum(r.get("elapsed_s", 0) for r in results) / 60.0,
        "top_10_tics": [r["tic"] for r in ranked[:10]],
        "plots": plots,
        "candidates_csv": str(csv_path),
        "merged_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    (out_dir / "test2_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)
    print("MERGE DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
