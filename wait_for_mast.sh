#!/bin/zsh
# Probe MAST search every 10 min; when it recovers, run the centroid checks.
cd ~/ml/planet-hunt
LOG=runs/centroid-checks/watcher.log
echo "[$(date)] watcher started" >> "$LOG"
for i in {1..36}; do
  if timeout 100 ./.venv/bin/python probe_mast.py >> "$LOG" 2>&1; then
    echo "[$(date)] MAST recovered after $i probes; launching centroid run" >> "$LOG"
    ./.venv/bin/python -u run_centroid_checks.py >> runs/centroid-checks/run.log 2>&1
    echo "[$(date)] centroid run finished, exit $?" >> "$LOG"
    exit 0
  fi
  echo "[$(date)] probe $i: MAST still down" >> "$LOG"
  sleep 600
done
echo "[$(date)] gave up after 36 probes (~6h)" >> "$LOG"
