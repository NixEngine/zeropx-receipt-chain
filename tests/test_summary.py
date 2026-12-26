"""Tests for the optional Poseidon2 cross-package summary.

Every test skips gracefully if `poseidon2-goldilocks` isn't installed
(these are optional-extra tests, not the main suite).
"""

from __future__ import annotations

import pytest
from pathlib import Path

pytest.importorskip(
    "poseidon2_goldilocks",
    reason="poseidon2-goldilocks not installed — install with pip install zeropx-receipt-chain[poseidon2]",
)

from receipt_chain import append_event, seal_ledger
from receipt_chain.summary import (
    poseidon2_batch_summary,
    poseidon2_inclusion_proof,
    _entry_hash_to_leaf,
    _leaf_to_hex,
)


def _event(idx: int, **extra) -> dict:
    base = {
        "event_id": f"evt-{idx}",
        "observed_at_utc": f"2026-08-17T14:{idx:02d}:00Z",
    }
    base.update(extra)
    return base


def test_entry_hash_leaf_round_trip() -> None:
    h = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    leaf = _entry_hash_to_leaf(h)
    assert len(leaf) == 4
    # Round-trip back to hex
    assert _leaf_to_hex(leaf) == h


def test_entry_hash_leaf_rejects_wrong_length() -> None:
    with pytest.raises(ValueError):
        _entry_hash_to_leaf("dead")


def test_summary_empty_ledger(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    # No entries yet — path doesn't exist
    r = poseidon2_batch_summary(p)
    assert r["entry_count"] == 0
    assert r["head_entry_sha256"] is None
    assert r["poseidon2_merkle_root_hex"] is None
    assert r["chain_valid"] is True


def test_summary_one_entry(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    e1 = append_event(p, _event(1))
    r = poseidon2_batch_summary(p)
    assert r["entry_count"] == 1
    assert r["head_entry_sha256"] == e1["entry_sha256"]
    # Single-leaf tree: Merkle root == leaf itself, so root hex == entry hash
    assert r["poseidon2_merkle_root_hex"] == e1["entry_sha256"]
    assert len(r["poseidon2_merkle_root_felts"]) == 4


def test_summary_multi_entry_root_differs_from_head(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    append_event(p, _event(2))
    append_event(p, _event(3))
    r = poseidon2_batch_summary(p)
    assert r["entry_count"] == 3
    # With multiple leaves, the Merkle root is a Poseidon2 hash — not
    # the head's SHA-256. They must differ.
    assert r["poseidon2_merkle_root_hex"] != r["head_entry_sha256"]
    # And is 64 hex chars long
    assert len(r["poseidon2_merkle_root_hex"]) == 64


def test_summary_deterministic_across_runs(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1), recorded_at_utc="2026-08-17T14:00:00Z")
    append_event(p, _event(2), recorded_at_utc="2026-08-17T14:01:00Z")
    r1 = poseidon2_batch_summary(p)
    r2 = poseidon2_batch_summary(p)
    assert r1["poseidon2_merkle_root_hex"] == r2["poseidon2_merkle_root_hex"]


def test_inclusion_proof_round_trip(tmp_path: Path) -> None:
    from poseidon2_goldilocks import verify_merkle_proof

    p = tmp_path / "l.jsonl"
    entries = [append_event(p, _event(i)) for i in range(5)]

    for seq in range(5):
        proof_result = poseidon2_inclusion_proof(p, seq)
        # Reconstruct expected inputs for verify_merkle_proof
        proof_pairs = [(tuple(sib), side) for (sib, side) in proof_result["proof"]]
        ok = verify_merkle_proof(
            root=tuple(proof_result["root_felts"]),
            leaf=tuple(proof_result["leaf_felts"]),
            proof=proof_pairs,
            index=proof_result["sequence"],
        )
        assert ok, f"inclusion proof for sequence {seq} did not verify"
        assert proof_result["entry_sha256"] == entries[seq]["entry_sha256"]


def test_inclusion_proof_rejects_wrong_sequence(tmp_path: Path) -> None:
    p = tmp_path / "l.jsonl"
    for i in range(4):
        append_event(p, _event(i))
    with pytest.raises(IndexError):
        poseidon2_inclusion_proof(p, 4)
    with pytest.raises(IndexError):
        poseidon2_inclusion_proof(p, -1)


def test_summary_and_inclusion_agree_on_root(tmp_path: Path) -> None:
    """The root produced by summary and by inclusion_proof MUST match."""
    p = tmp_path / "l.jsonl"
    for i in range(6):
        append_event(p, _event(i))
    s = poseidon2_batch_summary(p)
    for seq in range(6):
        proof = poseidon2_inclusion_proof(p, seq)
        assert proof["root_hex"] == s["poseidon2_merkle_root_hex"]


def test_summary_works_after_seal(tmp_path: Path) -> None:
    """Sealing is just another append — should not confuse the summary."""
    p = tmp_path / "l.jsonl"
    append_event(p, _event(1))
    append_event(p, _event(2))
    seal_ledger(p, external_anchor={"note": "pre-summary seal"})
    r = poseidon2_batch_summary(p)
    assert r["entry_count"] == 3  # 2 events + 1 seal


def test_can_use_root_hex_as_seal_anchor(tmp_path: Path) -> None:
    """End-to-end: compute Merkle root, anchor it via a seal.

    Proves the two features compose: you can use the Poseidon2 root as
    the external-anchor payload of a seal, so the seal itself is
    'notarised' by a succinct commitment over the whole prior chain.
    """
    p = tmp_path / "l.jsonl"
    for i in range(3):
        append_event(p, _event(i))
    r = poseidon2_batch_summary(p)
    seal = seal_ledger(p, external_anchor={
        "kind": "poseidon2_batch_root",
        "root_hex": r["poseidon2_merkle_root_hex"],
        "entry_count": r["entry_count"],
    })
    assert seal["event"]["external_anchor"]["root_hex"] == r["poseidon2_merkle_root_hex"]
