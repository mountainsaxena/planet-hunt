"""Nightly planet-hunt runner (also the manual-run entry point).

Usage (on the Mini):
    python run_pipeline.py [--limit N] [--dry-run] [--refill-only]
                          [--no-refill] [--force]

  --limit N     search at most N queued stars (default: BATCH_SIZE = 200)
  --dry-run     prove the full loop on 5 queued stars, then stop
  --refill-only only top up the queue, do not search
  --no-refill   skip the queue refill even if the queue is low
  --force       run even if another planet-hunt process is active
                (dry runs only -- the scheduled run never forces)

The runner is guarded by a lock file (runs/pipeline/.lock) and by a
check for other planet-hunt processes: if a run is already in progress
when the schedule fires, this run exits gracefully without touching
any state. Status lives in runs/pipeline/status.json; ping-worthy
candidates in runs/pipeline/alerts.json.
"""

import argparse
import json
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from planet_hunt.pipeline import (
    BATCH_SIZE,
    QUEUE_REFILL_THRESHOLD,
    QUEUE_TARGET,
    SEARCH_WORKERS,
    STOP_PATH,
    acquire_lock,
    ensure_queue,
    find_other_runs,
    load_status,
    publish_dashboard,
    publish_live_status,
    refill_queue,
    release_lock,
    run_batch,
    save_status,
    utcnow_iso,
    write_dashboard_data,
)


def main_once(argv=None):
    parser = argparse.ArgumentParser(description="Autonomous planet-hunt run")
    parser.add_argument("--limit", type=int, default=BATCH_SIZE)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--refill-only", action="store_true")
    parser.add_argument("--no-refill", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--workers", type=int, default=SEARCH_WORKERS)
    parser.add_argument("--loop", action="store_true", help="24x7 autonomous loop")
    args = parser.parse_args(argv)

    limit = 5 if args.dry_run else args.limit
    if args.dry_run:
        args.force = True  # a 5-star proof run is small; log the override

    if not acquire_lock():
        print("Another pipeline run holds the lock; skipping gracefully.",
              flush=True)
        return 2
    try:
        others = find_other_runs()
        if others and not args.force:
            print("Another planet-hunt run is active; skipping gracefully:",
                  flush=True)
            for line in others:
                print("  " + line, flush=True)
            return 3
        if others:
            print("WARNING: forcing a run while these are active:",
                  flush=True)
            for line in others:
                print("  " + line, flush=True)

        ensure_queue()
        status = load_status()
        status["current_state"] = "running"
        status["last_run_started"] = utcnow_iso()
        status["last_error"] = None
        save_status(status)
        started = time.time()

        if not args.no_refill:
            queue = ensure_queue()
            if len(queue) < QUEUE_REFILL_THRESHOLD:
                print("Queue at %d stars (< %d); refilling ..."
                      % (len(queue), QUEUE_REFILL_THRESHOLD), flush=True)
                refill_queue()
            else:
                print("Queue at %d stars; no refill needed" % len(queue),
                      flush=True)
        if args.refill_only:
            write_dashboard_data()
            status = load_status()
            status["current_state"] = "idle"
            status["last_run_finished"] = utcnow_iso()
            save_status(status)
            print("Refill-only run done (%.1f min)"
                  % ((time.time() - started) / 60.0), flush=True)
            return 0

        # The run id is the local start time, as run_batch generates it
        # when none is given; generating it here lets the dashboard
        # show the run (and its progress) from the very first star.
        run_id = datetime.now().strftime("%Y-%m-%dT%H%M%S")
        status = load_status()
        status["run_id"] = run_id
        status["progress_done"] = 0
        status["progress_total"] = limit
        save_status(status)
        if not args.dry_run:
            ok, msg = publish_live_status(run_id=run_id, done=0,
                                          total=limit)
            print("Live status publish: %s" % msg, flush=True)

        def _live_progress(n_done, total, rid):
            if args.dry_run:
                return
            ok, msg = publish_live_status(run_id=rid, done=n_done,
                                          total=total)
            print("Live status publish: %s" % msg, flush=True)

        summary = run_batch(limit=limit, run_id=run_id, workers=args.workers,
                            progress_callback=_live_progress)
        status = load_status()
        status["current_state"] = "idle"
        status["last_run_finished"] = utcnow_iso()
        status["runs_completed"] = status.get("runs_completed", 0) + 1
        status["last_run"] = summary
        status["progress_done"] = summary.get("n_targets", limit)
        status["progress_total"] = limit
        save_status(status)
        if not args.dry_run:
            ok, msg = publish_dashboard()
            print("Dashboard publish: %s" % msg, flush=True)
            if not ok:
                status = load_status()
                status["last_error"] = "dashboard publish failed: %s" % msg
                save_status(status)
        print("PIPELINE RUN DONE (%.1f min)"
              % ((time.time() - started) / 60.0), flush=True)
        print(json.dumps(summary, indent=2), flush=True)
        return 0
    except Exception:
        status = load_status()
        status["current_state"] = "idle"
        status["last_error"] = traceback.format_exc()[-2000:]
        status["last_run_finished"] = utcnow_iso()
        save_status(status)
        print("PIPELINE RUN FAILED:\n%s" % traceback.format_exc(),
              flush=True)
        return 1
    finally:
        release_lock()




def main():
    """Autonomous entry. --loop: 24x7 self-healing cycles of
    refill-if-low + batch + publish, exponential backoff on failure,
    graceful stop via runs/pipeline/STOP file or SIGTERM. No human
    approval gates; spend/external submission are never done here."""
    import signal as _signal
    if "--loop" not in sys.argv:
        return main_once()
    stop = {"flag": False}
    def _term(signum, frame):
        stop["flag"] = True
        print("SIGTERM received; finishing current cycle then stopping", flush=True)
    _signal.signal(_signal.SIGTERM, _term)
    _signal.signal(_signal.SIGINT, _term)
    argv = [a for a in sys.argv[1:] if a != "--loop"]
    failures = 0
    while not stop["flag"]:
        if STOP_PATH.exists():
            print("STOP file present; loop exiting", flush=True)
            return 0
        try:
            # Refill only when low so search starts immediately; refill
            # budget inside main_once caps each cycle.
            from planet_hunt.pipeline import ensure_queue as _eq, widen_pool
            q = len(_eq())
            cycle_argv = list(argv)
            if "--no-refill" not in cycle_argv:
                cycle_argv.append("--no-refill")  # search first, never starve
            rc = main_once(cycle_argv)
            if rc == 0 and not stop["flag"]:
                # Then refill (bounded budget) and widen pool a few patches
                try:
                    main_once(["--refill-only"])
                except Exception:
                    print("Refill cycle failed:\n%s" % traceback.format_exc(), flush=True)
                try:
                    print("Widen: %s" % widen_pool(max_patches=8), flush=True)
                except Exception:
                    print("Widen failed:\n%s" % traceback.format_exc(), flush=True)
            if rc == 0:
                failures = 0
                time.sleep(10)
            elif rc in (2, 3):
                print("Lock/other run active; waiting 5 min", flush=True)
                time.sleep(300)
            else:
                failures += 1
                wait = min(1800, 60 * (2 ** min(failures, 5)))
                print("Cycle rc=%d; backoff %.0f s" % (rc, wait), flush=True)
                time.sleep(wait)
        except Exception:
            failures += 1
            wait = min(1800, 60 * (2 ** min(failures, 5)))
            print("Loop exception; backoff %.0f s\n%s" % (wait, traceback.format_exc()), flush=True)
            time.sleep(wait)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
