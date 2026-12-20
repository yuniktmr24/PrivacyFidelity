import hashlib
import json
from dataclasses import replace

import pytest
from privacyfidelity import receipt_review as review
from privacyfidelity.evaluation.observe import Capture, ReceiptTrace
from privacyfidelity.evaluation.studio import SAMPLE


def capture(number, *extras):
    names = tuple(sorted(("email", *extras)))
    body = json.dumps({n: SAMPLE[n] for n in names}, separators=(",", ":")).encode()
    trace = ReceiptTrace(body, hashlib.sha256(body).hexdigest())
    return Capture(str(number), "synthetic", 0, "test", names, names, 503, None, trace)


@pytest.mark.parametrize(
    "before,after,old,new,expected",
    [
        ((), (), "email_only", "email_only", "no_new_discrepancy"),
        ((), ("member_id",), "email_only", "email_only", "critical_review"),
        (("member_id",), (), "email_only", "email_only", "retested_fix"),
        (("member_id",), ("member_id",), "email_only", "email_only", "existing_discrepancy"),
        ((), ("device_id",), "email_only", "email_only", "new_discrepancy"),
        ((), ("device_id",), "email_only", "optional_device", "policy_review"),
        (("device_id",), ("device_id",), "email_only", "optional_device", "policy_review"),
        ((), ("device_id",), "optional_device", "optional_device", "expanded_collection"),
        (("device_id",), ("member_id",), "email_only", "optional_device", "critical_review"),
    ],
)
def test_route(before, after, old, new, expected):
    runs = capture(1, *before), capture(2, *after), capture(3, *after)
    assert review.compare(old, new, runs) == expected


@pytest.mark.parametrize(
    "bad_repeat",
    [
        capture(2),
        capture(3, "device_id"),
        replace(capture(3), status=200, trace=None),
        replace(capture(3), failure="blocked_request"),
        replace(capture(3), browser="other"),
        replace(capture(3), received=("email", "member_id")),
        replace(capture(3), legacy_fields_only=True),
    ],
)
def test_incomplete_or_inconsistent_is_never_a_fix(bad_repeat):
    runs = capture(1, "member_id"), capture(2), bad_repeat
    assert review.compare("email_only", "email_only", runs) == "inconclusive"


@pytest.mark.parametrize(
    "raw",
    [
        b'{"notice":"email_only","fields":["email","email"]}',
        b'{"notice":"email_only","fields":["member_id"]}',
        b'{"notice":"email_only","fields":["email","unknown"]}',
        b'{"notice":"unknown","fields":["email"]}',
        b'{"notice":"email_only","fields":[],"fields":["email"]}',
        b'{"notice":"email_only","fields":["email"],"extra":1}',
    ],
)
def test_reject_unknown_scope(raw):
    with pytest.raises(ValueError):
        review.parse_config(raw)


def test_report_is_minimized_and_cross_scores(monkeypatch, tmp_path, capsys):
    variants = iter(
        [
            review.Variant("email_only", ("email",)),
            review.Variant("optional_device", ("email", "device_id")),
        ]
    )
    captures = iter([capture(1), capture(2, "device_id"), capture(3, "device_id")])
    monkeypatch.setattr(review, "git", lambda *args: b"" if args[0] == "diff" else b"a" * 40)
    monkeypatch.setattr(review, "variant_at", lambda sha: next(variants))
    monkeypatch.setattr(review, "measure", lambda config: next(captures))
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    review.main("b" * 40)
    summary = (tmp_path / "summary").read_text()
    assert "| Candidate | 503 | device_id, email | Extra field | Fits |" in summary
    assert "Permitted only by the proposed change" in summary
    assert "Article 5(1)(c)" in summary and "HIPAA" not in summary
    assert (tmp_path / "out").read_text() == "route=policy_review\nneeds_review=true\n"
    printed = capsys.readouterr().out
    assert summary in printed and "::warning" in printed
    assert all(value not in printed for value in SAMPLE.values())


def test_no_candidate_command_or_value_echo(monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    review.main("invalid\n::error::CANARY")
    text = capsys.readouterr().out
    assert "inconclusive" in text and "CANARY" not in text
