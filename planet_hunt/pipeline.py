"""Autonomous planet-hunt pipeline: target queue, nightly runs, alerts.

Design (also documented in the README section "Autonomous pipeline"):
- targets/queue.csv is the live queue of verified dwarf stars, each with
  >= 2 sectors spanning >= 14 sector numbers, not in the TOI/CTOI
  catalogs, no prior SPOC or FFI threshold-crossing event, and not
  searched before. targets/queue_seed.csv is the committed starting
  snapshot; the live queue.csv is runtime state and is not committed.
- targets/searched.csv is the ledger of everything searched.
- Each nightly run takes the next BATCH_SIZE stars, searches them, vets
  the geometrically plausible passes, appends ping-worthy candidates to
  runs/pipeline/alerts.json, and updates runs/pipeline/status.json.
- A run with no ping-worthy candidate is a normal, successful run.
- The runner is resume-safe and network-tolerant: per-star failures are
  logged, never crash a run; results are written incrementally.
- While a run is going, the runner rewrites docs/data.json at run start
  and every 25 stars and pushes just that file, so the public site shows
  "running" with progress instead of the previous snapshot's "idle".
"""

import concurrent.futures
import csv
import json
import os
import random
import re
import subprocess
import sys
import time
import traceback
import urllib.request
from datetime import date, datetime
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGETS_DIR = PROJECT_ROOT / "targets"
RUNS_DIR = PROJECT_ROOT / "runs" / "pipeline"
DOCS_DIR = PROJECT_ROOT / "docs"
DASHBOARD_DATA_PATH = DOCS_DIR / "data.json"
DASHBOARD_PLOTS_DIR = DOCS_DIR / "plots"
QUEUE_PATH = TARGETS_DIR / "queue.csv"
QUEUE_SEED_PATH = TARGETS_DIR / "queue_seed.csv"
SEARCHED_PATH = TARGETS_DIR / "searched.csv"
STATUS_PATH = RUNS_DIR / "status.json"
ALERTS_PATH = RUNS_DIR / "alerts.json"
LOCK_PATH = RUNS_DIR / ".lock"
POOL_CACHE_PATH = TARGETS_DIR / "queue_pool_latekm.json"  # late-K/M pilot (Dec 30 2026)
CLAIMED_PATH = RUNS_DIR / "claimed.json"
REJECTED_PATH = TARGETS_DIR / "refill_rejected.csv"
STOP_PATH = RUNS_DIR / "STOP"
REFILL_LOG_PATH = TARGETS_DIR / "refill_log.json"

# Dwarf cuts, applied BEFORE searching (Test 1 lesson: 3 of the 7 vetted
# "planets" orbited giants). Teff must be present and in range; log g and
# radius are enforced only when the TIC actually has a value for them.
# Late-K/M pilot cuts (Dec 30 2026 audit): depth leg sits on the
# planet population around small stars. Radius is REQUIRED now.
TEFF_MIN, TEFF_MAX = 3200.0, 4500.0
LOGG_MIN = 4.0
RAD_MAX = 0.65
CONTRATIO_MAX = 0.10  # neighbor-flux contamination proxy
TMAG_MIN, TMAG_MAX = 9.0, 12.5
MIN_SECTORS = 2
MIN_SECTOR_SPAN = 14

# Nightly batch: measured pace Dec 11 was 200 stars in 28 min
# (8.4 s/star incl. vetting), so 500 stars is ~70 min of searching.
# Refill verification (~221 stars/hour, sequential MAST queries) is
# the real cap; 150 min of refill sustains ~500/night. Fits the
# 02:00-06:00 window.
BATCH_SIZE = 500
LIVE_STATUS_EVERY = 250  # dashboard push cadence (git pushes are not free)
QUEUE_REFILL_THRESHOLD = 1000  # loop refills below this
QUEUE_TARGET = 4000  # refill buffer target
REFILL_TIME_BUDGET_MIN = 60
SEARCH_WORKERS = 6  # parallel search processes (RAM-safe on 16 GB)
VETTING_CAP_PER_BATCH = 40  # pre-screen: vet top-N plausible per batch
# Watcher validates top-N alerts/day, TOTAL across shards (validate_backlog.py
# --cap; each shard takes a round-robin slice).  At ~8,000 stars/day the
# pipeline emits ~120 alerts/day (128 first seen Dec 15, 2026), so the old
# cap of 40 grew the unseen backlog by ~80/day.  TRICERATOPS measured
# median 3.9 min/target (n=85 on disk): 120/day over 4 shards is
# 30 targets/shard, ~2 h of TRICERATOPS per shard plus diagnostics/
# centroid overhead, and the --prescreen coherent-SNR<5 gate cuts that
# further.  120/day therefore keeps pace; use a temporary --cap 160
# (~2.7 h/shard) to draw down an accumulated backlog.
ALERT_VALIDATION_DAILY_CAP = 120
# Sector verification is MAST-latency-bound; 6 worker processes (each
# keeps the SIGALRM hard timeout in fetch.mast_timeout, which is a
# no-op in threads) refill roughly 6x faster than sequential checks.
REFILL_WORKERS = 10

# Sky patches, radius 2 deg, Dec -40/0/+40. Original block RA
# 45/135/225/315 was disjoint from the Test 1 pilot patches (RA
# 0/90/180/270 x Dec -60/-20/+20/+60). Dec 14, 2026 widening
# (Sonam-approved Option A, same dwarf cuts): +24 patches -- RA
# 0/90/180/270 and RA 22.5/112.5/202.5/292.5, same Dec rows -- for
# 36 patches total (~7-8 more nights at 500/night). Pilot/Test 2/
# searched/TOI/CTOI/TCE exclusions still apply to every patch.
# Dec 15, 2026 Option B widening (Sonam-approved, autonomous): RA every
# 11.25 deg x Dec -70..+70 step 10 = 480 patches, same dwarf cuts and
# exclusions. ~15% of sky vs ~1% before; pool cache is weekly so the
# query cost is amortized. Sector-span >=14 remains the real limiter.
def _sky_patches():
    import math as _math
    patches, dec = [], -84.0
    while dec <= 84.0:
        step = 7.0 / max(0.12, _math.cos(_math.radians(dec)))
        n = max(1, int(_math.ceil(360.0 / step)))
        patches += [(round(i * 360.0 / n, 3), dec) for i in range(n)]
        dec += 7.0
    return patches


PATCHES = _sky_patches()  # full-sky tiling, late-K/M pilot
PATCH_RADIUS_DEG = 5.0

TOI_URL = "https://exofop.ipac.caltech.edu/tess/download_toi.php?output=csv"
CTOI_URL = "https://exofop.ipac.caltech.edu/tess/download_ctoi.php?output=csv"
TOI_MAX_AGE_DAYS = 30
MAST_TCE_INDEX_URL = ("https://archive.stsci.edu/tess/"
                      "bulk_downloads/bulk_downloads_tce.html")
EXOMINER_FFI_URL = ("https://zenodo.org/api/records/17707413/"
                    "files/vetting_catalog_FFI.csv/content")
POOL_CACHE_MAX_AGE_DAYS = 7

# Alert rule (see README): a KEEP always alerts. An UNCERTAIN alerts only
# with strong numbers -- a weak UNCERTAIN is not worth waking anyone up.
# Quadrature combined SNR (Dec 15 2026 fix): the old summed-SNR gate of
# 20 corresponds to ~9-13 in quadrature for typical 3-7 sector alerts
# (median ~12 over the 50 alerts on file); 10.0 keeps roughly the same
# alert rate on an honest coherent-SNR scale.
ALERT_UNCERTAIN_MIN_SNR = 10.0
ALERT_DEPTH_PPM_MIN, ALERT_DEPTH_PPM_MAX = 100.0, 5000.0
ALERT_DEPTH_RATIO_MAX = 2.0
ALERT_SECONDARY_MAX_SNR = 3.0
ALERT_MAX_RADIUS_REARTH = 20.0

