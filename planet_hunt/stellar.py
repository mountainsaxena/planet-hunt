"""Dwarf-star cuts for planet-hunt target selection.

Test 1's vetting showed why this matters: 3 of its 7 "planets" orbited
giant stars (implied radii 22-612 R_earth). The batch is dwarf-only, so
the cuts are enforced in code -- in the TIC query (server-side) AND in
Python (is_dwarf) on every row -- not just baked into a target list.

Cuts (documented, Test 2):
  Teff  4000-7000 K  (FGK dwarfs; cooler M dwarfs are a later batch)
  log g >= 4.0       (dwarfs; giants are log g < ~3.5, subgiants 3.5-4.0)
  R     <= 1.5 R_sun (dwarfs; giants are far larger)
"""

import math

DWARF_TEFF_K = (4000.0, 7000.0)
DWARF_LOGG_MIN = 4.0
DWARF_RAD_RSUN_MAX = 1.5


def is_dwarf(teff_k=None, logg=None, rad_rsun=None):
    """True only if all three stellar parameters are known and in range.

    A missing (None/NaN) parameter fails closed: the star is NOT
    treated as a dwarf, so it never enters a dwarf-only batch.
    """
    try:
        teff = float(teff_k)
        lg = float(logg)
        rad = float(rad_rsun)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(teff) and math.isfinite(lg) and math.isfinite(rad)):
        return False
    return (
        DWARF_TEFF_K[0] <= teff <= DWARF_TEFF_K[1]
        and lg >= DWARF_LOGG_MIN
        and rad <= DWARF_RAD_RSUN_MAX
    )
