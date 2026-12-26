"""Tests for the append-only hash-chained ledger.

Each test exercises the ledger through the public API only —
no direct file poking. Tamper cases build a valid file then edit it
to prove tamper detection.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from receipt_chain import (
    append_event,
    verify_ledger,
    read_entries,
    canonical_bytes,
    content_sha256,
    is_sha256_hex,
    validate_event,
    EventError,
    LedgerError,
)


def _event(idx: int, **extra) -> dict:
    base = {
        "event_id": f"evt-{idx}",
        "observed_at_utc": f"2026-08-17T12:{idx:02d}:00Z",
    }
    base.update(extra)
    return base


def test_canonical_bytes_is_deterministic_across_key_order() -> None:
    a = {"beta": 2, "alpha": 1}
    b = {"alpha": 1, "beta": 2}
    assert canonical_bytes(a) == canonical_bytes(b)


def test_content_sha256_matches_manual() -> None:
    import hashlib
    d = {"a": 1, "b": [1, 2]}
    expected = hashlib.sha256(b'{"a":1,"b":[1,2]}').hexdigest()
    assert content_sha256(d) == expected


def test_is_sha256_hex_rejects_uppercase_and_wrong_length() -> None:
    assert is_sha256_hex("a" * 64) is True
    assert is_sha256_hex("A" * 64) is False
    assert is_sha256_hex("a" * 63) is False
    assert is_sha256_hex(123) is False


def test_validate_event_stamps_receipt() -> None:
    ev = _event(1)
    validated = validate_event(ev)
    assert is_sha256_hex(validated["receipt_sha256"])


def test_validate_event_rejects_bad_claimed_receipt() -> None:
    ev = _event(1, receipt_sha256="0" * 64)
    with pytest.raises(EventError, match="receipt mismatch"):
        validate_event(ev)


def test_validate_event_enforces_required() -> None:
    ev = _event(1)
    with pytest.raises(EventError, match="missing required field: amount"):
        validate_event(ev, required=["amount"])
    validated = validate_event(_event(1, amount=100), required=["amount"])
    assert validated["amount"] == 100


def test_validate_event_enforces_hex_on_sha256_suffix() -> None:
    ev = _event(1, source_sha256="not-hex")
    with pytest.raises(EventError, match="source_sha256"):
        validate_event(ev)


def test_append_verify_two_events(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    e1 = append_event(p, _event(1, amount=10))
    e2 = append_event(p, _event(2, amount=20))
    assert e1["sequence"] == 0
    assert e2["sequence"] == 1
    assert e2["previous_entry_sha256"] == e1["entry_sha256"]
    result = verify_ledger(p)
    assert result["chain_valid"] is True
    assert result["entry_count"] == 2
    assert result["head_entry_sha256"] == e2["entry_sha256"]


def test_append_is_idempotent_on_same_receipt(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    e1 = append_event(p, _event(1))
    e1_again = append_event(p, _event(1))
    assert e1 == e1_again
    entries = read_entries(p)
    assert len(entries) == 1


def test_append_rejects_event_id_reuse_with_different_receipt(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1, amount=10))
    with pytest.raises(LedgerError, match="event_id reuse"):
        append_event(p, _event(1, amount=999))


def test_verify_detects_tampered_entry_hash(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    append_event(p, _event(2))
    # Corrupt entry_sha256 of the first line
    lines = p.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["entry_sha256"] = "0" * 64
    lines[0] = json.dumps(first, sort_keys=True, separators=(",", ":"))
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(LedgerError, match="entry hash mismatch"):
        verify_ledger(p)


def test_verify_detects_chain_break(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    append_event(p, _event(2))
    lines = p.read_text(encoding="utf-8").splitlines()
    # Corrupt previous_entry_sha256 of the second line
    second = json.loads(lines[1])
    second["previous_entry_sha256"] = "1" * 64
    # Recompute its own entry_sha256 so tamper-of-entry-hash test doesn't fire first
    body = {k: v for k, v in second.items() if k != "entry_sha256"}
    second["entry_sha256"] = content_sha256(body)
    lines[1] = json.dumps(second, sort_keys=True, separators=(",", ":"))
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(LedgerError, match="chain break"):
        verify_ledger(p)


def test_verify_detects_sequence_gap(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    append_event(p, _event(2))
    lines = p.read_text(encoding="utf-8").splitlines()
    second = json.loads(lines[1])
    second["sequence"] = 5
    body = {k: v for k, v in second.items() if k != "entry_sha256"}
    second["entry_sha256"] = content_sha256(body)
    lines[1] = json.dumps(second, sort_keys=True, separators=(",", ":"))
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(LedgerError, match="sequence mismatch"):
        verify_ledger(p)


def test_tag_scopes_the_ledger(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1), tag="deployments")
    with pytest.raises(EventError, match="ledger_tag"):
        # Event whose tag conflicts with the ledger's tag
        append_event(p, _event(2, ledger_tag="settlements"), tag="deployments")
    r = verify_ledger(p, tag="deployments")
    assert r["tag"] == "deployments"


def test_verify_fails_when_ledger_tag_wrong(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1), tag="tag-a")
    with pytest.raises(LedgerError, match="ledger_tag mismatch"):
        verify_ledger(p, tag="tag-b")


def test_read_entries_ignores_blank_lines(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    # Inject blank lines around content
    raw = p.read_text(encoding="utf-8")
    p.write_text("\n\n" + raw + "\n\n", encoding="utf-8")
    entries = read_entries(p)
    assert len(entries) == 1


def test_read_entries_reports_line_on_bad_json(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    with p.open("a", encoding="utf-8") as f:
        f.write("this is not json\n")
    with pytest.raises(LedgerError, match="line 2"):
        read_entries(p)


def test_verify_empty_ledger_is_valid(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    r = verify_ledger(p)
    assert r["entry_count"] == 0
    assert r["chain_valid"] is True
    assert r["head_entry_sha256"] is None


def test_summary_receipt_is_stable(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1), tag="x")
    r1 = verify_ledger(p, tag="x")
    r2 = verify_ledger(p, tag="x")
    assert r1["receipt_sha256"] == r2["receipt_sha256"]
