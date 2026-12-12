"""Test riêng cho eval gate (CP3), tập trung vào các trường hợp biên."""

from lab.gate import QUALITY_CHECKS, decide


def test_insufficient_evidence_wins_over_failing_check(policy, metrics):
    g = decide(metrics(), metrics(n=5, tool_error_rate=0.9), policy)
    assert g["decision"] == "INCONCLUSIVE"
    assert g["checks"] == []
    assert any("n" in r for r in g["reasons"])


def test_missing_required_metric_is_inconclusive(policy, metrics):
    candidate = metrics()
    del candidate["p95_latency_ms"]
    g = decide(metrics(), candidate, policy)
    assert g["decision"] == "INCONCLUSIVE"
    assert any("p95_latency_ms" in r for r in g["reasons"])


def test_low_judge_coverage_is_inconclusive(policy, metrics):
    g = decide(metrics(judge_coverage=0.5), metrics(), policy)
    assert g["decision"] == "INCONCLUSIVE"


def test_zero_baseline_cost_is_inconclusive(policy, metrics):
    g = decide(metrics(cost_per_item_usd=0.0), metrics(), policy)
    assert g["decision"] == "INCONCLUSIVE"


def test_score_drop_below_absolute_threshold_still_fails(policy, metrics):
    g = decide(metrics(score=0.90), metrics(score=0.86), policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"]] == list(QUALITY_CHECKS)
    assert any("score_drop" in r for r in g["reasons"])


def test_all_five_checks_reported_even_with_several_failures(policy, metrics):
    g = decide(metrics(), metrics(tool_error_rate=0.5, cost_per_item_usd=0.001), policy)
    assert g["decision"] == "FAIL"
    assert len(g["checks"]) == 5
    assert sum(not c["ok"] for c in g["checks"]) >= 2


def test_threshold_equality_passes(policy, metrics):
    base = metrics(score=0.8, p95_latency_ms=1000.0, cost_per_item_usd=0.0001)
    cand = metrics(score=0.78, p95_latency_ms=1300.0, cost_per_item_usd=0.0002)
    assert decide(base, cand, policy)["decision"] == "PASS"
