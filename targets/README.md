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
- `selection_log.json` — counts at each selection step, seed, patches.
- `toi-YYYY-MM-DD.csv` — the TOI table used for exclusion.

## Selection method

1. Query the TIC in each of the 16 patches (Tmag 9.5–12), dedupe.
2. Drop any TIC in the TOI table.
3. Random-sample 300 (seed 42).
4. For each sampled star, query MAST for downloadable TESS light curves
   (`select_per_sector` from `planet_hunt/fetch.py`); keep stars with
   ≥ 2 sectors spanning ≥ 14, in sample order, until 100 are verified.
