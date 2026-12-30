# Planet Hunt

Find exoplanet candidates in public telescope data with Claude — and, later,
dwarf planets too.

## The two stories behind this

1. **The dwarf planet (Nov 2026).** Nolan Koblischke, a PhD student in
   astrophysics at the University of Toronto, gave Claude's new Fable 5.2
   model a single prompt: find Planet Nine in public datasets, or at least a
   new dwarf planet candidate. In under five hours Claude wrote its own
   "shift and stack" software, searched the crowded Milky Way band in NASA's
   public TESS images, and found a bright new dwarf planet candidate beyond
   Neptune — about 700–900 km across, roughly a third the size of Pluto. An
   MIT team found the same object (TESS TNO-2) independently in parallel;
   the two groups joined forces and published together.
   ([Anthropic](https://www.anthropic.com/research/new-dwarf-planet-hidden-in-public-data))

2. **The exoplanet (Oct 2026).** Pavel Rabtsevich, an amateur astronomer,
   used Claude Code to mine NASA's public TESS data and spotted a star
   (TIC 4206066, ~116 light-years away) dimming by ~0.05% every ~3.18 days.
   The signal held up across 2018, 2020 and 2025 observations, and the TESS
   team formally listed it as planet candidate **TOI 7930** in November 2026.

Both discoveries used data anyone can download. The point of this repo is to
see how far that goes.

## Test 0 — reproduce TOI 7930 (this repo's first milestone)

Before searching unsearched stars, prove the pipeline works by recovering a
known planet. Test 0 downloads the public TESS light curves for TIC 4206066,
flattens them, runs a Box Least Squares (BLS) transit search, and validates
the result.

Expected values (Rabtsevich / TOI 7930):

| quantity | expected |
|---|---|
| period | 3.182785 d (preprint; `3.18 d` rounded) |
| transit depth | ~0.05% (~500 ppm) |
| transit duration | ~2 hours |
| signal present | 2018, 2020 and 2025 TESS data |

Success criteria: recovered period within ~1 minute of 3.182785 d, depth within
a factor of ~2 of 500 ppm, and a positive signal (depth > 0, SNR > 5) in at
least 2 sectors.

### Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python test0_toi7930.py
```

Results land in `runs/test0/`: `test0_summary.json`, the phase-fold plot
`toi7930_phase_fold.png`, and the console log. Light curves are cached under
`data/` (gitignored) so repeat runs don't re-download from MAST.

### Result (Dec 8, 2026) — PASSED

Ran on the Mac Mini against TESS sectors 6 (2018, TESS-SPOC), 32 (2020, SPOC)
and 98 (2025, QLP):

| quantity | recovered | expected |
|---|---|---|
| period | 3.182524 d (SNR-weighted consensus across sectors) | 3.182785 d (preprint; TESS team 3.1827878 d) |
| transit depth | 403 ppm | ~500 ppm |
| transit duration | 1.92 h | ~2 h |
| per-sector depth / SNR | S6 403 ppm / 8.6; S32 376 ppm / 3.0; S98 417 ppm / 7.0 | -- |
| odd/even depths (sector 6) | 376 / 441 ppm | consistent |

Period error 0.38 min (23 s); depth ratio 0.81x; signal in 2 of 3 sectors
at SNR > 5. Full numbers in `runs/test0/test0_summary.json`.

## How the pipeline works

- `planet_hunt/fetch.py` — search MAST and download PDCSAP light curves for
  a TIC, stitch sectors in time order.
- `planet_hunt/search.py` — remove NaNs/outliers, flatten stellar
  variability (Savitzky–Golay), bin to 10 min, run astropy's Box Least
  Squares over a period grid.
- `planet_hunt/validate.py` — phase-fold plot; per-sector narrow-BLS depth
  check (is the signal in each sector independently?); odd/even transit
  depth test (an eclipsing binary usually shows different odd/even depths).

## Roadmap

- **Test 0 (done first):** re-find TOI 7930. Pipeline validation only.
- **Test 1:** run the same search on unsearched stars — pick TESS targets
  with no known candidate and look for new transit signals, with the same
  validation bar (multi-sector, odd/even, cross-checks against known
  catalogues) before anything is claimed. Pilot done Dec 8, 2026: 100 stars, 12 passed the gates, 5 of those geometrically implausible.
- **Test 1 vetting (Dec 8, 2026):** the 7 plausible passes went through section 5 vetting (planet_hunt/vet.py, run_vetting.py, runs/test1-vetting/). Result: **0 survivors -- 5 REJECT, 2 UNCERTAIN.** Three of the seven orbit giant stars (implied radii 26-612 R_earth); TIC 246904264, the only dwarf-host planet-sized signal, fails because its transits alternate between full depth and absent within a sector (6 of 11 well-measured transits >3 sigma shallower than the sector depth) -- a spotted rotating star, not a repeating transit. The two UNCERTAIN cases (TIC 238487061, TIC 114684259) need a centroid / neighbour check and a closer look at the fold shape; neither is a discovery claim.
- **Test 2 (Dec 8, 2026):** 500-star dwarf-only batch. Targets filtered on
  stellar type BEFORE searching (Teff 4000-7000 K, log g >= 4.0,
  R <= 1.5 R_sun; `planet_hunt/stellar.py`, enforced in the TIC query and
  re-checked per row at run time), excluding the TOI catalog, confirmed
  planets (NASA Exoplanet Archive ps table, 4,569 TICs), and the Test 1
  pilot stars. Pool 4,012 dwarfs -> 3,988 after exclusions -> 798 verified
  with 2+ sectors spanning >= 14 (6 parallel sector-verification workers;
  sequential verification ran ~48 s/star, which would have taken ~9 h).
  First 500 searched in 3 parallel batch workers (~65 min wall). Result:
  25 pass, 118 watch, 154 likely EB, 129 suspect, 74 noise. Vetting of
  the 13 geometrically plausible passes (dur/P <= 0.12): **0 survivors --
  5 REJECT, 8 UNCERTAIN.** No discovery claimed. The 8 UNCERTAIN are
  stuck on noisy per-transit depths (median per-transit SE comparable to
  the depth), so the pipeline can neither kill nor confirm them; the most
  planet-sized is TIC 114244672 (Rp 2.6 R_earth, 253 ppm, P 6.91 d).
  All 13 re-ran and reproduced; catalog re-check clean.
- **Later:** dwarf-planet shift-and-stack search in the Milky Way band, in
  the style of Koblischke's search — a bigger compute job, and only after
  the transit pipeline has proven itself.

## Notes

- All data comes from public archives (MAST / TESS). No credentials are
  used or stored anywhere in this repo.
- A candidate is not a discovery until it survives the validation checks
  and independent confirmation. This repo treats false positives as the
  default hypothesis.

## Autonomous pipeline

The Mini now hunts on its own. Every night at 2:00am PT a launchd job
(`com.sonam.planethunt`, `~/Library/LaunchAgents/com.sonam.planethunt.plist`)
runs `run_pipeline.py`, which:

1. **Refills the target queue** (`targets/queue.csv`) when it drops below
   500 stars, by querying the TIC for dwarf stars (Teff 4000–7000 K,
   log g ≥ 4.0 when known, R ≤ 1.5 R☉ when known, Tmag 9.5–12) in sky
   patches (36 patches, radius 2 deg, Dec -40/0/+40; widened Dec 14,
   2026 by 24 patches at the same cuts, sector checks parallelized
   across 6 workers), excluding the TOI
   catalog, CTOI entries, stars with a prior SPOC or FFI
   threshold-crossing event, the Test 1 pilot list, the Test 2 list,
   and everything already searched. Each queued star is verified to have
   light curves in ≥ 2 sectors spanning ≥ 14 sector numbers before it
   is queued.
2. **Searches the next 500 queued stars** with the validated pipeline
   (per-sector BLS, MAD clip, odd/even test), then **vets the
   geometrically plausible passes** (duration/period ≤ 0.12) with the
   section 5 checks (fold shape, secondary eclipse, raw transits,
   stellar parameters, catalog re-check).
3. **Records ping-worthy candidates** in `runs/pipeline/alerts.json` and
   updates `runs/pipeline/status.json` (last run, queue depth, total
   searched, current state, last error). A run with no ping-worthy
   candidate is a normal, successful run.
4. **Publishes the dashboard**: rewrites `docs/data.json` and copies the
   run's plots to `docs/plots/<run-id>/`, then commits and pushes
   `docs/` plus the run's `candidates.json`/`summary.json`. The public
   site updates with every run. A failed publish never fails the run —
   the commit stays local and the next run retries. Pushes are
   rebase-robust: if the remote moved, the runner pulls `--rebase`
   and retries (aborting the rebase if it fails), so a change pushed
   mid-run never strands the run's publish.
5. **Keeps the site live during the run**: at run start, and every 25
   stars, the runner rewrites `docs/data.json` (current_state
   `running`, run id, progress n/N, queue depth) and pushes just that
   file, so the dashboard shows the run in progress instead of the
   previous snapshot's `idle`. While a run is going, the "latest
   batch" section keeps showing the last completed run.

### What is ping-worthy

- Vetting verdict **KEEP** (survived every check) — always.
- Vetting verdict **UNCERTAIN** with strong numbers — combined (quadrature) SNR ≥ 10,
  depth 100–5000 ppm, per-sector depth ratio ≤ 2.0, no secondary eclipse
  (max secondary SNR < 3), implied radius ≤ 20 R⊕.
- Raw BLS passes are **not** ping-worthy: Test 1 produced 12 passes per
  100 stars with 0 survivors, so alerting on passes would spam.

### Runtime state (on the Mini, not committed)

- `runs/pipeline/status.json` — last run started/finished, stars
  searched total, queue depth, runs completed, last error, current
  state (`idle` / `running`), run id and progress (`progress_done` /
  `progress_total`) while a run is going, last run summary.
- `runs/pipeline/alerts.json` — append-only list of ping-worthy
  candidates (TIC, period, depth, duration, SNR, sectors, vetting
  verdict and reasons, fold-plot path, first-seen date, run id).
- `targets/queue.csv` — live queue (runtime state). The committed
  `targets/queue_seed.csv` is the starting snapshot; the pipeline
  copies it to `queue.csv` on first run.
- `targets/searched.csv` — ledger of everything searched (TIC, date,
  verdict, vetting verdict, run id). Stars that fail (e.g. a MAST
  flake) are left out of the ledger, so a later refill may retry them.
- `runs/pipeline/runs/<run-id>/` — per-run candidates, summary, plots.
- `runs/pipeline/logs/` — launchd output logs.

### Safety

- **Lock file** (`runs/pipeline/.lock`): if a run is already in
  progress when the schedule fires, the new run exits gracefully
  without touching any state. A lock whose pid is dead is treated as
  stale and removed.
- **Other-run check**: the runner also skips if another planet-hunt
  process (Test 1/Test 2/vetting) is running, so it never doubles the
  load on the Mini.
- **Per-star isolation**: a star that fails cannot kill the run; results
  are written incrementally after every star, so a crash loses at most
  the star in flight.
- **Network tolerance**: MAST calls time out instead of hanging
  (120 s for selection, 300 s for fetches); a fetch failure is retried
  once after 60 s.

### Manual runs

```bash
cd ~/ml/planet-hunt
.venv/bin/python run_pipeline.py --dry-run     # prove the loop on 5 stars
.venv/bin/python run_pipeline.py --limit 50    # one 50-star run now
.venv/bin/python run_pipeline.py --refill-only # top up the queue only
```

### Setting up from a fresh clone

The Mini is the runner; this repo is the source of truth. On a fresh
machine (macOS, Python 3.9+):

```bash
git clone git@github.com:mountainsaxena/planet-hunt.git
cd planet-hunt
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp macos/com.sonam.planethunt.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.sonam.planethunt.plist
```

The first run copies `targets/queue_seed.csv` to the live
`targets/queue.csv` and starts searching; the queue refills itself
from the TIC when it drops below 200. Check the schedule with
`launchctl print gui/$(id -u)/com.sonam.planethunt`; check the
pipeline's own state in `runs/pipeline/status.json`.

### Dashboard (public website)

`docs/index.html` + `docs/app.js` render the pipeline's live state
from `docs/data.json` (status, queue depth, latest batch verdicts,
ping-worthy alerts, recent candidates with phase-fold plots). No build
step, no backend, relative paths only. The pipeline rewrites
`docs/data.json` on every run and publishes it with the run's plots.

**Publishing the site (GitHub Pages):** the site is live at
https://planet-hunt.sonamsaxena.com once Pages is enabled on the
repo with source "Deploy from a branch", branch `main`, folder
`/docs`. The custom domain is set by the `docs/CNAME` file in this
repo (contents: `planet-hunt.sonamsaxena.com`); DNS is a CNAME
`planet-hunt` → `mountainsaxena.github.io`. Via the API:

```bash
curl -X POST -H "Authorization: Bearer <token>" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/mountainsaxena/planet-hunt/pages \
  -d '{"source":{"branch":"main","path":"/docs"},"cname":"planet-hunt.sonamsaxena.com"}'
```

Or in one click: repo Settings → Pages → Build and deployment →
Source "Deploy from a branch" → Branch `main`, folder `/docs` → Save,
then under Custom domain enter `planet-hunt.sonamsaxena.com` → Save
(and tick Enforce HTTPS once the certificate is issued).

## Option B 24x7 autonomous loop (Dec 15, 2026, Sonam-approved)

- `run_pipeline.py --loop --workers 6 --limit 500` under launchd
  KeepAlive/RunAtLoad (`macos/com.sonam.planethunt.plist`). Cycles:
  refill if queue <1000 (target 4000, 60-min budget, 10 workers),
  search batch 500 with 6 parallel workers, vet top-40 plausible by
  priority score (rest deferred to `runs/pipeline/deferred_vetting.json`),
  prune non-candidate light-curve cache, publish dashboard.
- Self-healing: exponential backoff on cycle failure, MAST fetch
  retries 30/90/240 s, claimed-chunk recovery after a crash,
  deterministic claim order + TIC dedupe, lock prevents overlap.
- Sky widened to 480 patches (RA step 11.25 deg, Dec -70..+70 step 10,
  radius 2 deg), same dwarf cuts/exclusions/alert rules. Pool cache
  weekly. Refill rejects are ledgered in `targets/refill_rejected.csv`
  so failed stars are never rechecked.
- Alerts carry `priority_score` and `spend_depth_leg` (depth >800 ppm);
  watcher validates cap 160/day in 4 shards; spend trigger is
  FPP<0.05 AND NFPP<0.01 AND depth>800 ppm AND radius 1-4.5 Rearth AND shape pass (tightened Dec 30 2026; FPP<0.15 is triage only).
  Shape gate (Dec 20, 2026): harmonics a1-a12 (flag any
  a_k/depth>0.35 at >=5 sigma) + negative-secondary gate
  (brightening <-0.3x depth at >=5 sigma), before TRICERATOPS --
  flagged targets get no FPP read. Added after four pulsator
  aliases cleared the old a1-only gate with excellent FPPs
  (TIC 274072448 P/3, 80854557 P/5, 241039866 P/5, 252760182
  a9/9x); all four marked killed in the registry, never
  resurface. **Potential Exoplanet Identified** (site category,
  currently 0) additionally requires the current harmonic-gate
  marker and centroid ON-TARGET; entry automatically runs
  a free deep check (odd/even, secondary, per-sector, shape,
  centroid, catalog) with no waiting. No spend or external
  submission is ever done by the loop.
- Stop: `touch runs/pipeline/STOP` (graceful, between cycles) or
  `launchctl bootout gui/$(id -u)/com.sonam.planethunt`.
  Restart: remove STOP, `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.sonam.planethunt.plist`.


## Late-K/M pilot (Dec 30, 2026, Sonam-approved)

Funnel audit (99,402 FGK stars, 0 bookable): FPP<0.15 rate fell with
depth (34% <300ppm, 22% 300-800, 10% >800) -- the 800ppm leg selected
contaminants. Pilot pool: Teff 3200-4500 K, Rstar <=0.65 Rsun
(required), logg>=4, Tmag 9.0-12.5, TIC contratio <=0.10 (neighbor
flux proxy; literal 42arcsec/dmag<=7.7 Gaia cut rejects ~every star,
numcont 30-46, so contratio + centroid is the operable version),
full-sky TIC tiling (858 patches, r=5deg), excluding searched /
TOI / CTOI / SPOC TCE / FFI TCE. Build: `build_pilot_pool.py` ->
`targets/queue_pool_latekm.json` + `targets/pilot_latekm_summary.json`
(attrition). Queue refill verifies >=2 sectors, span>=14 as before.
FGK queue archived; search throughput goes to pilot stars only.
Existing 300-800ppm backlog keeps validating at low priority.

Spend/Potential (tightened): FPP<0.05, NFPP<0.01, depth>800ppm,
implied radius 1.0-4.5 Rearth, a1-a12+negsec shape pass, centroid
ON-TARGET for Potential. Cheap kills before TRICERATOPS: harmonic
gate, odd/even (0.5-2.0), secondary ratio <0.5, per-sector chi2/dof
<=25, then centroid, then TRICERATOPS.

**Pilot stop rule:** after 20,000 pilot stars searched, continue
only if the >800ppm FPP<0.15 rate beats the FGK-era 10% AND at
least one candidate reaches deep vet alive. Otherwise stop and
revisit (lower depth leg = goal change to statistical candidates).
No spend/booking/submission without Sonam, as always.
