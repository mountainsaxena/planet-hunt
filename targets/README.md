# Test 1 target selection

Test 1 points the validated Test 0 pipeline at stars nobody has reported a
planet (or planet candidate) for, and looks for new transit signals.

## Criteria

- **Brightness:** TESS magnitude 9.5 ≤ Tmag ≤ 12.0. Bright enough that a
  ~100–500 ppm transit is detectable in TESS full-frame-image data, faint
  enough to be numerous and less cherry-picked than the brightest stars.
- **Multi-epoch:** light curves in **≥ 2 TESS sectors** with downloadable
  products, and the sectors **span ≥ 14 sector numbers** — i.e. the star
  was observed in at least two different TESS cycles/years. This is the
  core of the method: a real planet's signal repeats years apart, while
  most artefacts do not.
- **Not already a TOI:** the star's TIC does not appear in the TOI catalog
  (any disposition), current as of the selection date. The TOI table is
  saved alongside the list (`toi-YYYY-MM-DD.csv`, ExoFOP download) so the
  exclusion is reproducible.
- **Sky spread:** sampled from 16 patches (RA every 90° × Dec −60/−20/+20/
  +60, radius 2°) across both hemispheres, so the pilot is not one patch
  of sky sharing one systematic.
- **No galactic-plane exclusion** for the pilot: the crowded Milky Way band
  is exactly where undiscovered objects may hide (Koblischke's dwarf
  planet was found there), and crowding is a validation-stage concern, not
  a selection-stage one.

## Eclipsing binaries

No dedicated EB catalog was easily reachable at selection time: the
Villanova TESS EB page returned no usable catalog file, and the Vizier
copy of the Prša et al. (2022) catalog was not found under its expected
identifier. Mitigations in place:

- Every star with a TOI entry is excluded regardless of disposition, and
  the TOI table's dispositions already flag many vetted EBs.
- Validation flags likely EBs: depth > 10,000 ppm, or odd/even transit
  depths inconsistent with each other.
- A dedicated EB-catalog cross-match (Prša et al. 2022, or the TESS EB
  catalog on MAST) is a future improvement before any candidate is
  claimed.

## Files

- `select_pilot.py` — the selection script (run on the Mini).
- `pilot_100.csv` — the pilot list: TIC, Tmag, RA, Dec, sectors (from
  MAST, verified downloadable), sector span.
- `vetted_20.csv` — 20 pre-vetted bright dwarf stars folded into the
  pilot (see below); their sector lists are MAST TAP lower bounds —
  the authoritative sector list for each star comes from the Mini's
  lightkurve fetch at run time.
- `selection_log.json` — counts at each selection step, seed, patches.
- `toi-YYYY-MM-DD.csv` — the TOI table used for exclusion.

## Pilot composition (100 stars)

- **20 vetted stars** (`vetted_20.csv`): bright dwarfs (Tmag 8.38–8.51,
  Teff 3500–6500 K, logg ≥ 4.0, R 0.4–1.3 R☉, contamination < 0.1),
  checked live on Dec 8, 2026 against the TOI catalog (NASA Exoplanet
  Archive TAP, 8,175 TOIs), the confirmed-planets list (4,569 TICs)
  and the ExoFOP CTOI list (5,139) — none appears in any of them.
  Re-checked on run day against fresh TOI + CTOI downloads: still
  clean. 10 are south continuous-viewing-zone stars with 12–42
  sectors each (one, TIC 375058105, is nearly a twin of the TOI 7930
  host); the other 10 are typical 2–6 sector targets.
- **80 random stars**: Tmag 9.5–12, ≥ 2 sectors spanning ≥ 14 sector
  numbers, TOI-excluded, sampled (seed 42) from 16 sky patches.

## Candidate gates (TEST1_PLAN.md §4, as implemented in batch.py)

A star is a candidate only if ALL of these pass: combined BLS SNR
≥ 7; depth 100–5,000 ppm; duration 0.5–6 h; signal (depth > 0,
SNR > 5) in ≥ 2 sectors; per-sector depths consistent (max/min
≤ 2.0); odd/even depths consistent (ratio ≤ 2.0); no single sector's
depth > 3× the median per-sector depth; and NOT scattered-light
suspect (signal in 2025+ sectors only, or a single dominant sector).
Anything else is a non-detection, a watch, a suspect, or a likely
eclipsing binary — all recorded, none claimed.

