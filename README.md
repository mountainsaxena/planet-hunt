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
- **Later:** dwarf-planet shift-and-stack search in the Milky Way band, in
  the style of Koblischke's search — a bigger compute job, and only after
  the transit pipeline has proven itself.

## Notes

- All data comes from public archives (MAST / TESS). No credentials are
  used or stored anywhere in this repo.
- A candidate is not a discovery until it survives the validation checks
  and independent confirmation. This repo treats false positives as the
  default hypothesis.
