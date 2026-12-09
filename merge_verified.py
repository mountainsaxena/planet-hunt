"""Merge the parallel sector-verification parts into the Test 2 target list.

Reads targets/verified_part_*.json (one per verify_sectors.py worker),
orders by the original sample index, takes the first 500 verified stars,
writes targets/test2_500.csv + _a/_b/_c thirds and targets/selection2_log.json.
Fails unless every worker has finished (SLICE DONE line in its log).
"""
import csv
import glob
import json
import re
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
TARGETS_DIR = PROJECT_ROOT / "targets"
TARGET_N = 500


def main():
    cp = json.loads((TARGETS_DIR / "selection2_checkpoint.json").read_text())
    sample = cp["sample"]
    order = {tic: i for i, tic in enumerate(sample)}
    parts = sorted(glob.glob(str(TARGETS_DIR / "verified_part_*.json")))
    assert len(parts) == 6, f"expected 6 part files, found {len(parts)}"
    merged = {}
    for p in parts:
        for row in json.loads(Path(p).read_text()):
            merged[row["tic"]] = row
    # Every worker must have finished before merging.
    for k in range(6):
        log = (PROJECT_ROOT / "runs" / f"verify_sectors_{k}.log").read_text()
        assert f"SLICE {k} DONE" in log, f"worker {k} has not finished yet"
    counters = {"n_no_data": 0, "n_too_few_sectors": 0, "n_span_too_small": 0}
    for k in range(6):
        log = (PROJECT_ROOT / "runs" / f"verify_sectors_{k}.log").read_text()
        m = re.search(r"SLICE %d DONE: \d+ verified of \d+ attempted; counters=(\{[^}]*\})" % k, log)
        if m:
            c = json.loads(m.group(1).replace("'", '"'))
            for key in counters:
                counters[key] += c.get(key, 0)
    ordered = sorted(merged.values(), key=lambda r: order[r["tic"]])
    verified = ordered[:TARGET_N]
    print(f"Merged {len(merged)} verified stars; taking first {len(verified)}")
    print(f"Rejections: {counters}")
    fields = ["tic", "tmag", "ra", "dec", "teff_k", "logg", "rad_rsun", "sectors", "n_sectors", "sector_span", "note"]
    out_path = TARGETS_DIR / "test2_500.csv"
    with open(out_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(verified)
    n = len(verified)
    thirds = [verified[: n // 3], verified[n // 3 : 2 * n // 3], verified[2 * n // 3 :]]
    for suffix, chunk in zip(("a", "b", "c"), thirds):
        p = TARGETS_DIR / f"test2_500_{suffix}.csv"
        with open(p, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(chunk)
        print(f"Wrote {p} ({len(chunk)} stars)")
    log = {
        "date": date.today().isoformat(),
        **cp.get("log_fields", {}),
        "verified": len(verified),
        "verified_total_found": len(merged),
        "rejected_no_data_or_search_failed": counters["n_no_data"],
        "rejected_too_few_sectors": counters["n_too_few_sectors"],
        "rejected_sector_span_too_small": counters["n_span_too_small"],
        "workers": 6,
        "output": str(out_path.name),
    }
    (TARGETS_DIR / "selection2_log.json").write_text(json.dumps(log, indent=2))
    print(f"Wrote {out_path} ({len(verified)} stars)")
    print(json.dumps(log, indent=2))
    return 0 if len(verified) >= TARGET_N else 1


if __name__ == "__main__":
    raise SystemExit(main())
