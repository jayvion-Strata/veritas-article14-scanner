#!/usr/bin/env python3
"""
Approval log checker.

Reads a JSON log of AI decisions that a person had to approve, and points out
records that need a closer look. It checks three house rules:

1. The subject ID looks like a SHA-256 value, not a name or email address.
2. The person spent at least a minimum time on the approval (you choose it).
3. The record carries a SHA-256 value that is not an obvious placeholder.

It does not decide whether a system follows the EU AI Act, GDPR or any other law.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SHA256_REGEX = re.compile(r"sha256:[a-f0-9]{64}")
DEFAULT_MIN_REVIEW_MS = 2500

SAMPLE_RECORDS = [
    {"task_id": "SAMPLE-1", "oversight_mode": "HITL", "subject_hash": "someone@example.com",
     "risk_score": 0.89, "operator_dwell_ms": 420, "record_hash": None},
    {"task_id": "SAMPLE-2", "oversight_mode": "HITL",
     "subject_hash": "sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
     "risk_score": 0.94, "operator_dwell_ms": 3120,
     "record_hash": "sha256:60303ae22b998861bce3b28f33eec1be758a213c86c93c076dbe9f558c11c752"},
]


class LogError(Exception):
    """The log could not be read, so nothing was checked."""


def load_records(path) -> list:
    path = Path(path)
    if not path.is_file():
        raise LogError(f"File not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
        raise LogError(f"Could not read {path} as JSON: {err}") from err
    records = data if isinstance(data, list) else [data]
    if not records:
        raise LogError(f"{path} has no records, so nothing was checked")
    return records


def _number(value):
    """Return a float, or None if the value is missing or is not a real number."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if abs(number) < float("inf") else None


def _hash_problem(value):
    if not isinstance(value, str) or not SHA256_REGEX.fullmatch(value):
        return "missing or not a SHA-256 value"
    if len(set(value[7:])) < 6:
        return "looks like a made-up placeholder"
    return None


def task_name(idx: int, rec) -> str:
    return str(rec.get("task_id") or f"record {idx}") if isinstance(rec, dict) else f"record {idx}"


def check_record(idx: int, rec, min_review_ms: int = DEFAULT_MIN_REVIEW_MS) -> list:
    """Return a list of plain-English issues. The ID itself is never printed."""
    if not isinstance(rec, dict):
        return ["This entry is not a record"]
    issues = []
    problem = _hash_problem(rec.get("subject_hash"))
    if problem:
        issues.append(f"Subject ID: {problem}. It may contain personal information")
    risk = _number(rec.get("risk_score"))
    needs_person = str(rec.get("oversight_mode", "HITL")).upper() == "HITL" or risk is None or risk >= 0.75
    if needs_person:
        dwell = _number(rec.get("operator_dwell_ms"))
        if dwell is None or dwell < 0:
            issues.append("Review time: missing or not a valid number")
        elif dwell < min_review_ms:
            issues.append(f"Review time: {dwell:.0f} ms, below your minimum of {min_review_ms} ms")
    problem = _hash_problem(rec.get("record_hash") or rec.get("curr_merkle_hash"))
    if problem:
        issues.append(f"Record hash: {problem}")
    return issues


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check a JSON log of human approvals against your own house rules.")
    parser.add_argument("log", nargs="?", help="path to your JSON log")
    parser.add_argument("--sample", action="store_true", help="use built-in made-up records")
    parser.add_argument("--min-review-ms", type=int, default=DEFAULT_MIN_REVIEW_MS,
                        help=f"your minimum review time (default {DEFAULT_MIN_REVIEW_MS})")
    args = parser.parse_args(argv)
    if bool(args.log) == args.sample:
        parser.error("give a log file, or use --sample")
    try:
        records = SAMPLE_RECORDS if args.sample else load_records(args.log)
    except LogError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2

    if args.sample:
        print("Using made-up sample records.\n")
    total = 0
    for idx, rec in enumerate(records, 1):
        for issue in check_record(idx, rec, args.min_review_ms):
            total += 1
            print(f"[CHECK] {task_name(idx, rec)}: {issue}")
    print(f"\nRecords checked: {len(records)}. Issues found: {total}.")
    print("These are house rules. This result does not show whether you follow any law.")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
