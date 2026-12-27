import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import article14_scanner as s  # noqa: E402

GOOD = dict(s.SAMPLE_RECORDS[1])


def test_good_record_has_no_issues():
    assert s.check_record(1, GOOD) == []


def test_old_hash_field_name_still_works():
    old = {k: v for k, v in GOOD.items() if k != "record_hash"}
    old["curr_merkle_hash"] = GOOD["record_hash"]
    assert s.check_record(1, old) == []


@pytest.mark.parametrize("change, word", [
    ({"subject_hash": "ann@example.com"}, "Subject ID"),
    ({"subject_hash": GOOD["subject_hash"] + "\n"}, "Subject ID"),
    ({"record_hash": "sha256:" + "f" * 64}, "placeholder"),
    ({"record_hash": None}, "Record hash"),
    ({"operator_dwell_ms": 2499}, "below your minimum"),
    ({"operator_dwell_ms": "abc"}, "Review time"),
    ({"operator_dwell_ms": None}, "Review time"),
    ({"operator_dwell_ms": float("nan")}, "Review time"),
    ({"operator_dwell_ms": True}, "Review time"),
])
def test_each_problem_is_found_once(change, word):
    issues = s.check_record(1, {**GOOD, **change})
    assert len(issues) == 1 and word in issues[0]


def test_personal_information_is_never_printed(capsys):
    s.main(["--sample"])
    assert "someone@" not in capsys.readouterr().out


def test_minimum_can_be_changed():
    assert s.check_record(1, GOOD, min_review_ms=5000)
    assert not s.check_record(1, {**GOOD, "operator_dwell_ms": 10}, min_review_ms=5)


def test_low_risk_automatic_decision_needs_no_review_time():
    rec = {**GOOD, "oversight_mode": "AUTO", "risk_score": 0.1, "operator_dwell_ms": None}
    assert s.check_record(1, rec) == []


@pytest.mark.parametrize("text", ["", "{", "[]"])
def test_unreadable_or_empty_log_is_an_error_not_a_pass(tmp_path, text):
    p = tmp_path / "log.json"
    p.write_text(text)
    assert s.main([str(p)]) == 2


def test_missing_file_is_an_error_and_never_uses_sample_data(tmp_path, capsys):
    assert s.main([str(tmp_path / "none.json")]) == 2
    assert "SAMPLE" not in capsys.readouterr().out


def test_exit_codes(tmp_path):
    p = tmp_path / "log.json"
    p.write_text(json.dumps([GOOD]))
    assert s.main([str(p)]) == 0
    p.write_text(json.dumps([GOOD, "text"]))
    assert s.main([str(p)]) == 1
