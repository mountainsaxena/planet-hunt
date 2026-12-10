import sys, warnings
warnings.filterwarnings("ignore")
from lightkurve import search_lightcurve
try:
    sr = search_lightcurve("TIC 191600157", mission="TESS")
    print("PROBE OK rows=%d" % len(sr))
    sys.exit(0)
except Exception as e:
    print("PROBE FAIL: %r" % e)
    sys.exit(1)
