# -*- coding: utf-8 -*-
"""A run that fails must leave its own error behind.

The job log is not readable until the run finishes, and by then nobody is
watching. This writes the verbatim output of the gates that can fail into
data/last_failure.json, so the next check reads the error from the repo
instead of guessing.
"""
import datetime
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATES = [
    ("redirect", ["python", "scripts/redirect_check.py"]),
    ("titles", ["python", "scripts/title_backlog.py", "--check"]),
    ("assets", ["python", "scripts/asset_check.py"]),
]


def main():
    gates = {}
    for name, cmd in GATES:
        try:
            # Recording a failure must be quick: the long retries belong to the
            # real check, not to this re-run.
            env = dict(os.environ, ASSET_RETRY_SECONDS="10")
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                               timeout=180, env=env)
            gates[name] = {"exit": r.returncode,
                           "stdout": (r.stdout or "")[-4000:],
                           "stderr": (r.stderr or "")[-2000:]}
        except Exception as e:
            gates[name] = {"exit": -1, "stdout": "", "stderr": repr(e)[:500]}
    rec = {
        "run": os.environ.get("GITHUB_RUN_NUMBER", "?"),
        "sha": os.environ.get("GITHUB_SHA", "?"),
        "at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "job": os.environ.get("GITHUB_JOB", "?"),
        "run_url": "%s/%s/actions/runs/%s" % (
            os.environ.get("GITHUB_SERVER_URL", "https://github.com"),
            os.environ.get("GITHUB_REPOSITORY", "NxEG/qannas-books"),
            os.environ.get("GITHUB_RUN_ID", "")),
        "gates": gates,
    }
    p = os.path.join(ROOT, "data", "last_failure.json")
    json.dump(rec, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", p)


if __name__ == "__main__":
    main()