GEOMETRIC_DUR_P_MAX = 0.12  # transit duration / period; above this the
# dip cannot be a planet (Test 1: the 5 implausible passes were 0.16-0.31)

OTHER_RUN_PATTERNS = (
    "run_test1.py",
    "run_test2.py",
    "run_pipeline.py",
    "run_vetting.py",
    "test0_toi7930.py",
)

QUEUE_FIELDS = [
    "tic", "tmag", "ra", "dec", "sectors", "n_sectors", "sector_span",
    "teff_k", "logg", "rad_rsun", "added_date", "source",
]
SEARCHED_FIELDS = [
    "tic", "date_searched", "verdict", "period_days", "depth_ppm",
    "combined_snr", "vetting_verdict", "run_id",
]


# ---------------------------------------------------------------------------
# Small file helpers
# ---------------------------------------------------------------------------

def load_csv_rows(path):
    if not Path(path).exists():
        return []
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def save_csv_atomic(path, rows, fieldnames):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return default


def save_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def utcnow_iso():
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Exclusions
# ---------------------------------------------------------------------------

def _tics_from_csv(path):
    out = set()
    for row in load_csv_rows(path):
        try:
            out.add(int(row["tic"]))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def load_runtime_exclusions(root=PROJECT_ROOT):
    """TICs the batch must skip at run time: the pilot/Test 1/Test 2
    target lists and the searched ledger. NOTE: this deliberately does
    NOT include the live queue itself -- every queued star is in the
    queue by construction, so including it would drop the whole batch
    (found the hard way in the first dry run)."""
    root = Path(root)
    excluded = set()
    for name in (
        "pilot_100.csv", "pilot_100_random.csv", "vetted_20.csv",
        "rerun_12.csv", "retry_234299464.csv", "smoke_2.csv",
    ):
        excluded |= _tics_from_csv(root / "targets" / name)
    for path in sorted((root / "targets").glob("test2_*.csv")):
        excluded |= _tics_from_csv(path)
    excluded |= _tics_from_csv(root / "targets" / "searched.csv")
    return excluded


def load_excluded_tics(root=PROJECT_ROOT):
    """TICs that must never enter the queue: the runtime exclusions
    above, plus anything already queued (refill must not re-add a star
    that is already waiting)."""
    root = Path(root)
    excluded = load_runtime_exclusions(root)
    excluded |= _tics_from_csv(root / "targets" / "queue.csv")
    return excluded


def _download_table(url, path):
    urllib.request.urlretrieve(url, path)
    return path


def load_toi_tics(root=PROJECT_ROOT):
    """TOI TICs from the newest local copy, downloading a fresh one if
    the newest is older than TOI_MAX_AGE_DAYS or missing."""
    root = Path(root)
    copies = sorted((root / "targets").glob("toi-*.csv"))
    fresh = None
    for path in reversed(copies):
        try:
            stamp = date.fromisoformat(path.stem[4:])
        except ValueError:
            continue
        if (date.today() - stamp).days <= TOI_MAX_AGE_DAYS:
            fresh = path
            break
    if fresh is None:
        fresh = root / "targets" / ("toi-%s.csv" % date.today().isoformat())
        try:
            print("Downloading fresh TOI table from ExoFOP ...", flush=True)
            _download_table(TOI_URL, fresh)
        except Exception as exc:
            print("TOI download failed (%s); using newest local copy" % exc,
                  flush=True)
            if copies:
                fresh = copies[-1]
            else:
                return set()
    tics = set()
    for row in load_csv_rows(fresh):
        try:
            tics.add(int(row["TIC ID"]))
        except (KeyError, TypeError, ValueError):
            continue
    print("TOI exclusion set: %d TICs (%s)" % (len(tics), fresh.name),
          flush=True)
    return tics


def load_ctoi_tics(root=PROJECT_ROOT):
    """CTOI TICs, best effort: if the download fails, return an empty
    set (the vetting-time catalog re-check still catches CTOI matches)."""
    root = Path(root)
    path = root / "targets" / ("ctoi-%s.csv" % date.today().isoformat())
    try:
        if not path.exists():
            print("Downloading CTOI table from ExoFOP ...", flush=True)
            _download_table(CTOI_URL, path)
        tics = set()
        for row in load_csv_rows(path):
            try:
                tics.add(int(row["TIC ID"]))
            except (KeyError, TypeError, ValueError):
                continue
        print("CTOI exclusion set: %d TICs" % len(tics), flush=True)
        return tics
    except Exception as exc:
        print("CTOI download failed (%s); continuing without it" % exc,
              flush=True)
        return set()


def _tics_from_tce_csv(path, column):
    """TIC set from a TCE catalog CSV whose header may be preceded by
    #-comment lines (MAST tcestats and the ExoMiner vetting catalogs
    both do this, so load_csv_rows cannot read them)."""
    tics = set()
    with open(path, newline="") as fh:
        lines = (line for line in fh if not line.startswith("#"))
        for row in csv.DictReader(lines):
            try:
                tics.add(int(float(row[column])))
            except (KeyError, TypeError, ValueError):
                continue
    return tics


def load_spoc_tce_tics(root=PROJECT_ROOT):
    """TICs with a SPOC threshold-crossing event in any sector run,
    from the MAST bulk-download tcestats tables. Raw tables are cached
    in targets/tce_stats/ and only new runs are downloaded; the parsed
    TIC union is cached in targets/spoc_tce_tics.json and rebuilt only
    when a new table arrives. Best effort: on any network failure, fall
    back to whatever is already cached (possibly empty)."""
    root = Path(root)
    cache_dir = root / "targets" / "tce_stats"
    parsed_path = root / "targets" / "spoc_tce_tics.json"
    downloaded = False
    try:
        with urllib.request.urlopen(MAST_TCE_INDEX_URL,
                                    timeout=30) as resp:
            index = resp.read().decode("utf-8", "replace")
        hrefs = sorted(set(re.findall(
            r"href=\"([^\"]+_dvr-tcestats\.csv)\"", index)))
        cache_dir.mkdir(parents=True, exist_ok=True)
        for href in hrefs:
            dest = cache_dir / href.rsplit("/", 1)[-1]
            if dest.exists():
                continue
            url = urllib.request.urljoin(MAST_TCE_INDEX_URL, href)
            print("Downloading SPOC TCE table %s ..." % dest.name,
                  flush=True)
            _download_table(url, dest)
            downloaded = True
    except Exception as exc:
        print("SPOC TCE index/download failed (%s); using cache" % exc,
              flush=True)
    if not downloaded and parsed_path.exists():
        tics = set(json.loads(parsed_path.read_text()))
    else:
        tics = set()
        for path in sorted(cache_dir.glob("*_dvr-tcestats.csv")):
            tics |= _tics_from_tce_csv(path, "ticid")
        if tics:
            save_json_atomic(parsed_path, sorted(tics))
    print("SPOC TCE exclusion set: %d TICs" % len(tics), flush=True)
    return tics


def load_ffi_tce_tics(root=PROJECT_ROOT):
    """TICs with a SPOC full-frame-image threshold-crossing event,
    from the ExoMiner++ 2.0 FFI vetting catalog on Zenodo (record
    17707413). Cached like the TOI table: re-downloaded when the
    newest copy is older than TOI_MAX_AGE_DAYS. Best effort: empty
    set on failure with no local copy."""
    root = Path(root)
    copies = sorted((root / "targets").glob("exominer_ffi-*.csv"))
    fresh = None
    for path in reversed(copies):
        try:
            stamp = date.fromisoformat(path.stem[len("exominer_ffi-"):])
        except ValueError:
            continue
        if (date.today() - stamp).days <= TOI_MAX_AGE_DAYS:
            fresh = path
            break
    if fresh is None:
        fresh = root / "targets" / ("exominer_ffi-%s.csv"
                                    % date.today().isoformat())
        try:
            print("Downloading ExoMiner FFI vetting catalog ...",
                  flush=True)
            _download_table(EXOMINER_FFI_URL, fresh)
        except Exception as exc:
            print("FFI catalog download failed (%s); using newest "
                  "local copy" % exc, flush=True)
            if copies:
                fresh = copies[-1]
            else:
                return set()
    tics = _tics_from_tce_csv(fresh, "target_id")
    print("FFI TCE exclusion set: %d TICs (%s)"
          % (len(tics), fresh.name), flush=True)
    return tics


