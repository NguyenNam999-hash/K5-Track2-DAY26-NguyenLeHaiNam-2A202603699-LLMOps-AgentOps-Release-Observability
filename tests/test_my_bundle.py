"""Test riêng cho digest bundle (CP2)."""

import copy

from lab.bundle import PINNED_FIELDS, compute_digest

BUNDLE = {
    "name": "x",
    "model": "logix-mini",
    "params": {"temperature": 0.2, "max_tokens": 256},
    "prompt": "Trả về JSON",
    "tools": [{"name": "lookup_order", "parameters": {"order_id": "string"}}],
}


def test_digest_is_key_order_independent():
    reordered = {"tools": copy.deepcopy(BUNDLE["tools"]), "prompt": BUNDLE["prompt"],
                 "model": BUNDLE["model"], "params": {"max_tokens": 256, "temperature": 0.2}}
    assert compute_digest(reordered) == compute_digest(BUNDLE)


def test_digest_detects_nested_pinned_change():
    changed = copy.deepcopy(BUNDLE)
    changed["tools"][0]["parameters"]["order_id"] = "string, optional"
    assert compute_digest(changed) != compute_digest(BUNDLE)


def test_digest_covers_every_pinned_field():
    base = compute_digest(BUNDLE)
    for field in PINNED_FIELDS:
        changed = copy.deepcopy(BUNDLE)
        changed[field] = f"{changed[field]}-khác"
        assert compute_digest(changed) != base, field
