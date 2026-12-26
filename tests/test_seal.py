"""Tests for the seal primitive."""

from __future__ import annotations

import pytest
from pathlib import Path

from receipt_chain import (
    append_event,
    seal_ledger,
    list_seals,
    latest_seal,
    verify_seal_reference,
    verify_ledger,
    LedgerError,
)


def _event(idx: int, **extra) -> dict:
    base = {
        "event_id": f"evt-{idx}",
        "observed_at_utc": f"2026-08-17T14:{idx:02d}:00Z",
    }
    base.update(extra)
    return base


def test_seal_empty_ledger_records_null_head(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    seal = seal_ledger(p)
    ev = seal["event"]
    assert ev["kind"] == "seal"
    assert ev["sealed_head_sha256"] is None
    assert ev["sealed_at_sequence"] is None
    # Also verifies as a normal chain
    r = verify_ledger(p)
    assert r["chain_valid"] is True
    assert r["entry_count"] == 1


def test_seal_after_events_captures_head(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    e1 = append_event(p, _event(1))
    e2 = append_event(p, _event(2))
    seal = seal_ledger(p)
    ev = seal["event"]
    assert ev["sealed_head_sha256"] == e2["entry_sha256"]
    assert ev["sealed_at_sequence"] == e2["sequence"]
    # Ledger is still verifiable end-to-end
    r = verify_ledger(p)
    assert r["chain_valid"] is True
    assert r["entry_count"] == 3


def test_seal_with_external_anchor_persists_it(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    anchor = {"kind": "ots", "bytes_hex": "deadbeef", "calendar": "alice.btc.calendar.eternitywall.com"}
    seal = seal_ledger(p, external_anchor=anchor)
    assert seal["event"]["external_anchor"] == anchor


def test_list_seals_returns_only_seal_events(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    seal_ledger(p, external_anchor={"tag": "a"})
    append_event(p, _event(2))
    seal_ledger(p, external_anchor={"tag": "b"})
    append_event(p, _event(3))

    seals = list_seals(p)
    assert len(seals) == 2
    assert seals[0]["external_anchor"] == {"tag": "a"}
    assert seals[1]["external_anchor"] == {"tag": "b"}
    # Sealed head hashes differ (chain moved between seals)
    assert seals[0]["sealed_head_sha256"] != seals[1]["sealed_head_sha256"]


def test_latest_seal_returns_most_recent(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    assert latest_seal(p) is None
    seal_ledger(p, external_anchor={"n": 1})
    append_event(p, _event(1))
    seal_ledger(p, external_anchor={"n": 2})
    latest = latest_seal(p)
    assert latest["external_anchor"] == {"n": 2}


def test_seal_refuses_broken_chain(tmp_path: Path) -> None:
    """If the chain is broken, sealing must NOT succeed — that would launder
    a broken chain into an anchored one."""
    import json
    from receipt_chain.core import content_sha256
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    append_event(p, _event(2))
    # Corrupt: swap the previous-hash of entry #1 to garbage
    lines = p.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[1])
    entry["previous_entry_sha256"] = "0" * 64
    body = {k: v for k, v in entry.items() if k != "entry_sha256"}
    entry["entry_sha256"] = content_sha256(body)
    lines[1] = json.dumps(entry, sort_keys=True, separators=(",", ":"))
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(LedgerError, match="chain break"):
        seal_ledger(p)


def test_verify_seal_reference_hits(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    e1 = append_event(p, _event(1))
    append_event(p, _event(2))
    result = verify_seal_reference(p, e1["entry_sha256"])
    assert result["chain_valid"] is True
    assert result["found_at_sequence"] == 0


def test_verify_seal_reference_misses(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    with pytest.raises(LedgerError, match="not found"):
        verify_seal_reference(p, "0" * 64)


def test_seal_verifies_under_tag_scoping(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1), tag="deploys")
    seal = seal_ledger(p, tag="deploys")
    assert seal["event"]["ledger_tag"] == "deploys"
    r = verify_ledger(p, tag="deploys")
    assert r["chain_valid"] is True


def test_seal_event_ids_differ_for_distinct_heads(tmp_path: Path) -> None:
    """Sealing at different heads produces distinct event_ids, so both
    seals coexist in the ledger."""
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    s1 = seal_ledger(p)
    append_event(p, _event(2))
    s2 = seal_ledger(p)
    assert s1["event"]["event_id"] != s2["event"]["event_id"]
    assert len(list_seals(p)) == 2


def test_empty_ledger_no_seals_yet(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    assert list_seals(p) == []
    assert latest_seal(p) is None