# ---------------------------------------------------------------------------
# Dwarf pool + refill
# ---------------------------------------------------------------------------

def _is_dwarf(row):
    teff = row.get("teff_k")
    if teff is None:
        return False
    if not (TEFF_MIN <= teff <= TEFF_MAX):
        return False
    logg = row.get("logg")
    if logg is not None and logg < LOGG_MIN:
        return False
    rad = row.get("rad_rsun")
    if rad is None or rad > RAD_MAX:
        return False
    contra = row.get("contratio")
    if contra is not None and contra > CONTRATIO_MAX:
        return False
    return True


def query_dwarf_pool(root=PROJECT_ROOT):
    """Query the TIC in the offset patches for dwarf stars. Result is
    cached for POOL_CACHE_MAX_AGE_DAYS so repeat refills are cheap."""
    from astropy.coordinates import SkyCoord
    from astropy.table import Table, vstack
    from astroquery.mast import Catalogs
    import astropy.units as u

    root = Path(root)
    cache = load_json(POOL_CACHE_PATH, None)
    if cache and cache.get("pool"):
        # Never block search on a pool re-query: MAST patch queries can
        # take minutes each. widen_pool() grows the cache incrementally
        # between cycles; refill uses whatever pool exists now.
        print("Reusing cached dwarf pool (%d stars, %d/%d patches)"
              % (len(cache["pool"]), len(cache.get("patches") or []),
                 len(PATCHES)), flush=True)
        return cache["pool"]

    from planet_hunt.fetch import mast_timeout

    def _query_patch(patch):
        ra, dec = patch
        coord = SkyCoord(ra, dec, unit="deg")
        try:
            with mast_timeout(120):
                tab = Catalogs.query_criteria(
                    catalog="Tic", coordinates=coord,
                    radius=PATCH_RADIUS_DEG * u.deg,
                    Tmag=[TMAG_MIN, TMAG_MAX],
                    Teff=[TEFF_MIN, TEFF_MAX],
                    logg=[LOGG_MIN, 6.0],
                    rad=[0.05, RAD_MAX],
                )
        except Exception as exc:
            print("  patch RA=%s Dec=%s: filtered query failed (%s); "
                  "retrying Tmag-only" % (ra, dec, exc), flush=True)
            tab = None
            for attempt in range(3):
                try:
                    time.sleep(5 * (2 ** attempt))
                    tab = Catalogs.query_criteria(
                        catalog="Tic", coordinates=coord,
                        radius=PATCH_RADIUS_DEG * u.deg,
                        Tmag=[TMAG_MIN, TMAG_MAX],
                    )
                    break
                except Exception as exc2:
                    print("  patch RA=%s Dec=%s retry %d failed (%s)"
                          % (ra, dec, attempt + 1, exc2), flush=True)
            if tab is None:
                print("  patch RA=%s Dec=%s: SKIPPED after retries"
                      % (ra, dec), flush=True)
                return None
        print("  patch RA=%s Dec=%s: %d stars" % (ra, dec, len(tab)),
              flush=True)
        return tab

    # TIC patch queries are independent; 6 threads (probe-verified
    # Dec 14) keep a 36-patch re-query from eating the refill budget.
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        tables = [t for t in ex.map(_query_patch, PATCHES) if t is not None]
    if not tables:
        raise RuntimeError('all patch queries failed')
    pool = vstack(tables)
    pool = pool[np.argsort(pool["ID"])]
    _, first_idx = np.unique(pool["ID"], return_index=True)
    pool = pool[np.sort(first_idx)]

    def _f(val):
        try:
            out = float(val)
        except (TypeError, ValueError):
            return None
        return out if np.isfinite(out) else None

    rows = []
    for r in pool:
        rows.append({
            "tic": int(r["ID"]),
            "tmag": _f(r["Tmag"]),
            "ra": _f(r["ra"]),
            "dec": _f(r["dec"]),
            "teff_k": _f(r["Teff"]),
            "logg": _f(r["logg"]),
            "rad_rsun": _f(r["rad"]),
            "contratio": _f(r["contratio"]),
        })
    dwarfs = [r for r in rows if _is_dwarf(r)]
    print("Pool: %d stars, %d pass the dwarf cuts"
          % (len(rows), len(dwarfs)), flush=True)
    save_json_atomic(POOL_CACHE_PATH,
                     {"date": date.today().isoformat(),
                      "patches": [list(p) for p in PATCHES],
                      "pool": dwarfs})
    return dwarfs


def widen_pool(max_patches=8, root=PROJECT_ROOT):
    """Incrementally query the next missing sky patches and merge them
    into the pool cache. Bounded per call so it never starves search;
    the 24x7 loop calls this each cycle until all PATCHES are done,
    then it is a no-op. Per-patch MAST timeout 90 s, 4 threads."""
    from astropy.coordinates import SkyCoord
    import astropy.units as u
    from astroquery import mast as _mast
    from astroquery.mast import Catalogs
    _mast.conf.timeout = 90
    cache = load_json(POOL_CACHE_PATH, None) or {"pool": [], "patches": []}
    done = {tuple(p) for p in (cache.get("patches") or [])}
    missing = [p for p in PATCHES if tuple(p) not in done]
    random.Random(int(date.today().strftime("%Y%m%d")) + len(done)).shuffle(missing)
    missing = missing[:max_patches]
    if not missing:
        return {"added_patches": 0, "pool_size": len(cache["pool"]),
                "patches_done": len(done)}
    def _q(patch):
        ra, dec = patch
        try:
            tab = Catalogs.query_criteria(
                catalog="Tic", coordinates=SkyCoord(ra, dec, unit="deg"),
                radius=PATCH_RADIUS_DEG * u.deg,
                Tmag=[TMAG_MIN, TMAG_MAX], Teff=[TEFF_MIN, TEFF_MAX],
                logg=[LOGG_MIN, 6.0], rad=[0.05, RAD_MAX])
            rows = []
            for r in tab:
                def _f(v):
                    try:
                        out = float(v)
                    except (TypeError, ValueError):
                        return None
                    return out if np.isfinite(out) else None
                rows.append({"tic": int(r["ID"]), "tmag": _f(r["Tmag"]),
                             "ra": _f(r["ra"]), "dec": _f(r["dec"]),
                             "teff_k": _f(r["Teff"]), "logg": _f(r["logg"]),
                             "rad_rsun": _f(r["rad"]),
                             "contratio": _f(r["contratio"])})
            return patch, [r for r in rows if _is_dwarf(r)]
        except Exception as exc:
            print("  widen patch %s failed (%s); will retry next cycle"
                  % (patch, exc), flush=True)
            return patch, None
    added = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for patch, rows in ex.map(_q, missing):
            if rows is None:
                continue
            known = {r["tic"] for r in cache["pool"]}
            new_rows = [r for r in rows if r["tic"] not in known]
            cache["pool"].extend(new_rows)
            done.add(tuple(patch))
            added += 1
            print("  widen patch RA=%s Dec=%s: +%d dwarfs (pool %d, %d/%d patches)"
                  % (patch[0], patch[1], len(new_rows), len(cache["pool"]),
                     len(done), len(PATCHES)), flush=True)
    cache["patches"] = [list(p) for p in sorted(done)]
    cache["date"] = date.today().isoformat()
    save_json_atomic(POOL_CACHE_PATH, cache)
    return {"added_patches": added, "pool_size": len(cache["pool"]),
            "patches_done": len(done)}


