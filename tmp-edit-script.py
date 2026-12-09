"""Apply the live-dashboard-status edits to the planet-hunt repo.

Each edit is an exact-match replacement (must occur exactly once).
Run on the Mini from the repo root; writes nothing except the four
edited files. No pipeline code is imported or executed.
"""
import ast
import sys
from pathlib import Path

ROOT = Path("/Users/sonamsaxena/ml/planet-hunt")

EDITS = [
    # --- planet_hunt/pipeline.py -------------------------------------
    ("planet_hunt/pipeline.py",
     '- A run with no ping-worthy candidate is a normal, successful run.\n'
     '- The runner is resume-safe and network-tolerant: per-star failures are\n'
     '  logged, never crash a run; results are written incrementally.\n',
     '- A run with no ping-worthy candidate is a normal, successful run.\n'
     '- The runner is resume-safe and network-tolerant: per-star failures are\n'
     '  logged, never crash a run; results are written incrementally.\n'
     '- While a run is going, the runner rewrites docs/data.json at run start\n'
     '  and every 25 stars and pushes just that file, so the public site shows\n'
     '  "running" with progress instead of the previous snapshot\'s "idle".\n'),
    ("planet_hunt/pipeline.py",
     'BATCH_SIZE = 200\n'
     'QUEUE_REFILL_THRESHOLD = 200  # refill when the queue drops below one night\n',
     'BATCH_SIZE = 200\n'
     'LIVE_STATUS_EVERY = 25  # push a live dashboard update every N stars\n'
     'QUEUE_REFILL_THRESHOLD = 200  # refill when the queue drops below one night\n'),
    ("planet_hunt/pipeline.py",
     '        "current_state": "idle",\n'
     '        "last_run": None,\n'
     '    }\n',
     '        "current_state": "idle",\n'
     '        "run_id": None,\n'
     '        "progress_done": 0,\n'
     '        "progress_total": 0,\n'
     '        "last_run": None,\n'
     '    }\n'),
    ("planet_hunt/pipeline.py",
     'def _latest_run_dir(root=PROJECT_ROOT):\n'
     '    """Most recent runs/pipeline/runs/<run-id> directory, or None."""\n'
     '    base = Path(root) / "runs" / "pipeline" / "runs"\n'
     '    if not base.exists():\n'
     '        return None\n'
     '    dirs = [d for d in base.iterdir() if d.is_dir()]\n'
     '    if not dirs:\n'
     '        return None\n'
     '    return sorted(dirs)[-1]\n',
     'def _latest_run_dir(root=PROJECT_ROOT):\n'
     '    """Most recent runs/pipeline/runs/<run-id> directory, or None."""\n'
     '    base = Path(root) / "runs" / "pipeline" / "runs"\n'
     '    if not base.exists():\n'
     '        return None\n'
     '    dirs = [d for d in base.iterdir() if d.is_dir()]\n'
     '    if not dirs:\n'
     '        return None\n'
     '    return sorted(dirs)[-1]\n'
     '\n'
     '\n'
     'def _latest_completed_run_dir(root=PROJECT_ROOT):\n'
     '    """Most recent run dir that actually finished (has a summary.json).\n'
     '    A run still in progress has candidates.json but no summary.json\n'
     '    yet; the dashboard keeps showing the last completed batch until\n'
     '    the new one lands instead of blanking the section mid-run."""\n'
     '    base = Path(root) / "runs" / "pipeline" / "runs"\n'
     '    if not base.exists():\n'
     '        return None\n'
     '    for d in sorted((x for x in base.iterdir() if x.is_dir()),\n'
     '                    reverse=True):\n'
     '        if (d / "summary.json").exists():\n'
     '            return d\n'
     '    return None\n'),
    ("planet_hunt/pipeline.py",
     '    data.json schema (also documented in docs/index.html):\n'
     '      generated, status (as in runs/pipeline/status.json), queue_depth,\n',
     '    data.json schema (also documented in docs/index.html):\n'
     '      generated, status (as in runs/pipeline/status.json, plus the\n'
     '      in-progress run_id and progress_done/progress_total while a run\n'
     '      is going), queue_depth,\n'),
    ("planet_hunt/pipeline.py",
     '    root = Path(root)\n'
     '    status = load_status()\n'
     '    alerts = load_alerts()\n'
     '    run_dir = _latest_run_dir(root)\n',
     '    root = Path(root)\n'
     '    status = load_status()\n'
     '    alerts = load_alerts()\n'
     '    run_dir = _latest_completed_run_dir(root)\n'),
    ("planet_hunt/pipeline.py",
     '        "status": {\n'
     '            "current_state": status.get("current_state"),\n'
     '            "last_run_started": status.get("last_run_started"),\n'
     '            "last_run_finished": status.get("last_run_finished"),\n'
     '            "queue_depth": status.get("queue_depth"),\n'
     '            "last_error": status.get("last_error"),\n'
     '        },\n',
     '        "status": {\n'
     '            "current_state": status.get("current_state"),\n'
     '            "last_run_started": status.get("last_run_started"),\n'
     '            "last_run_finished": status.get("last_run_finished"),\n'
     '            "queue_depth": status.get("queue_depth"),\n'
     '            "last_error": status.get("last_error"),\n'
     '            "run_id": status.get("run_id"),\n'
     '            "progress_done": status.get("progress_done", 0),\n'
     '            "progress_total": status.get("progress_total", 0),\n'
     '        },\n'),
    ("planet_hunt/pipeline.py",
     '    push = git("push", "origin", "main")\n'
     '    if push.returncode == 0:\n'
     '        return True, "published run %s" % run_dir.name\n'
     '    # Push failed (usually the remote moved): retry once after a rebase,\n'
     '    # but only if the working tree is otherwise clean -- never touch\n'
     '    # another agent\'s uncommitted work.\n'
     '    dirty = git("status", "--porcelain").stdout.strip()\n'
     '    if dirty:\n'
     '        return False, ("push failed and working tree is dirty; leaving "\n'
     '                       "the commit local to retry next run: %s"\n'
     '                       % push.stderr.strip()[-200:])\n'
     '    rebase = git("pull", "--rebase")\n'
     '    if rebase.returncode != 0:\n'
     '        return False, "pull --rebase failed: %s" % rebase.stderr.strip()[-300:]\n'
     '    push2 = git("push", "origin", "main")\n'
     '    if push2.returncode == 0:\n'
     '        return True, "published run %s (after rebase)" % run_dir.name\n'
     '    return False, "push failed after rebase: %s" % push2.stderr.strip()[-300:]\n',
     '    ok, detail = _push_with_rebase_retry(root, git)\n'
     '    if ok:\n'
     '        return True, "published run %s%s" % (run_dir.name, detail)\n'
     '    return False, ("push failed; leaving the commit local to retry "\n'
     '                   "next run: %s" % detail)\n'
     '\n'
     '\n'
     'def _push_with_rebase_retry(root, git):\n'
     '    """Push main; if the remote moved since our last fetch, pull\n'
     '    --rebase and push again. A failed rebase is aborted, leaving the\n'
     '    branch and the working tree exactly as they were -- the rebase\n'
     '    never touches another agent\'s uncommitted work (git itself\n'
     '    refuses to start a rebase that would overwrite it). Returns\n'
     '    (ok, detail) where detail explains a rebase retry or a failure."""\n'
     '    push = git("push", "origin", "main")\n'
     '    if push.returncode == 0:\n'
     '        return True, ""\n'
     '    rebase = git("pull", "--rebase")\n'
     '    if rebase.returncode != 0:\n'
     '        git("rebase", "--abort")  # best effort; a no-op if no rebase ran\n'
     '        return False, "pull --rebase failed: %s" % rebase.stderr.strip()[-300:]\n'
     '    push2 = git("push", "origin", "main")\n'
     '    if push2.returncode == 0:\n'
     '        return True, " (after rebase)"\n'
     '    return False, "push failed after rebase: %s" % push2.stderr.strip()[-300:]\n'
     '\n'
     '\n'
     'def publish_live_status(root=PROJECT_ROOT, run_id=None, done=0, total=0):\n'
     '    """Publish a mid-run dashboard snapshot: rewrite docs/data.json\n'
     '    from the live status (current_state "running", run id, progress\n'
     '    done/total, queue depth) and push just that file, so the public\n'
     '    site shows the run while it is still going instead of the\n'
     '    previous snapshot\'s "idle". Best effort like publish_dashboard:\n'
     '    a failed publish never fails the run -- the commit stays local\n'
     '    and the next update (or the end-of-run publish) retries.\n'
     '    Returns (ok, message)."""\n'
     '    root = Path(root)\n'
     '    write_dashboard_data(root)\n'
     '\n'
     '    def git(*args, timeout=120):\n'
     '        return subprocess.run(["git"] + list(args), cwd=str(root),\n'
     '                              capture_output=True, text=True,\n'
     '                              timeout=timeout)\n'
     '\n'
     '    add = git("add", "docs/data.json")\n'
     '    if add.returncode != 0:\n'
     '        return False, "git add failed: %s" % add.stderr.strip()[-300:]\n'
     '    if git("diff", "--cached", "--quiet").returncode == 0:\n'
     '        return True, "live status unchanged"\n'
     '    msg = ("Pipeline run %s: live status (%d/%d stars)"\n'
     '           % (run_id, done, total))\n'
     '    commit = git("commit", "-m", msg)\n'
     '    if commit.returncode != 0:\n'
     '        return False, "git commit failed: %s" % commit.stderr.strip()[-300:]\n'
     '    ok, detail = _push_with_rebase_retry(root, git)\n'
     '    if ok:\n'
     '        return True, "published live status %d/%d%s" % (done, total, detail)\n'
     '    return False, "live push failed; retry next update: %s" % detail\n'),
    ("planet_hunt/pipeline.py",
     'def run_batch(root=PROJECT_ROOT, limit=BATCH_SIZE, run_id=None,\n'
     '              run_dir=None):\n'
     '    """Search the next `limit` queued stars and vet the geometrically\n'
     '    plausible passes. Writes results incrementally; a crash loses at\n'
     '    most the star in flight."""\n',
     'def run_batch(root=PROJECT_ROOT, limit=BATCH_SIZE, run_id=None,\n'
     '              run_dir=None, progress_callback=None):\n'
     '    """Search the next `limit` queued stars and vet the geometrically\n'
     '    plausible passes. Writes results incrementally; a crash loses at\n'
     '    most the star in flight. Every LIVE_STATUS_EVERY stars (except\n'
     '    the last, which the end-of-run publish covers), calls\n'
     '    progress_callback(n_done, limit, run_id) if one was given, so the\n'
     '    caller can push a live dashboard update."""\n'),
    ("planet_hunt/pipeline.py",
     '        n_done += 1\n'
     '        status = load_status()\n'
     '        status["queue_depth"] = len(load_csv_rows(QUEUE_PATH))\n'
     '        status["stars_searched_total"] = len(ledger_rows)\n'
     '        save_status(status)\n',
     '        n_done += 1\n'
     '        status = load_status()\n'
     '        status["queue_depth"] = len(load_csv_rows(QUEUE_PATH))\n'
     '        status["stars_searched_total"] = len(ledger_rows)\n'
     '        status["run_id"] = run_id\n'
     '        status["progress_done"] = n_done\n'
     '        status["progress_total"] = limit\n'
     '        save_status(status)\n'
     '        if (progress_callback is not None\n'
     '                and n_done % LIVE_STATUS_EVERY == 0 and n_done < limit):\n'
     '            progress_callback(n_done, limit, run_id)\n'),
    # --- run_pipeline.py ------------------------------------------------
    ("run_pipeline.py",
     'import argparse\n'
     'import json\n'
     'import sys\n'
     'import time\n'
     'import traceback\n'
     'from pathlib import Path\n',
     'import argparse\n'
     'import json\n'
     'import sys\n'
     'import time\n'
     'import traceback\n'
     'from datetime import datetime\n'
     'from pathlib import Path\n'),
    ("run_pipeline.py",
     '    publish_dashboard,\n',
     '    publish_dashboard,\n'
     '    publish_live_status,\n'),
    ("run_pipeline.py",
     '            return 0\n'
     '\n'
     '        summary = run_batch(limit=limit)\n',
     '            return 0\n'
     '\n'
     '        # The run id is the local start time, as run_batch generates it\n'
     '        # when none is given; generating it here lets the dashboard\n'
     '        # show the run (and its progress) from the very first star.\n'
     '        run_id = datetime.now().strftime("%Y-%m-%dT%H%M")\n'
     '        status = load_status()\n'
     '        status["run_id"] = run_id\n'
     '        status["progress_done"] = 0\n'
     '        status["progress_total"] = limit\n'
     '        save_status(status)\n'
     '        if not args.dry_run:\n'
     '            ok, msg = publish_live_status(run_id=run_id, done=0,\n'
     '                                          total=limit)\n'
     '            print("Live status publish: %s" % msg, flush=True)\n'
     '\n'
     '        def _live_progress(n_done, total, rid):\n'
     '            if args.dry_run:\n'
     '                return\n'
     '            ok, msg = publish_live_status(run_id=rid, done=n_done,\n'
     '                                          total=total)\n'
     '            print("Live status publish: %s" % msg, flush=True)\n'
     '\n'
     '        summary = run_batch(limit=limit, run_id=run_id,\n'
     '                            progress_callback=_live_progress)\n'),
    ("run_pipeline.py",
     '        status["last_run"] = summary\n'
     '        save_status(status)\n',
     '        status["last_run"] = summary\n'
     '        status["progress_done"] = summary.get("n_targets", limit)\n'
     '        status["progress_total"] = limit\n'
     '        save_status(status)\n'),
    # --- docs/app.js ----------------------------------------------------
    ("docs/app.js",
     '    var status = data.status || {};\n'
     '    var cards = document.getElementById("status-cards");\n'
     '    var defs = [\n'
     '      ["Pipeline", status.current_state || "—", ""],\n',
     '    var status = data.status || {};\n'
     '    var cards = document.getElementById("status-cards");\n'
     '    var pipelineValue = status.current_state || "—";\n'
     '    var pipelineSub = "";\n'
     '    if (status.current_state === "running" && status.progress_total) {\n'
     '      pipelineValue += " — " + fmtNum(status.progress_done || 0) + "/" +\n'
     '        fmtNum(status.progress_total) + " stars";\n'
     '      if (status.run_id) pipelineSub = "run " + status.run_id;\n'
     '    }\n'
     '    var defs = [\n'
     '      ["Pipeline", pipelineValue, pipelineSub],\n'),
    # --- README.md ------------------------------------------------------
    ("README.md",
     '4. **Publishes the dashboard**: rewrites `docs/data.json` and copies the\n'
     '   run\'s plots to `docs/plots/<run-id>/`, then commits and pushes\n'
     '   `docs/` plus the run\'s `candidates.json`/`summary.json`. The public\n'
     '   site updates with every run. A failed publish never fails the run —\n'
     '   the commit stays local and the next run retries.\n',
     '4. **Publishes the dashboard**: rewrites `docs/data.json` and copies the\n'
     '   run\'s plots to `docs/plots/<run-id>/`, then commits and pushes\n'
     '   `docs/` plus the run\'s `candidates.json`/`summary.json`. The public\n'
     '   site updates with every run. A failed publish never fails the run —\n'
     '   the commit stays local and the next run retries. Pushes are\n'
     '   rebase-robust: if the remote moved, the runner pulls `--rebase`\n'
     '   and retries (aborting the rebase if it fails), so a change pushed\n'
     '   mid-run never strands the run\'s publish.\n'
     '5. **Keeps the site live during the run**: at run start, and every 25\n'
     '   stars, the runner rewrites `docs/data.json` (current_state\n'
     '   `running`, run id, progress n/N, queue depth) and pushes just that\n'
     '   file, so the dashboard shows the run in progress instead of the\n'
     '   previous snapshot\'s `idle`. While a run is going, the "latest\n'
     '   batch" section keeps showing the last completed run.\n'),
    ("README.md",
     '- `runs/pipeline/status.json` — last run started/finished, stars\n'
     '  searched total, queue depth, runs completed, last error, current\n'
     '  state (`idle` / `running`), last run summary.\n',
     '- `runs/pipeline/status.json` — last run started/finished, stars\n'
     '  searched total, queue depth, runs completed, last error, current\n'
     '  state (`idle` / `running`), run id and progress (`progress_done` /\n'
     '  `progress_total`) while a run is going, last run summary.\n'),
]

def main():
    for rel, old, new in EDITS:
        path = ROOT / rel
        text = path.read_text()
        n = text.count(old)
        if n != 1:
            print("FAIL %s: match count %d" % (rel, n))
            return 1
        path.write_text(text.replace(old, new))
        print("OK %s" % rel)
    for rel in ("planet_hunt/pipeline.py", "run_pipeline.py"):
        src = (ROOT / rel).read_text()
        ast.parse(src)
        print("AST OK %s" % rel)
    print("ALL EDITS APPLIED")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
