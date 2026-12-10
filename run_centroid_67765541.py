#!/usr/bin/env python3
"""Centroid check for TIC 67765541 — the pipeline's first KEEP.

Reuses run_centroid_checks.py (Dec 9 method, incl. the round() fix in
analyse_neighbours). Runs only this target, then merges its result into
runs/centroid-checks/results.json and regenerates the full report so the
Dec 9 sections are preserved.

Config from pipeline run 2026-12-10T0300 candidates.json:
period 6.435029875517927 d, t0 1794.8030198697318 BTJD, duration 0.08 d,
depth 818.85 ppm, sectors 18/58/85.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_centroid_checks as rc

TIC = 67765541
CFG = dict(period=6.435029875517927, t0=1794.8030198697318,
           duration_d=0.08, depth_ppm=818.8465529030016,
           sectors=[18, 58, 85])

OUT = rc.OUT
RESULTS_PATH = os.path.join(OUT, "results.json")
REPORT_PATH = os.path.join(OUT, "centroid_report.md")


def main():
    res = rc.run_one(TIC, CFG)
    # Merge into the existing results file (preserves Dec 9 entries).
    existing = []
    if os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH) as f:
            existing = json.load(f)
    merged = [r for r in existing if r.get("tic") != TIC]
    merged.append(res)
    with open(RESULTS_PATH, "w") as f:
        json.dump(rc.clean(merged), f, indent=1)
    rc.write_report(merged)
    # Fix the report header (write_report hardcodes the Dec 9 title).
    with open(REPORT_PATH) as f:
        text = f.read()
    text = text.replace(
        "# Centroid checks — TIC 191600157 and TIC 195084901",
        "# Centroid checks — TIC 191600157, TIC 195084901 and TIC 67765541",
        1)
    with open(REPORT_PATH, "w") as f:
        f.write(text)
    print("=== SUMMARY ===")
    print("TIC %d: %s" % (TIC, res.get("verdict", "?")))


if __name__ == "__main__":
    main()