def sectors_for(tic):
    """Sectors with downloadable TESS light curves for a TIC."""
    from lightkurve import search_lightcurve

    from planet_hunt.fetch import mast_timeout, select_per_sector

    last = None
    for attempt in range(3):
        try:
            with mast_timeout(120):
                result = search_lightcurve("TIC %d" % tic, mission="TESS")
            break
        except Exception as exc:
            last = exc
            time.sleep(5 * (2 ** attempt))
    else:
        raise last
    if len(result) == 0:
        return []
    picks = select_per_sector(result)
    return sorted(s for s, _ in picks)


def refill_queue(root=PROJECT_ROOT, target=QUEUE_TARGET,
                 time_budget_min=REFILL_TIME_BUDGET_MIN, seed=None,
                 workers=REFILL_WORKERS):
    """Top the queue up to `target` verified stars. Checkpointed: every
    verified star is written to the queue file immediately, and the pool
    order is deterministic for the day, so an interrupted refill resumes
    cleanly on the next run. Sector checks run in `workers` processes
    (MAST-latency-bound); queue appends stay in this process, in pool
    order within each chunk."""
    root = Path(root)
    started = time.time()
    queue = load_csv_rows(QUEUE_PATH)
    if len(queue) >= target:
        print("Queue already at %d stars (target %d); no refill"
              % (len(queue), target), flush=True)
        return {"refilled": 0, "queue_depth": len(queue), "skipped": True}
    excluded = load_excluded_tics(root)
    excluded |= _tics_from_csv(REJECTED_PATH)  # checked before, failed sector cuts
    excluded |= load_toi_tics(root)
    excluded |= load_ctoi_tics(root)
    excluded |= load_spoc_tce_tics(root)
    excluded |= load_ffi_tce_tics(root)
    pool = query_dwarf_pool(root)
    rng = random.Random(seed if seed is not None
                        else int(date.today().strftime("%Y%m%d")))
    order = list(range(len(pool)))
    rng.shuffle(order)
    candidates = [pool[idx] for idx in order
                  if pool[idx]["tic"] not in excluded]
    counters = {"checked": 0, "verified": 0,
                "excluded": len(pool) - len(candidates),
                "no_data_or_too_few_sectors": 0, "span_too_small": 0,
                "errors": 0}
    print("Refill: pool %d, %d candidates after exclusions, queue %d, "
          "target %d, workers %d"
          % (len(pool), len(candidates), len(queue), target, workers),
          flush=True)
    added = 0
    pos = 0
    chunk_size = max(1, workers * 4)
    executor = (concurrent.futures.ProcessPoolExecutor(max_workers=workers)
                if workers > 1 else None)
    try:
        while pos < len(candidates):
            if len(load_csv_rows(QUEUE_PATH)) >= target:
                break
            remaining_min = time_budget_min - (time.time() - started) / 60.0
            if remaining_min <= 0:
                print("Refill time budget (%.0f min) reached"
                      % time_budget_min, flush=True)
                break
            chunk = candidates[pos:pos + chunk_size]
            pos += len(chunk)
            counters["checked"] += len(chunk)
            results = {}
            if executor is not None:
                futures = {executor.submit(sectors_for, star["tic"]): star
                           for star in chunk}
                try:
                    for fut in concurrent.futures.as_completed(
                            futures, timeout=max(1.0, remaining_min * 60.0)):
                        star = futures[fut]
                        try:
                            results[star["tic"]] = fut.result()
                        except Exception as exc:
                            print("  TIC %d: sector check failed (%s)"
                                  % (star["tic"], exc), flush=True)
                            counters["errors"] += 1
                except concurrent.futures.TimeoutError:
                    print("Refill time budget (%.0f min) reached while "
                          "waiting on sector checks" % time_budget_min,
                          flush=True)
                    break
            else:
                for star in chunk:
                    try:
                        results[star["tic"]] = sectors_for(star["tic"])
                    except Exception as exc:
                        print("  TIC %d: sector check failed (%s)"
                              % (star["tic"], exc), flush=True)
                        counters["errors"] += 1
            for star in chunk:
                tic = star["tic"]
                if tic not in results:
                    continue
                sectors = results[tic]
                span = (max(sectors) - min(sectors)) if sectors else 0
                if len(sectors) < MIN_SECTORS or span < MIN_SECTOR_SPAN:
                    if len(sectors) < MIN_SECTORS:
                        counters["no_data_or_too_few_sectors"] += 1
                        reason = "too_few_sectors"
                    else:
                        counters["span_too_small"] += 1
                        reason = "span_too_small"
                    rej = load_csv_rows(REJECTED_PATH)
                    if tic not in {int(r["tic"]) for r in rej}:
                        rej.append({"tic": tic, "reason": reason,
                                    "sectors": ";".join(str(x) for x in sectors),
                                    "date": date.today().isoformat()})
                        save_csv_atomic(REJECTED_PATH, rej,
                                        ["tic", "reason", "sectors", "date"])
                    continue
                queue = load_csv_rows(QUEUE_PATH)
                if len(queue) >= target:
                    break
                if any(int(r["tic"]) == tic for r in queue):
                    continue
                queue.append({
                    "tic": tic, "tmag": star["tmag"], "ra": star["ra"],
                    "dec": star["dec"],
                    "sectors": ";".join(str(s) for s in sectors),
                    "n_sectors": len(sectors), "sector_span": span,
                    "teff_k": star["teff_k"], "logg": star["logg"],
                    "rad_rsun": star["rad_rsun"],
                    "added_date": date.today().isoformat(),
                    "source": "pipeline-refill",
                })
                save_csv_atomic(QUEUE_PATH, queue, QUEUE_FIELDS)
                counters["verified"] += 1
                added += 1
                print("  TIC %d: queued (%d sectors, span %d; queue now %d)"
                      % (tic, len(sectors), span, len(queue)), flush=True)
    finally:
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
    stats = {"refilled": added, "queue_depth": len(load_csv_rows(QUEUE_PATH)),
             "checked": counters["checked"], "counters": counters,
             "pool_size": len(pool), "candidates": len(candidates),
             "workers": workers,
             "elapsed_min": (time.time() - started) / 60.0,
             "date": date.today().isoformat()}
    save_json_atomic(REFILL_LOG_PATH, stats)
    print("Refill done: +%d stars, queue depth %d (%.1f min)"
          % (added, stats["queue_depth"], stats["elapsed_min"]), flush=True)
    return stats


def ensure_queue(root=PROJECT_ROOT):
    """First-run setup: copy the committed seed snapshot to the live
    queue file if the live file does not exist yet."""
    root = Path(root)
    if not QUEUE_PATH.exists() and QUEUE_SEED_PATH.exists():
        rows = load_csv_rows(QUEUE_SEED_PATH)
        save_csv_atomic(QUEUE_PATH, rows, QUEUE_FIELDS)
        print("Live queue created from seed snapshot (%d stars)"
              % len(rows), flush=True)
    return load_csv_rows(QUEUE_PATH)


# ---------------------------------------------------------------------------
# Lock + other-run detection
# ---------------------------------------------------------------------------

def acquire_lock(root=PROJECT_ROOT):
    """Atomic lock file. Returns True if we hold the lock. A lock whose
    pid is dead is stale and is removed first."""
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    for _attempt in range(2):
        try:
            fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w") as fh:
                fh.write("%d\n%s\n" % (os.getpid(), utcnow_iso()))
            return True
        except FileExistsError:
            try:
                pid = int(LOCK_PATH.read_text().splitlines()[0])
            except (ValueError, IndexError, OSError):
                pid = None
            alive = False
            if pid:
                try:
                    os.kill(pid, 0)
                    alive = True
                except OSError:
                    alive = False
            if alive:
                return False
            print("Removing stale lock (pid %s not running)" % pid,
                  flush=True)
            try:
                LOCK_PATH.unlink()
            except OSError:
                return False
    return False


