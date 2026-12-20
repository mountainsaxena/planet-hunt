from planet_hunt.potential import deep_check, is_potential

def test_criteria():
    assert is_potential(0.1, 900, False, 'ON-TARGET')
    assert not is_potential(0.1, 900, False, 'INCONCLUSIVE')
    assert not is_potential(0.1, 900, True, 'ON-TARGET')
    assert not is_potential(0.2, 900, False, 'ON-TARGET')
    assert not is_potential(0.1, 700, False, 'ON-TARGET')
    assert not is_potential(None, 900, False, 'ON-TARGET')

def test_deep_check():
    d = {'odd_even_ratio_refined': 1.0, 'secondary': {'depth_ppm': 10},
         'ls_depth': {'depth_ppm': 900}, 'shape_flag': False,
         'per_sector_refined': [{'depth_ppm': 900, 'err_ppm': 100}, {'depth_ppm': 850, 'err_ppm': 100}]}
    r = deep_check(1, d, {'verdict': 'ON-TARGET'}, {'hits': []})
    assert r['all_pass']


def test_deep_check_negative_secondary_fails():
    d = {'odd_even_ratio_refined': 1.0, 'secondary': {'depth_ppm': -669}, 'ls_depth': {'depth_ppm': 667}, 'shape_flag': False, 'per_sector_refined': [{'depth_ppm': 41, 'err_ppm': 87}, {'depth_ppm': 1028, 'err_ppm': 70}]}
    r = deep_check(241039866, d, {'verdict': 'ON-TARGET'}, {'hits': []})
    assert not r['all_pass']
    by_name = {c['name']: c for c in r['checks']}
    assert not by_name['secondary_eclipse_ratio']['pass']
    assert not by_name['per_sector_depth_consistency_chi2_dof']['pass']
