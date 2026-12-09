"""Build the final Test 1 pilot list: 80 randomly selected stars + the
20 pre-vetted bright dwarfs (targets/vetted_20.csv).

The random selection wrote 100 stars to targets/pilot_100_random.csv;
this takes the first 80 of those and appends the 20 vetted stars, so the
pilot stays at ~100 stars. Vetted sector lists are MAST TAP lower
bounds (the authoritative sector list comes from the lightkurve fetch at
run time); their RA/Dec are filled from a single TIC query.

Writes targets/pilot_100.csv (the list run_test1.py consumes).
"""
import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGETS_DIR = PROJECT_ROOT / "targets"


def main():
    random_path = TARGETS_DIR / "pilot_100_random.csv"
    vetted_path = TARGETS_DIR / "vetted_20.csv"
    out_path = TARGETS_DIR / "pilot_100.csv"

    with open(random_path, newline="") as fh:
        random_rows = list(csv.DictReader(fh))
    with open(vetted_path, newline="") as fh:
        vetted_rows = list(csv.DictReader(fh))

    keep_random = random_rows[:80]
    print(f"random: {len(random_rows)} available, keeping first {len(keep_random)}")
    print(f"vetted: {len(vetted_rows)}")

    vetted_tics = [int(r["tic"]) for r in vetted_rows]
    ra_dec = {}
    try:
        from astroquery.mast import Catalogs

        tab = Catalogs.query_criteria(catalog="Tic", ID=vetted_tics)
        for row in tab:
            ra_dec[int(row["ID"])] = (float(row["ra"]), float(row["dec"]))
        print(f"TIC query: RA/Dec for {len(ra_dec)} vetted stars")
    except Exception as exc:  # noqa: BLE001 - leave RA/Dec blank instead
        print(f"TIC query failed ({exc}); leaving vetted RA/Dec blank")

    fieldnames = ["tic", "tmag", "ra", "dec", "sectors", "n_sectors", "sector_span", "note"]
    out_rows = []
    for r in keep_random:
        out_rows.append({k: r[k] for k in fieldnames})
    for r in vetted_rows:
        tic = int(r["tic"])
        sectors = [int(s) for s in r["sectors_tap"].split(";") if s.strip()]
        ra, dec = ra_dec.get(tic, ("", ""))
        out_rows.append({
            "tic": tic,
            "tmag": r["tmag"],
            "ra": ra,
            "dec": dec,
            "sectors": ";".join(str(s) for s in sectors),
            "n_sectors": len(sectors),
            "sector_span": (max(sectors) - min(sectors)) if len(sectors) >= 2 else 0,
            "note": "vetted (sectors are TAP lower bounds)",
        })

    # Guard against overlap between the random and vetted sets.
    seen = set()
    for r in out_rows:
        assert r["tic"] not in seen, "duplicate TIC in merged pilot list"
        seen.add(r["tic"])

    with open(out_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(out_rows)
    print(f"Wrote {out_path} ({len(out_rows)} stars: "
          f"{len(keep_random)} random + {len(vetted_rows)} vetted)")

    (TARGETS_DIR / "pilot_merge_log.json").write_text(json.dumps({
        "random_source": str(random_path.name),
        "random_kept": len(keep_random),
        "vetted_source": str(vetted_path.name),
        "vetted_kept": len(vetted_rows),
        "total": len(out_rows),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