def release_lock():
    try:
        LOCK_PATH.unlink()
    except OSError:
        pass


def find_other_runs():
    """Planet-hunt python processes other than this one (e.g. a Test 2
    batch still running). Used to skip gracefully instead of doubling
    the load on the Mini."""
    try:
        out = subprocess.run(["ps", "aux"], capture_output=True,
                             text=True, timeout=30)
    except Exception:
        return []
    mine = os.getpid()
    found = []
    for line in out.stdout.splitlines():
        if not any(p in line for p in OTHER_RUN_PATTERNS):
            continue
        if "grep" in line:
            continue
        parts = line.split()
        try:
            pid = int(parts[1])
        except (IndexError, ValueError):
            continue
        if pid == mine:
            continue
        # Our own parent shell / nohup wrapper may show the script path;
        # only count real python processes.
        if "python" not in line.lower():
            continue
        found.append(line.strip())
    return found


# ---------------------------------------------------------------------------
# Status + alerts
# ---------------------------------------------------------------------------

def default_status():
    return {
        "last_run_started": None,
        "last_run_finished": None,
        "stars_searched_total": 0,
        "queue_depth": 0,
        "runs_completed": 0,
        "last_error": None,
        "current_state": "idle",
        "run_id": None,
        "progress_done": 0,
        "progress_total": 0,
        "last_run": None,
    }


def load_status():
    status = default_status()
    status.update(load_json(STATUS_PATH, {}))
    return status


def save_status(status):
    save_json_atomic(STATUS_PATH, status)


def load_alerts():
    alerts = load_json(ALERTS_PATH, [])
    return alerts if isinstance(alerts, list) else []


def save_alerts(alerts):
    save_json_atomic(ALERTS_PATH, alerts)


def is_ping_worthy(vet_out, search_result):
    """KEEP always alerts. UNCERTAIN alerts only with strong numbers.
    Returns (True/False, reason string)."""
    verdict = vet_out.get("verdict")
    if verdict == "KEEP":
        return True, "vetting verdict KEEP: survived every check"
    if verdict != "UNCERTAIN":
        return False, "vetting verdict %s is not ping-worthy" % verdict
    snr = search_result.get("coarse_combined_snr")
    best = search_result.get("best") or {}
    depth = best.get("depth_ppm")
    ratio = search_result.get("per_sector_depth_ratio")
    sec = vet_out.get("secondary_all_sectors") or {}
    sec_max_snr = sec.get("max_snr")
    rp = vet_out.get("implied_radius_rearth")
    checks = [
        (snr is not None and snr >= ALERT_UNCERTAIN_MIN_SNR,
         "combined SNR %.1f < %.0f" % (snr or 0, ALERT_UNCERTAIN_MIN_SNR)),
        (depth is not None
         and ALERT_DEPTH_PPM_MIN <= depth <= ALERT_DEPTH_PPM_MAX,
         "depth %s ppm outside %d-%d"
         % (depth, ALERT_DEPTH_PPM_MIN, ALERT_DEPTH_PPM_MAX)),
        (ratio is not None and ratio <= ALERT_DEPTH_RATIO_MAX,
         "per-sector depth ratio %s > %.1f" % (ratio, ALERT_DEPTH_RATIO_MAX)),
        (sec_max_snr is None or sec_max_snr < ALERT_SECONDARY_MAX_SNR,
         "secondary eclipse at %.1f sigma" % (sec_max_snr or 0)),
        (rp is not None and rp <= ALERT_MAX_RADIUS_REARTH,
         "implied radius %s R_earth > %.0f"
         % (rp, ALERT_MAX_RADIUS_REARTH)),
    ]
    failed = [reason for ok, reason in checks if not ok]
    if failed:
        return False, "UNCERTAIN but weak: " + "; ".join(failed)
    return True, ("UNCERTAIN with strong numbers (SNR %.1f, depth %.0f ppm, "
                 "depth ratio %.2f, no secondary, Rp %.1f R_earth)"
                 % (snr, depth, ratio, rp))


# ---------------------------------------------------------------------------
# Dashboard (docs/data.json + docs/plots/) -- the public website
# ---------------------------------------------------------------------------

def _latest_run_dir(root=PROJECT_ROOT):
    """Most recent runs/pipeline/runs/<run-id> directory, or None."""
    base = Path(root) / "runs" / "pipeline" / "runs"
    if not base.exists():
        return None
    dirs = [d for d in base.iterdir() if d.is_dir()]
    if not dirs:
        return None
    return sorted(dirs)[-1]


def _latest_completed_run_dir(root=PROJECT_ROOT):
    """Most recent run dir that actually finished (has a summary.json).
    A run still in progress has candidates.json but no summary.json
    yet; the dashboard keeps showing the last completed batch until
    the new one lands instead of blanking the section mid-run."""
    base = Path(root) / "runs" / "pipeline" / "runs"
    if not base.exists():
        return None
    for d in sorted((x for x in base.iterdir() if x.is_dir()),
                    reverse=True):
        if (d / "summary.json").exists():
            return d
    return None


def _cumulative_counts(root=PROJECT_ROOT):
    rows = load_csv_rows(Path(root) / "targets" / "searched.csv")
    verdicts = {k: 0 for k in ("pass","watch","suspect","likely_eb","noise")}
    vetting = {k: 0 for k in ("KEEP","UNCERTAIN","REJECT")}
    for row in rows:
        v=(row.get("verdict") or "").strip()
        if v: verdicts[v]=verdicts.get(v,0)+1
        w=(row.get("vetting_verdict") or "").strip()
        if w: vetting[w]=vetting.get(w,0)+1
    failed=0; base=Path(root)/"runs"/"pipeline"/"runs"
    if base.exists():
        for sp in base.glob("*/summary.json"):
            failed += ((load_json(sp,{}) or {}).get("verdict_counts") or {}).get("fetch_failed",0) or 0
    return {"total":len(rows),"verdict_counts":verdicts,"vetting_verdict_counts":vetting,"n_vetted":sum(vetting.values()),"fetch_failed":failed}


