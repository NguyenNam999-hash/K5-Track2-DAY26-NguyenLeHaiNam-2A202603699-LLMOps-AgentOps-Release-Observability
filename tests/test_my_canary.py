"""Test riêng cho sticky canary router (B1)."""

from lab.canary import StickyRouter


def test_session_keeps_cohort_when_percent_rises():
    r = StickyRouter()
    r.set_percent(5)
    session = next(s for s in (f"s{i}" for i in range(1000)) if r.bucket(s) >= 5)
    assert r.assign(session) == "stable"
    r.set_percent(50)
    assert r.assign(session) == "stable"
    assert r.assignments[session] == "stable"


def test_new_sessions_follow_current_percent():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("new") == "canary"
    r.set_percent(0)
    assert r.assign("later") == "stable"


def test_abort_drains_canary_sessions_sorted_and_stops_new_canary():
    r = StickyRouter()
    r.set_percent(100)
    for sid in ("b", "a", "c"):
        r.assign(sid)
    assert r.abort() == ["a", "b", "c"]
    assert r.aborted and r.canary_percent == 0
    assert r.assign("brand-new") == "stable"


def test_abort_keeps_existing_canary_assignment():
    r = StickyRouter()
    r.set_percent(100)
    r.assign("open-ticket")
    r.abort()
    assert r.assign("open-ticket") == "canary"


def test_end_session_frees_assignment():
    r = StickyRouter()
    r.set_percent(100)
    r.assign("s1")
    r.end_session("s1")
    assert "s1" not in r.assignments
    r.set_percent(0)
    assert r.assign("s1") == "stable"


def test_invalid_percent_rejected():
    r = StickyRouter()
    for bad in (-1, 101):
        try:
            r.set_percent(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
