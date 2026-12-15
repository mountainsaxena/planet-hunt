import math
import numpy as np
from planet_hunt.search import combine_sector_snrs

def test_quadrature_not_sum():
    # TIC 319086376 Dec 15 2026: 5.20 + 5.32 summed to 10.2 (bug);
    # quadrature is ~7.44.
    out = combine_sector_snrs([np.array([5.20]), np.array([5.32])])
    assert abs(out[0] - math.hypot(5.20, 5.32)) < 1e-9
    assert out[0] < 7.5

def test_negative_clipped():
    out = combine_sector_snrs([np.array([-5.0, 3.0]), np.array([0.0, 4.0])])
    assert out[0] == 0.0 and abs(out[1] - 5.0) < 1e-9

def test_single_sector_unchanged():
    out = combine_sector_snrs([np.array([1.0, 2.0])])
    assert list(out) == [1.0, 2.0]