def write_dashboard_data(root=PROJECT_ROOT, summary=None):
    """Rewrite docs/data.json from the live pipeline state, and copy the
    latest run's plots into docs/plots/<run-id>/ so the GitHub Pages
    site (which serves docs/ as its root) can show them.

    data.json schema (also documented in docs/index.html):
      generated, status (as in runs/pipeline/status.json, plus the
      in-progress run_id and progress_done/progress_total while a run
      is going), queue_depth,
      stars_searched_total, runs_completed, latest_batch (the most
      recent run summary + verdict counts), alerts (ping-worthy
      candidates, with fold-plot paths relative to docs/), and
      recent_candidates (top 10 of the latest run, ranked as in
      batch.rank_key, with fold-plot paths relative to docs/).
    """
    import shutil

    root = Path(root)
    status = load_status()
    alerts = load_alerts()
    cumulative = _cumulative_counts(root)
    run_dir = _latest_completed_run_dir(root)
    latest_batch = None
    recent = []
    if run_dir is not None:
        latest_batch = load_json(run_dir / "summary.json", None)
        candidates = load_json(run_dir / "candidates.json", [])
        if candidates:
            from planet_hunt.batch import rank_key

            ranked = sorted(candidates, key=rank_key)[:10]
            run_id = run_dir.name
            plots_out = DASHBOARD_PLOTS_DIR / run_id
            plots_out.mkdir(parents=True, exist_ok=True)
            for src in (run_dir / "plots").glob("*.png"):
                shutil.copy2(src, plots_out / src.name)
            for r in ranked:
                best = r.get("best") or {}
                plot = None
                if r.get("status") == "ok" and best:
                    name = "tic_%d_fold.png" % r["tic"]
                    if (plots_out / name).exists():
                        plot = "plots/%s/%s" % (run_id, name)
                recent.append({
                    "tic": r.get("tic"),
                    "period_days": best.get("period_days"),
                    "depth_ppm": best.get("depth_ppm"),
                    "duration_hours": best.get("duration_hours"),
                    "combined_snr": r.get("coarse_combined_snr"),
                    "n_sectors": len(r.get("sectors") or []),
                    "sectors": r.get("sectors"),
                    "verdict": r.get("verdict", r.get("status", "")),
                    "vetting_verdict": "",
                    "odd_even_ratio": r.get("odd_even_ratio"),
                    "per_sector_depth_ratio": r.get("per_sector_depth_ratio"),
                    "fold_plot": plot,
                })
    # Attach vetting verdicts from the latest run's vetting, if any.
    if run_dir is not None:
        vetting_path = run_dir / "vetting.json"
        if vetting_path.exists():
            for v in load_json(vetting_path, []):
                for row in recent:
                    if row["tic"] == v.get("tic"):
                        row["vetting_verdict"] = v.get("verdict", "")
    # Alerts carry fold plots from their own run dirs; re-point them at
    # the docs/ copies (same filenames, under docs/plots/<run-id>/).
    _reg = load_json(root / "runs" / "pipeline" / "validation_state.json", {}) or {}
    _killed = {int(t) for t, r in (_reg.get("targets") or {}).items()
               if isinstance(r, dict)
               and (r.get("status") == "killed" or r.get("killed"))}
    dash_alerts = []
    for a in alerts:
        if a.get("tic") in _killed:
            continue  # deep-vet alias kill: never resurface
        b = dict(a)
        plot = a.get("fold_plot") or ""
        if plot:
            # Always normalize to plots/<run-id>/<basename>: a stored
            # "plots/<file>.png" has no run-id dir, so keeping it as-is
            # (the old first branch) 404s on the site.
            run_id = a.get("run_id", "")
            if run_id:
                b["fold_plot"] = "plots/%s/%s" % (
                    run_id, plot.rsplit("/", 1)[-1])
            elif plot.startswith("plots/"):
                b["fold_plot"] = plot
        dash_alerts.append(b)
    from planet_hunt.potential import CRITERIA, potential_from_registry
    _potential = potential_from_registry(
        root / "runs" / "pipeline" / "validation_state.json")
    data = {
        "generated": utcnow_iso(),
        "potential_exoplanets": {"count": len(_potential),
            "criteria": CRITERIA, "candidates": _potential},
        "site": "planet-hunt autonomous pipeline",
        "status": {
            "current_state": status.get("current_state"),
            "last_run_started": status.get("last_run_started"),
            "last_run_finished": status.get("last_run_finished"),
            "queue_depth": status.get("queue_depth"),
            "last_error": status.get("last_error"),
            "run_id": status.get("run_id"),
            "progress_done": status.get("progress_done", 0),
            "progress_total": status.get("progress_total", 0),
        },
        "queue_depth": status.get("queue_depth"),
        "stars_searched_total": (cumulative["total"] if cumulative["total"] else status.get("stars_searched_total")),
        "cumulative_verdict_counts": cumulative["verdict_counts"],
        "cumulative_vetting_verdict_counts": cumulative["vetting_verdict_counts"],
        "cumulative_n_vetted": cumulative["n_vetted"],
        "cumulative_fetch_failed": cumulative["fetch_failed"],
        "runs_completed": status.get("runs_completed"),
        "latest_batch": latest_batch,
        "alerts": dash_alerts,
        "recent_candidates": recent,
        "method": {
            "note": "Validated Test 0 pipeline: per-sector BLS, MAD clip, "
                    "odd/even test; dwarf-only targets; section 5 vetting. "
                    "A run with no ping-worthy candidate is a normal pass.",
            "repo": "https://github.com/mountainsaxena/planet-hunt",
        },
    }
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    save_json_atomic(DASHBOARD_DATA_PATH, data)
    print("Dashboard data written: %s (%d alerts, %d recent candidates)"
          % (DASHBOARD_DATA_PATH, len(dash_alerts), len(recent)),
          flush=True)
    return data


def publish_dashboard(root=PROJECT_ROOT, run_id=None):
    """Commit and push the public site data for one run (docs/data.json,
    the run's plots under docs/plots/, and the run's candidates/summary
    JSON). Best effort: a failed publish never fails the run itself --
    the commit stays local and the next run retries. Returns
    (ok, message)."""
    root = Path(root)
    run_dir = (root / "runs" / "pipeline" / "runs" / run_id
               if run_id else _latest_run_dir(root))
    if run_dir is None:
        return False, "no run directory to publish"

    def git(*args, timeout=120):
        return subprocess.run(["git"] + list(args), cwd=str(root),
                              capture_output=True, text=True,
                              timeout=timeout)

    paths = ["docs/data.json", "docs/plots/%s" % run_dir.name]
    for name in ("candidates.json", "summary.json"):
        p = run_dir / name
        if p.exists():
            paths.append(str(p.relative_to(root)))
    add = git("add", *paths)
    if add.returncode != 0:
        return False, "git add failed: %s" % add.stderr.strip()[-300:]
    if git("diff", "--cached", "--quiet").returncode == 0:
        return True, "nothing new to publish"
    msg = ("Pipeline run %s: %s"
           % (run_dir.name, (load_json(run_dir / "summary.json", {}) or {})
              .get("verdict_counts", {})))
    commit = git("commit", "-m", msg)
    if commit.returncode != 0:
        return False, "git commit failed: %s" % commit.stderr.strip()[-300:]
    ok, detail = _push_with_rebase_retry(root, git)
    if ok:
        return True, "published run %s%s" % (run_dir.name, detail)
    return False, ("push failed; leaving the commit local to retry "
                   "next run: %s" % detail)


def _push_with_rebase_retry(root, git):
    """Push main; if the remote moved since our last fetch, pull
    --rebase and push again. A failed rebase is aborted, leaving the
    branch and the working tree exactly as they were -- the rebase
    never touches another agent's uncommitted work (git itself
    refuses to start a rebase that would overwrite it). Returns
    (ok, detail) where detail explains a rebase retry or a failure."""
    push = git("push", "origin", "main")
    if push.returncode == 0:
        return True, ""
    rebase = git("pull", "--rebase")
    if rebase.returncode != 0:
        git("rebase", "--abort")  # best effort; a no-op if no rebase ran
        return False, "pull --rebase failed: %s" % rebase.stderr.strip()[-300:]
    push2 = git("push", "origin", "main")
    if push2.returncode == 0:
        return True, " (after rebase)"
    return False, "push failed after rebase: %s" % push2.stderr.strip()[-300:]


def publish_live_status(root=PROJECT_ROOT, run_id=None, done=0, total=0):
    """Publish a mid-run dashboard snapshot: rewrite docs/data.json
    from the live status (current_state "running", run id, progress
    done/total, queue depth) and push just that file, so the public
    site shows the run while it is still going instead of the
    previous snapshot's "idle". Best effort like publish_dashboard:
    a failed publish never fails the run -- the commit stays local
    and the next update (or the end-of-run publish) retries.
    Returns (ok, message)."""
    root = Path(root)
    write_dashboard_data(root)

    def git(*args, timeout=120):
        return subprocess.run(["git"] + list(args), cwd=str(root),
                              capture_output=True, text=True,
                              timeout=timeout)

    add = git("add", "docs/data.json")
    if add.returncode != 0:
        return False, "git add failed: %s" % add.stderr.strip()[-300:]
    if git("diff", "--cached", "--quiet").returncode == 0:
        return True, "live status unchanged"
    msg = ("Pipeline run %s: live status (%d/%d stars)"
           % (run_id, done, total))
    commit = git("commit", "-m", msg)
    if commit.returncode != 0:
        return False, "git commit failed: %s" % commit.stderr.strip()[-300:]
    ok, detail = _push_with_rebase_retry(root, git)
    if ok:
        return True, "published live status %d/%d%s" % (done, total, detail)
    return False, "live push failed; retry next update: %s" % detail


