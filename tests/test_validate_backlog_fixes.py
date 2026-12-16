"""Dec 16 validation-bug regressions.

Run on the Mini: .venv/bin/python -m pytest tests/test_validate_backlog_fixes.py -q
(or plain python3 tests/test_validate_backlog_fixes.py)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import run_validation_batch092924 as V
import validate_backlog as VB


def test_exominer_parser_reads_target_id_past_comment_header():
    fname, tics = V.tic_set("targets/exominer_ffi-*.csv")
    assert fname is not None
    assert len(tics) > 10000, "ExoMiner parser returned %d rows" % len(tics)


def test_lc_sector_regex_spoc_2min_not_timestamp():
    # Old regex read sector 2022057073128 from this name and dropped
    # every 2-min SPOC LC.
    assert V.sector_from_filename(
        "tess2022057073128-s0049-0000000347348366-0221-s_lc.fits") == 49
    assert V.sector_from_filename(
        "hlsp_tess-spoc_tess_phot_0000000229736863-s0026_tess_v1_lc.fits") == 26
    assert V.sector_from_filename(
        "hlsp_qlp_tess_ffi_s0014-0000000001234567_tess_v01_llc.fits") == 14


def test_seed_registry_includes_tri_files(tmp_path=None):
    import tempfile
    from pathlib import Path
    root = Path(tempfile.mkdtemp())
    (root / "runs" / "shard0").mkdir(parents=True)
    (root / "runs" / "shard0" / "tri_111.json").write_text(
        json.dumps({"tic": 111, "FPP": 0.5, "NFPP": 0.4}))
    (root / "runs" / "shard0" / "tri_tic_222.json").write_text(
        json.dumps({"tic": 222, "FPP": 0.1, "NFPP": 0.1}))
    (root / "runs" / "triceratops_results.json").write_text(
        json.dumps([{"tic": 333, "FPP": 0.9, "NFPP": 0.9}]))
    old_repo = VB.REPO
    try:
        VB.REPO = root
        reg, n_seeded, _ = VB.seed_registry(root / "validation_state.json")
    finally:
        VB.REPO = old_repo
    assert n_seeded == 3
    assert set(reg["targets"]) == {"111", "222", "333"}


def _lc(signal, period=1.547, days=54.0, cadence_d=10.0 / 1440.0, seed=1):
    rng = np.random.default_rng(seed)
    t = np.arange(0.0, days, cadence_d)
    fl = 1.0 + signal(t) + rng.normal(0, 400e-6, len(t))
    er = np.full(len(t), 400e-6)
    return t, fl, er


def test_shape_gate_flags_sinusoidal_modulation():
    period, t0 = 1.547, 0.5
    # TIC 287226313-like: A1 ~1100 ppm, broad dip, LS box depth ~1900.
    t, fl, er = _lc(lambda x: -1100e-6 * np.cos(2 * np.pi * (x - t0) / period)
                    - 600e-6 * np.cos(4 * np.pi * (x - t0) / period))
    stellar = {"rad_rsun": 1.454, "mass_msun": 1.25, "logg": 4.21}
    g = VB.shape_gate(t, fl, er, period, t0, 3.84 / 24.0, 1931.0,
                      stellar=stellar, fetch_stellar=False)
    assert g["shape_flag"], g
    assert g["a1_over_depth"] > 0.35
    assert g["fwhm_over_t14"] > 2.0


def test_shape_gate_passes_box_transit():
    period, t0, dur = 3.0, 0.5, 2.5 / 24.0
    def box(x):
        ph = ((x - t0 + period / 2) % period) - period / 2
        return np.where(np.abs(ph) <= dur / 2, -2000e-6, 0.0)
    t, fl, er = _lc(box, period=period)
    stellar = {"rad_rsun": 1.0, "mass_msun": 1.0, "logg": 4.44}
    g = VB.shape_gate(t, fl, er, period, t0, dur, 2000.0,
                      stellar=stellar, fetch_stellar=False)
    assert not g["shape_flag"], g
    assert g["a1_over_depth"] < 0.35


def test_expected_t14_solar():
    # P=3 d, Sun-like: T14 ~2.7 h central.
    t14 = VB.expected_t14_days(3.0, 2000.0,
                               {"rad_rsun": 1.0, "mass_msun": 1.0, "logg": 4.44})
    assert 2.0 < t14 * 24 < 3.5


if __name__ == "__main__":
    test_exominer_parser_reads_target_id_past_comment_header()
    test_lc_sector_regex_spoc_2min_not_timestamp()
    test_seed_registry_includes_tri_files()
    test_shape_gate_flags_sinusoidal_modulation()
    test_shape_gate_passes_box_transit()
    test_expected_t14_solar()
    print("all validation-fix tests passed")