## What Test 1 is actually testing

Every 2-min target already gets a transit search by the SPOC pipeline
itself — that is how TOIs are made. A star with no TOI has therefore
already been searched by the professionals. The expected haul of new
planets is ~zero, and a clean run with no candidates still counts as
a pass: it proves the pipeline behaves on fresh stars, and measures
the false-positive rate. Do not lower the gates to manufacture a
candidate.

## Operational notes (Dec 8, 2026)

- **MAST hangs.** A MAST search can hang for 20+ minutes (observed
  Dec 8, stalling selection). All MAST calls go through
  `planet_hunt.fetch.mast_timeout` (SIGALRM: 120 s for target
  selection, 300 s for light-curve fetch), so a hung search fails
  instead of stalling a batch. `select_pilot.py` checkpoints after
  every star (`targets/selection_checkpoint.json`) and resumes from
  it; use `--fresh` to start over.
- **Read-only flux arrays.** lightkurve can return a flattened light
  curve whose flux is a read-only view (seen for QLP sector 103 of
  TIC 123292647), and astropy's binning writes in place, failing with
  "output array is read-only". `clean_and_flatten` and `bin_for_search`
  now rebuild with fresh writable arrays (time passed as plain floats
  on the same numeric scale, so t0/period semantics are unchanged).

## One deliberate difference from the staged driver

The staged `test1_search.py` runs a *global* BLS on the stitched
multi-year light curve. That is not the code path Test 0 validated:
Test 0 explicitly rejected the global BLS (its ~50k-frequency grid
was killed after 7.5 min, and a transit ephemeris cannot stay
phase-coherent across years). The batch runner (`planet_hunt/batch.py`,
`run_test1.py`) instead mirrors Test 0 exactly — per-sector BLS powers
summed on a shared period grid, then per-sector narrow BLS and the
odd/even test on the best sector only.

## Selection method

1. Query the TIC in each of the 16 patches (Tmag 9.5–12), dedupe.
2. Drop any TIC in the TOI table.
3. Random-sample 300 (seed 42).
4. For each sampled star, query MAST for downloadable TESS light curves
   (`select_per_sector` from `planet_hunt/fetch.py`); keep stars with
   ≥ 2 sectors spanning ≥ 14, in sample order, until 100 are verified.

## Test 2 target selection (Dec 8, 2026)

Same brightness (Tmag 9.5-12), multi-epoch (2+ sectors spanning >= 14)
and sky-spread rules as Test 1, plus the lesson from Test 1 vetting:
**dwarf-only, filtered before searching.** Three of Test 1's seven
vetted "planets" orbited giant stars, so Test 2 keeps only dwarfs:
Teff 4000-7000 K, log g >= 4.0, R <= 1.5 R_sun. The cuts live in
`planet_hunt/stellar.py` (`is_dwarf`, fail-closed on missing values)
and are enforced twice: server-side in the TIC query and in Python on
every pool row, and a third time per row in `run_test2.py` (a non-dwarf
row is skipped, never searched).

Exclusions: TOI catalog (fresh ExoFOP download, 7,841 TICs),
confirmed planets (NASA Exoplanet Archive `ps` table, 4,569 TICs --
note the NEA `tic_id` values carry a "TIC " prefix, e.g. "TIC
158923465", which must be stripped before parsing to int), and the
100 Test 1 pilot stars. Pool: 4,012 dwarfs -> 3,988 after exclusions;
900 sampled (seed 44); 798 verified with 2+ sectors spanning >= 14
(45 too few sectors, 57 span too small, 0 search failures); first
500 in sample order became the batch, split into thirds for 3
parallel batch workers.

### Files

- `select_test2.py` -- the selection script (setup phase: TOI +
  confirmed + TIC patches, checkpointed to `selection2_checkpoint.json`).
- `verify_sectors.py` -- parallel sector verification, one process per
  slice (`--slice K --slices 6`), writing `verified_part_K.json`.
- `merge_verified.py` -- merges the 6 parts in sample order, writes
  `test2_500.csv` + `_a/_b/_c` thirds and `selection2_log.json`.
- `test2_500.csv` -- the 500-star batch list with Teff/log g/radius
  per star, so the dwarf filter is auditable from the list itself.