# ---------------------------------------------------------------------------
# The nightly batch
# ---------------------------------------------------------------------------

def run_star_with_retry(tic, tmag, root):
    """run_star with exponential-backoff retries on fetch failure.
    MAST flakes/throttling heal; 30/90/240 s + jitter, max 3 retries."""
    from planet_hunt.batch import run_star
    result = run_star(tic, tmag, root)
    for delay in (30, 90, 240):
        if result.get("status") != "fetch_failed":
            break
        wait = delay + random.uniform(0, 15)
        print("  TIC %d fetch failed; retrying after %.0f s ..."
              % (tic, wait), flush=True)
        time.sleep(wait)
        result = run_star(tic, tmag, root)
    return result


def _dur_over_period(result):
    best = result.get("best") or {}
    period = best.get("period_days")
    duration_h = best.get("duration_hours")
    if period and duration_h:
        return duration_h / 24.0 / period
    return None


def _priority_score(result):
    """Pre-screen rank for vetting/validation: SNR first, depth in the
    spend-trigger band (>800 ppm) boosted, depth-ratio penalized."""
    best = result.get("best") or {}
    snr = result.get("coarse_combined_snr") or 0
    depth = best.get("depth_ppm") or 0
    ratio = result.get("per_sector_depth_ratio") or 2.0
    score = snr
    if depth > 800:
        score *= 1.5
    if 100 <= depth <= 5000:
        score *= 1.2
    score /= max(1.0, ratio)
    return round(score, 2)


def prune_cache(root=PROJECT_ROOT, keep_tics=None):
    """Delete cached light curves for searched stars that are not
    candidates. Keeps alerts + pass/watch ledger verdicts + keep_tics.
    Returns (files_removed, bytes_freed). Autonomous disk guard."""
    import shutil
    root = Path(root)
    keep = set(keep_tics or [])
    keep |= {a["tic"] for a in load_alerts()}
    keep |= {int(r["tic"]) for r in load_csv_rows(QUEUE_PATH)}
    searched = set()
    for row in load_csv_rows(SEARCHED_PATH):
        try:
            tic = int(row["tic"])
        except (KeyError, ValueError):
            continue
        searched.add(tic)
        if row.get("verdict") in ("pass", "watch"):
            keep.add(tic)
    base = root / "data" / "mastDownload"
    removed = freed = 0
    if not base.exists():
        return 0, 0
    for path in base.rglob("*"):
        if not path.is_file():
            continue
        m = re.search(r"[-_](0\d{15})[-_]", path.name) or re.search(r"tic[_-]?(\d+)", path.name, re.I)
        if not m:
            continue
        tic = int(m.group(1))
        if tic not in keep:
            try:
                freed += path.stat().st_size
                path.unlink()
                removed += 1
            except OSError:
                pass
    # Remove now-empty dirs (best effort)
    for dirpath, dirnames, filenames in os.walk(base, topdown=False):
        if not dirnames and not filenames:
            try:
                os.rmdir(dirpath)
            except OSError:
                pass
    if removed:
        print("Cache prune: removed %d files, freed %.1f MB"
              % (removed, freed / 1e6), flush=True)
    return removed, freed


def _recover_claimed(root):
    """Requeue stars claimed by a crashed batch but never ledgered."""
    claimed = load_json(CLAIMED_PATH, [])
    if not claimed:
        return 0
    ledger = _tics_from_csv(SEARCHED_PATH)
    queue = load_csv_rows(QUEUE_PATH)
    queued = {int(r["tic"]) for r in queue}
    back = [r for r in claimed
            if int(r["tic"]) not in ledger and int(r["tic"]) not in queued]
    if back:
        save_csv_atomic(QUEUE_PATH, back + queue, QUEUE_FIELDS)
        print("Recovered %d claimed stars from crashed batch" % len(back),
              flush=True)
    save_json_atomic(CLAIMED_PATH, [])
    return len(back)


