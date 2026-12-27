"""Used by action.yml. Checks the log, writes a report and, if asked, comments on the pull request."""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

import article14_scanner as scanner

MARK = "<!-- approval-log-check -->"


def clean(value) -> str:
    """Stop text from the log breaking the table or notifying people."""
    text = " ".join(str(value).split())[:120]
    for old, new in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ("|", "&#124;"), ("`", "&#96;"),
                     ("[", "&#91;"), ("]", "&#93;"), ("@", "&#64;")):
        text = text.replace(old, new)
    return text


def build_report(records, min_ms):
    total, rows = 0, []
    for idx, rec in enumerate(records, 1):
        issues = scanner.check_record(idx, rec, min_ms)
        total += len(issues)
        rows.append(f"| {clean(scanner.task_name(idx, rec))} | {'<br>'.join(clean(i) for i in issues) or 'No issues'} |")
    shown = rows[:200]
    lines = [MARK, "### Approval log check", "", f"Records checked: {len(records)}. Issues found: {total}.", "",
             "| Record | Result |", "| --- | --- |", *shown, ""]
    if len(rows) > len(shown):
        lines += [f"Only the first {len(shown)} records are listed.", ""]
    lines.append("These are house rules. This result does not show whether you follow any law.")
    return total, "\n".join(lines)


def append(env_name, text):
    path = os.environ.get(env_name)
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def comment(body):
    event_path, token, repo = (os.environ.get(k) for k in ("GITHUB_EVENT_PATH", "GITHUB_TOKEN", "GITHUB_REPOSITORY"))
    if not (event_path and token and repo and Path(event_path).is_file()):
        return
    number = json.loads(Path(event_path).read_text(encoding="utf-8")).get("pull_request", {}).get("number")
    if not number:
        return
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               "Content-Type": "application/json", "User-Agent": "approval-log-check"}
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com") + f"/repos/{repo}/issues"

    def call(url, method="GET", data=None):
        req = urllib.request.Request(url, headers=headers, method=method,
                                     data=json.dumps(data).encode() if data else None)
        with urllib.request.urlopen(req, timeout=20) as res:
            return json.loads(res.read().decode("utf-8"))

    try:
        existing = call(f"{api}/{number}/comments?per_page=100")
        found = next((c["id"] for c in existing if MARK in (c.get("body") or "")), None)
        if found:
            call(f"{api}/comments/{found}", "PATCH", {"body": body})
        else:
            call(f"{api}/{number}/comments", "POST", {"body": body})
    except (urllib.error.URLError, TimeoutError) as err:
        print(f"Could not comment on the pull request ({err}). The report is in the job summary.")


def main() -> int:
    yes = lambda name, default: os.environ.get(name, default).strip().lower() == "true"  # noqa: E731
    try:
        min_ms = int(os.environ.get("INPUT_MIN_REVIEW_MS") or scanner.DEFAULT_MIN_REVIEW_MS)
        records = scanner.load_records(os.environ.get("INPUT_TRACE_FILE", ""))
    except (scanner.LogError, ValueError) as err:
        print(f"::error::Nothing was checked. {' '.join(str(err).split())}")
        append("GITHUB_OUTPUT", "result=error")
        return 2
    total, report = build_report(records, min_ms)
    print(report)
    append("GITHUB_STEP_SUMMARY", report)
    append("GITHUB_OUTPUT", f"issues-count={total}\nresult={'issues' if total else 'no-issues'}")
    if yes("INPUT_POST_COMMENT", "false"):
        comment(report)
    return 1 if total and yes("INPUT_FAIL_ON_ISSUES", "true") else 0


if __name__ == "__main__":
    sys.exit(main())
