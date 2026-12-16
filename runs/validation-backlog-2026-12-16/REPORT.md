# Validation backlog 2026-12-16: KEEP 328960069 + top-40 unseen UNCERTAIN

41 validated (refined ephemeris, LS depth, centroid, catalog, TRICERATOPS N=50000). Zero TOI/CTOI/SPOC/ExoMiner hits. Nothing spent/submitted.

## Spend trigger FPP<0.15 AND LS depth>800ppm: 4 formal, 1 credible
- TIC 287226313: FPP~0.000 NFPP~0.000, LS 1931+-90ppm, P1.546778d, SNR21.4, centroid inconclusive 6.6+-6.0arcsec, odd/even consistent, no secondary. CAVEAT broad V/U dip ~0.45d wide, depth rising at 5.76h duration: grazing/on-target EB not excluded. EB/shape deep check before spend.
- TIC 399591142: FPP0.0002 depth3408ppm BUT pulsator/systematic alias (secondary -3368ppm), no TPF. Do not spend.
- TIC 453074248: FPP0.079 depth1275+-486ppm BUT SNR2.6, odd/even ratio10.9, inconsistent sectors. Formal only.
- TIC 11668488: FPP~0 depth2798ppm BUT sinusoidal phase curve, secondary brightening -2638ppm, no TPF, crowded. Do not spend without deep check.

## KEEP 328960069
FPP0.031 NFPP0.0001, LS depth142+-48ppm (pipeline228), P2.654730d, SNR3.0, centroid inconclusive. Depth leg fails; not worth iTelescope.

## Other FPP<0.15 (all depth leg fails)
400055303 FPP0.050 depth247ppm on-target (cleanest shallow); 22740685 0.079/388; 420594117 0.099/265; 165551083 0.038/41; 341411048 0.132/56. Odd/even caveats on 22740685/420594117.

Rest: mostly FPP=1.000 nearby-EB (NEB/NEBx2P) or weak/inconsistent. Per-shard tables in shard*/summary.md, results.json.

## Scaling
validate_backlog.py: registry runs/pipeline/validation_state.json seeded from triceratops results, KEEP-first then priority, --cap/--shard/--prescreen (skip TRICERATOPS coherent SNR<5 daily), deferred_vetting count reported (currently 0; deferred are unvetted passes, vet first). ALERT_VALIDATION_DAILY_CAP 40->120. Alerts ~120/day, TRICERATOPS median3.9min/target: cap160/day x4 shards ~2.7h/shard for ~5d catch-up, then 120/day ~2h/shard steady. First real runner use small (--cap 8) to verify full path.

## Bugs found
ExoMiner parser read 0 rows (comment header/target_id) - prior no-hit checks vacuous; fixed parses 73874, still zero hits here. lc_files sector regex dropped 2-min SPOC sectors; fixed in shard scripts, upstream fix needed. Derived priority for 45 pre-field alerts: TIC389524799 would rank #2 (315.81) under new runner, not in this stored-priority top40 - validate next batch.
