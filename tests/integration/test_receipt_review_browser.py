import pytest
from privacyfidelity.receipt_review import Variant, compare, measure


@pytest.mark.browser
def test_larkspur_real_browser_and_receiver():
    safe = Variant("email_only", ("email",))
    faulty = Variant("email_only", ("email", "member_id"))
    a, b, c, d, e = (measure(app) for app in (safe, faulty, faulty, safe, safe))
    for run in (a, b, c, d, e):
        assert run.receipt_verified and run.status == 503 and run.failure is None
    assert compare(safe.notice, faulty.notice, (a, b, c)) == "critical_review"
    assert compare(faulty.notice, safe.notice, (c, d, e)) == "retested_fix"
    assert b.received == ("email", "member_id")
    assert e.received == ("email",)


@pytest.mark.browser
def test_larkspur_changed_notice():
    original = measure(Variant("email_only", ("email",)))
    revised = Variant("optional_device", ("email", "device_id"))
    runs = original, measure(revised), measure(revised)
    assert compare("email_only", revised.notice, runs) == "policy_review"
