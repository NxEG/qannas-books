# -*- coding: utf-8 -*-
"""A run that fails must leave its own error behind - the real one.

The old version re-ran three gates and wrote their output. All three passed,
so data/last_failure.json said "gates: exit 0" for a run that had failed at a
different step: a failure record with no failure in it is worse than none,
because it makes you think you know the cause.

This asks the Actions API which step actually failed and keeps that step's own
log tail. When the API cannot be reached it says so in the record instead of
writing a clean-looking one.
"""
import datetime
import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"


class _NoAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """Job logs redirect to a signed storage URL that rejects our token.

    The Authorization header is meant for api.github.com only; sending it on to
    the redirect target makes the download fail with 401, which is how the
    first version of this script recorded an empty log for a real failure.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            new.headers.pop("Authorization", None)
            new.unredirected_hdrs.pop("Authorization", None)
        return new


def _get(url, token, raw=False):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json" if not raw else "*/*",
        "User-Agent": "qannas-books-failure-recorder",
    })
    opener = urllib.request.build_opener(_NoAuthOnRedirect)
    with opener.open(req, timeout=30) as r:
        data = r.read()
    return data.decode("utf-8", "replace") if raw else json.loads(data.decode("utf-8"))


def failed_step(token, repo, run_id):
    """The name and number of the step whose conclusion is failure."""
    jobs = _get("%s/repos/%s/actions/runs/%s/jobs" % (API, repo, run_id), token).get("jobs") or []
    for job in jobs:
        if job.get("conclusion") != "failure":
            continue
        for st in job.get("steps") or []:
            if st.get("conclusion") == "failure":
                return {"job": job.get("name"), "job_id": job.get("id"),
                        "step": st.get("name"), "number": st.get("number"),
                        "started_at": st.get("started_at"),
                        "completed_at": st.get("completed_at")}
    return None


def step_command(step_name, workflow=".github/workflows/daily.yml"):
    """The command a named step runs, read from the workflow file itself."""
    path = os.path.join(ROOT, workflow)
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        return None
    for i, ln in enumerate(lines):
        if ln.strip() == "- name: " + step_name:
            for j in range(i + 1, min(i + 12, len(lines))):
                m = ln2 = lines[j].strip()
                if ln2.startswith("run:"):
                    cmd = ln2[4:].strip()
                    if cmd in ("|", ">", ""):
                        for k in range(j + 1, min(j + 6, len(lines))):
                            nxt = lines[k].strip()
                            if nxt and not nxt.startswith("#"):
                                return nxt
                        return None
                    return cmd
    return None


def step_log(token, job_id, step_name, tail=4000):
    """The log of the failing job, cut down to the failing step."""
    text = _get("%s/repos/%s/actions/jobs/%s/logs" % (API, os.environ.get("GITHUB_REPOSITORY", "NxEG/qannas-books"), job_id),
                token, raw=True)
    lines = text.splitlines()
    # The job log carries a timestamp on every line; drop it for readability.
    clean = []
    for ln in lines:
        parts = ln.split(" ", 1)
        clean.append(parts[1] if len(parts) == 2 and parts[0][:2] == "20" else ln)
    # The step's own group header is written from its command, not its name
    # ("##[group]Run python scripts/similarity_check.py" for the step "Hold
    # duplicate page text"), so the command is looked up in the workflow file
    # and used to find the right slice of the job log.
    cmd = step_command(step_name or "")
    if cmd:
        marker = "##[group]Run " + cmd
        starts = [i for i, ln in enumerate(clean) if ln.startswith(marker)]
        if starts:
            i = starts[-1]
            rest = [j for j in range(i + 1, len(clean)) if clean[j].startswith("##[group]Run ")]
            end = rest[0] if rest else len(clean)
            return "\n".join(clean[i:end])[-tail:]
    err = [i for i, ln in enumerate(clean) if ln.startswith("##[error]")]
    if err:
        i = err[0]
        return "\n".join(clean[max(0, i - 2500):i + 3])[-tail:]
    return "\n".join(clean)[-tail:]


def main():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    repo = os.environ.get("GITHUB_REPOSITORY", "NxEG/qannas-books")
    # Actions reserves the GITHUB_* names: a workflow cannot pass them in, and
    # the recorder read its own run id and wrote "run 1, no failed step". The
    # post-run workflow passes TARGET_* instead.
    run_id = os.environ.get("TARGET_RUN_ID") or os.environ.get("GITHUB_RUN_ID", "")
    rec = {
        "run": os.environ.get("TARGET_RUN_NUMBER") or os.environ.get("GITHUB_RUN_NUMBER", "?"),
        "sha": os.environ.get("GITHUB_SHA", "?"),
        "at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "job": os.environ.get("GITHUB_JOB", "?"),
        "run_url": "%s/%s/actions/runs/%s" % (
            os.environ.get("GITHUB_SERVER_URL", "https://github.com"), repo, run_id),
    }
    if not (token and run_id):
        rec["error"] = ("the failing step is not recorded: no token or run id in the "
                        "environment, so the Actions API could not be asked")
    else:
        try:
            st = failed_step(token, repo, run_id)
            if not st:
                rec["error"] = "the Actions API listed no failed step for this run"
            else:
                rec["failed_step"] = st
                try:
                    rec["log_tail"] = step_log(token, st["job_id"], st.get("step"))
                except Exception as e:  # noqa: BLE001
                    rec["log_tail_error"] = repr(e)[:300]
        except Exception as e:  # noqa: BLE001
            rec["error"] = "could not read the failing step: %r" % (e,)
    p = os.path.join(ROOT, "data", "last_failure.json")
    json.dump(rec, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", p, "|", rec.get("failed_step", {}).get("step") or rec.get("error"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
