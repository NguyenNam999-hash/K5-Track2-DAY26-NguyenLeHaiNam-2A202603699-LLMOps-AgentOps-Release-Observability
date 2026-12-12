"""Test riêng cho decide_and_record (CP4): audit trail và override."""

import json

import pytest

from lab.release import AUDIT_FIELDS, decide_and_record


class FakeRegistry:
    def __init__(self):
        self.labels = {"production": 1}
        self.versions = {1: {"version": 1, "digest": "sha256:aaaa"}}

    def register(self, bundle, commit_message=""):
        for e in self.versions.values():
            if e["digest"] == bundle.digest:
                return e
        v = max(self.versions) + 1
        self.versions[v] = {"version": v, "digest": bundle.digest}
        return self.versions[v]

    def set_label(self, version, label="production", reason=""):
        self.labels[label] = version
        return self.versions[version]

    def by_label(self, label="production"):
        return self.versions[self.labels[label]]


class FakeBundle:
    digest = "sha256:bbbb"
    data = {}
    path = None


def run(tmp_path, policy, decision, override=None):
    reg = FakeRegistry()
    rec = decide_and_record(
        release_id="rel-test", gate_result={"decision": decision}, candidate=FakeBundle(),
        baseline_entry=reg.by_label(), registry=reg, audit_path=tmp_path / "audit.jsonl",
        policy=policy, dataset_version="ds-x", evidence={"gate": "submission/reports/g.json"},
        actor="tester", override=override,
    )
    return reg, rec, tmp_path / "audit.jsonl"


def test_audit_record_has_all_fields_and_one_line(tmp_path, policy):
    _, rec, audit = run(tmp_path, policy, "PASS")
    assert set(AUDIT_FIELDS) <= set(rec)
    assert rec["release_id"] == "rel-test"
    assert rec["stage"] == "production"
    assert rec["production_version_after"] == 2
    lines = audit.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 and json.loads(lines[0]) == rec


def test_inconclusive_pauses_without_moving_label(tmp_path, policy):
    reg, rec, _ = run(tmp_path, policy, "INCONCLUSIVE")
    assert rec["action"] == "paused" and reg.labels["production"] == 1


def test_candidate_registered_even_when_blocked(tmp_path, policy):
    reg, rec, _ = run(tmp_path, policy, "FAIL")
    assert rec["action"] == "blocked"
    assert any(e["digest"] == FakeBundle.digest for e in reg.versions.values())


def test_valid_override_promotes_with_reason_and_ticket(tmp_path, policy):
    override = {"name": "emergency-promotion-v1", "reason": "sự cố P1", "ticket": "INC-42"}
    reg, rec, _ = run(tmp_path, policy, "FAIL", override=override)
    assert rec["action"] == "override-promoted" and reg.labels["production"] == 2
    assert rec["override"] == override


@pytest.mark.parametrize("override", [
    {"name": "unknown-route", "reason": "gấp", "ticket": "INC-1"},
    {"name": "emergency-promotion-v1", "reason": "", "ticket": "INC-1"},
    {"name": "emergency-promotion-v1", "reason": "gấp", "ticket": "   "},
])
def test_invalid_override_raises_before_any_write(tmp_path, policy, override):
    with pytest.raises(ValueError):
        run(tmp_path, policy, "FAIL", override=override)
    assert not (tmp_path / "audit.jsonl").exists()


def test_pass_with_override_still_counts_as_promoted(tmp_path, policy):
    override = {"name": "emergency-promotion-v1", "reason": "gấp", "ticket": "INC-1"}
    _, rec, _ = run(tmp_path, policy, "PASS", override=override)
    assert rec["action"] == "promoted" and rec["override"] == override