def run_batch(root=PROJECT_ROOT, limit=BATCH_SIZE, run_id=None,
              run_dir=None, progress_callback=None, workers=SEARCH_WORKERS):
    """Search next `limit` queued stars with `workers` processes.
    Deterministic claim order, dedupe by TIC, queue/ledger writes only
    in this process, claimed-chunk recovery on crash. Vets top
    VETTING_CAP_PER_BATCH plausible passes by priority score; the rest
    are deferred to deferred_vetting.json (never silently dropped)."""
    from planet_hunt.batch import make_fold_plot, rank_key, results_table
    from run_vetting import vet_candidate
    from planet_hunt import vet
    root = Path(root)
    run_id = run_id or datetime.now().strftime("%Y-%m-%dT%H%M%S")
    run_dir = Path(run_dir) if run_dir else RUNS_DIR / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    plots_dir = run_dir / "plots"
    plots_dir.mkdir(exist_ok=True)
    json_path = run_dir / "candidates.json"
    started = time.time()
    _recover_claimed(root)
    results = []
    ledger_rows = load_csv_rows(SEARCHED_PATH)
    ledger_tics = {int(r["tic"]) for r in ledger_rows}
    excluded = load_runtime_exclusions(root)
    n_done = 0
    chunk_size = max(1, workers * 5)
    executor = (concurrent.futures.ProcessPoolExecutor(max_workers=workers)
                if workers > 1 else None)
    try:
        while n_done < limit:
            queue = load_csv_rows(QUEUE_PATH)
            if not queue:
                print("Queue empty; stopping batch", flush=True)
                break
            # Claim next chunk deterministically, dropping excluded/dupes
            claim, rest, seen = [], [], set()
            for row in queue:
                tic = int(row["tic"])
                if len(claim) < min(chunk_size, limit - n_done):
                    if tic in excluded or tic in ledger_tics or tic in seen:
                        print("TIC %d excluded/dup; dropping" % tic, flush=True)
                        continue
                    seen.add(tic)
                    claim.append(row)
                else:
                    rest.append(row)
            if not claim:
                save_csv_atomic(QUEUE_PATH, rest, QUEUE_FIELDS)
                break
            save_csv_atomic(QUEUE_PATH, rest, QUEUE_FIELDS)
            save_json_atomic(CLAIMED_PATH, claim)
            chunk_results = {}
            if executor is not None:
                futures = {executor.submit(run_star_with_retry, int(r["tic"]),
                                           float(r["tmag"]), root): r
                           for r in claim}
                for fut in concurrent.futures.as_completed(futures):
                    row = futures[fut]
                    tic = int(row["tic"])
                    try:
                        chunk_results[tic] = fut.result()
                    except Exception:
                        chunk_results[tic] = {"tic": tic, "tmag": float(row["tmag"]),
                                              "status": "failed",
                                              "error": traceback.format_exc()}
            else:
                for row in claim:
                    tic = int(row["tic"])
                    try:
                        chunk_results[tic] = run_star_with_retry(tic, float(row["tmag"]), root)
                    except Exception:
                        chunk_results[tic] = {"tic": tic, "tmag": float(row["tmag"]),
                                              "status": "failed",
                                              "error": traceback.format_exc()}
            # Record in claim order (deterministic ledger/results)
            for row in claim:
                tic = int(row["tic"])
                result = chunk_results[tic]
                result["target_sectors"] = row.get("sectors", "")
                result["priority_score"] = _priority_score(result)
                results.append(result)
                if result.get("status") == "ok" and tic not in ledger_tics:
                    best = result.get("best") or {}
                    ledger_rows.append({
                        "tic": tic, "date_searched": date.today().isoformat(),
                        "verdict": result.get("verdict", ""),
                        "period_days": best.get("period_days"),
                        "depth_ppm": best.get("depth_ppm"),
                        "combined_snr": result.get("coarse_combined_snr"),
                        "vetting_verdict": "", "run_id": run_id})
                    ledger_tics.add(tic)
                n_done += 1
                print("[%d/%d] TIC %d -> %s verdict=%s SNR=%.1f (%.0fs)"
                      % (n_done, limit, tic, result.get("status"),
                         result.get("verdict", "-"),
                         result.get("coarse_combined_snr") or 0,
                         result.get("elapsed_s", 0)), flush=True)
            save_json_atomic(json_path, results)
            save_csv_atomic(SEARCHED_PATH, ledger_rows, SEARCHED_FIELDS)
            save_json_atomic(CLAIMED_PATH, [])
            status = load_status()
            status["queue_depth"] = len(load_csv_rows(QUEUE_PATH))
            status["stars_searched_total"] = len(ledger_rows)
            status["run_id"] = run_id
            status["progress_done"] = n_done
            status["progress_total"] = limit
            status["workers"] = workers
            save_status(status)
            if (progress_callback is not None
                    and n_done % LIVE_STATUS_EVERY < chunk_size
                    and n_done < limit):
                progress_callback(n_done, limit, run_id)
    finally:
        if executor is not None:
            executor.shutdown(wait=True, cancel_futures=False)
    # Pre-screen plausible passes
    plausible = [r for r in results if r.get("verdict") == "pass"
                 and (_dur_over_period(r) is None
                      or _dur_over_period(r) <= GEOMETRIC_DUR_P_MAX)]
    plausible.sort(key=lambda r: -_priority_score(r))
    to_vet = plausible[:VETTING_CAP_PER_BATCH]
    deferred = plausible[VETTING_CAP_PER_BATCH:]
    if deferred:
        dpath = RUNS_DIR / "deferred_vetting.json"
        old = load_json(dpath, [])
        known = {d["tic"] for d in old}
        for r in deferred:
            if r["tic"] not in known:
                old.append({"tic": r["tic"], "run_id": run_id,
                            "priority_score": _priority_score(r),
                            "depth_ppm": (r.get("best") or {}).get("depth_ppm"),
                            "combined_snr": r.get("coarse_combined_snr"),
                            "first_seen": date.today().isoformat()})
        save_json_atomic(dpath, old)
        print("Deferred %d plausible passes over vetting cap %d"
              % (len(deferred), VETTING_CAP_PER_BATCH), flush=True)
    print("Vetting %d of %d geometrically plausible passes ..."
          % (len(to_vet), len(plausible)), flush=True)
    vetting = []
    alerts = load_alerts()
    alert_tics = {a["tic"] for a in alerts}
    new_alerts = []
    if to_vet:
        try:
            catalog = vet.catalog_recheck([r["tic"] for r in to_vet])
        except Exception as exc:
            print("Catalog re-check failed (%s); vetting without it" % exc, flush=True)
            catalog = {"toi": [], "confirmed": [], "ctoi": [], "errors": [str(exc)]}
        vet_results = {}
        try:
            with concurrent.futures.ProcessPoolExecutor(max_workers=3) as vex:
                vfuts = {vex.submit(vet_candidate, r["tic"], r, catalog, root, plots_dir): r for r in to_vet}
                for fut in concurrent.futures.as_completed(vfuts):
                    r0 = vfuts[fut]
                    try:
                        vet_results[r0["tic"]] = fut.result()
                    except Exception:
                        vet_results[r0["tic"]] = {"tic": r0["tic"], "verdict": "UNCERTAIN", "reasons": ["vetting crashed; see log"], "error": traceback.format_exc()}
        except Exception:
            print("Parallel vetting failed; sequential fallback", flush=True)
            vet_results = {}
        for r in to_vet:
            tic = r["tic"]
            print("=== vetting TIC %d ===" % tic, flush=True)
            vout = vet_results.get(tic)
            if vout is None:
                try:
                    vout = vet_candidate(tic, r, catalog, root, plots_dir)
                except Exception:
                    vout = {"tic": tic, "verdict": "UNCERTAIN", "reasons": ["vetting crashed; see log"], "error": traceback.format_exc()}
            vetting.append(vout)
            for row in ledger_rows:
                if int(row["tic"]) == tic and row.get("run_id") == run_id:
                    row["vetting_verdict"] = vout.get("verdict", "")
            save_csv_atomic(SEARCHED_PATH, ledger_rows, SEARCHED_FIELDS)
            worthy, why = is_ping_worthy(vout, r)
            print("  ping-worthy: %s (%s)" % (worthy, why), flush=True)
            if worthy and tic not in alert_tics:
                best = r.get("best") or {}
                depth = best.get("depth_ppm")
                alert = {
                    "tic": tic, "period_days": best.get("period_days"),
                    "depth_ppm": depth, "duration_hours": best.get("duration_hours"),
                    "combined_snr": r.get("coarse_combined_snr"),
                    "sectors": r.get("sectors"),
                    "n_sectors": len(r.get("sectors") or []),
                    "vetting_verdict": vout.get("verdict"),
                    "vetting_reasons": vout.get("reasons"),
                    "implied_radius_rearth": vout.get("implied_radius_rearth"),
                    "odd_even_ratio": r.get("odd_even_ratio"),
                    "per_sector_depth_ratio": r.get("per_sector_depth_ratio"),
                    "fold_plot": vout.get("fold_plot"),
                    "first_seen": date.today().isoformat(),
                    "run_id": run_id, "why_ping_worthy": why,
                    "priority_score": _priority_score(r),
                    # Spend trigger needs FPP from validation; depth leg here
                    "spend_depth_leg": bool(depth and depth > 800),
                }
                alerts.append(alert); alert_tics.add(tic); new_alerts.append(alert)
    # Rank alerts for watcher validation cap (top-N/day by priority)
    alerts.sort(key=lambda a: -(a.get("priority_score") or 0))
    save_alerts(alerts)
    ranked = sorted(results, key=rank_key)
    rows = results_table(results)
    if rows:
        save_csv_atomic(run_dir / "candidates.csv", rows, list(rows[0].keys()))
    plot_targets = [r for r in ranked if r.get("status") == "ok" and r.get("best")][:10]
    plots = []
    try:
        with concurrent.futures.ProcessPoolExecutor(max_workers=6) as pex:
            pfuts = {pex.submit(make_fold_plot, r["tic"], r, plots_dir / ("tic_%d_fold.png" % r["tic"]), root): r for r in plot_targets}
            for fut in concurrent.futures.as_completed(pfuts):
                r0 = pfuts[fut]
                try:
                    fut.result()
                    plots.append(str(plots_dir / ("tic_%d_fold.png" % r0["tic"])))
                except Exception as exc:
                    print("Plot failed for TIC %d: %s" % (r0["tic"], exc), flush=True)
    except Exception as exc:
        print("Parallel plots failed (%s)" % exc, flush=True)
    verdict_counts = {}
    for r in results:
        key = r.get("verdict", r.get("status", "unknown"))
        verdict_counts[key] = verdict_counts.get(key, 0) + 1
    pruned_files, pruned_bytes = prune_cache(root)
    elapsed_min = (time.time() - started) / 60.0
    summary = {
        "run_id": run_id, "n_targets": n_done,
        "n_ok": sum(1 for r in results if r.get("status") == "ok"),
        "verdict_counts": verdict_counts,
        "n_vetted": len(vetting),
        "n_deferred_vetting": len(deferred),
        "vetting_verdicts": {v: sum(1 for x in vetting if x.get("verdict") == v)
                             for v in ("KEEP", "REJECT", "UNCERTAIN")},
        "n_new_alerts": len(new_alerts),
        "new_alert_tics": [a["tic"] for a in new_alerts],
        "workers": workers,
        "stars_per_hour": round(n_done / (elapsed_min / 60.0), 1) if elapsed_min else None,
        "cache_pruned_files": pruned_files,
        "cache_pruned_mb": round(pruned_bytes / 1e6, 1),
        "total_elapsed_min": elapsed_min,
        "plots": plots, "candidates_json": str(json_path),
    }
    save_json_atomic(run_dir / "summary.json", summary)
    print(json.dumps(summary, indent=2), flush=True)
    write_dashboard_data(root, summary)
    return summary
