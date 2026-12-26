# Changelog

## 0.3.0 — 2026-08-17

- New `summary` module (optional, requires `poseidon2-goldilocks`):
  cross-package composition that turns the ledger's entry-hash chain
  into a Poseidon2 binary-Merkle tree. Ships with a `[poseidon2]`
  extras_require so receipt-chain's default install stays zero-dep.
- `poseidon2_batch_summary(path)`: verifies the chain, then returns
  the Poseidon2 Merkle root over every `entry_sha256` (as 4 felts +
  64-hex string). Byte-for-byte compatible with what a Plonky2 prover
  computes, so a Rust downstream can consume the same commitment.
- `poseidon2_inclusion_proof(path, sequence)`: full authentication
  path for one specific entry, ready to feed into
  `poseidon2_goldilocks.verify_merkle_proof`.
- CLI: new `poseidon2-summary` subcommand with an optional
  `--inclusion-of SEQ` flag that also emits the proof.
- Two features compose: you can use the summary's `root_hex` as the
  `external_anchor` of a seal, so the seal itself becomes a succinct
  commitment over the entire prior chain.
- 11 new tests (`test_summary.py`) covering: leaf/hex round-trip,
  wrong-length rejection, empty ledger, single-leaf identity,
  multi-entry root distinctness, cross-run determinism, full
  inclusion-proof round trip through
  `verify_merkle_proof`, out-of-range rejection, summary+proof root
  agreement, seal composition. Full suite: 41 passing (was 30). Tests
  skip cleanly if `poseidon2-goldilocks` is not installed.

## 0.2.0 — 2026-08-17

- New `seal` primitive: `seal_ledger(path, tag=None, external_anchor=None)`
  appends a specially-shaped event (`kind: "seal"`) that freezes the
  ledger's current head-hash at a point in time and optionally attaches
  an externally-supplied anchor (OpenTimestamps proof, RFC-3161 tsr
  token, git commit SHA, blockchain txid — the module is opaque about
  what the anchor means, it just records the bytes).
- Sealing an empty ledger is allowed and records
  `sealed_head_sha256: null` — useful for anchoring a "nothing has
  happened yet" state.
- `list_seals(path)` and `latest_seal(path)` enumerate seal events.
- `verify_seal_reference(path, sealed_head_sha256)` proves that the
  ledger's chain reaches a specific published head hash — the flip
  side of `seal_ledger`: "I published hash X in my blog; here's the
  ledger that produced it."
- `seal_ledger` refuses to seal a broken chain (would launder a
  tampered ledger into an anchored one).
- CLI adds `seal`, `list-seals`, `verify-seal` subcommands.
- `validate_event` now allows `null` values for `*_sha256` fields.
  Previously an event with `sealed_head_sha256: null` was rejected;
  a seal over an empty ledger needs exactly that shape.
- 11 new tests (`test_seal.py`). Full suite: 30 passing (was 19).

## 0.1.0 — 2026-08-17

Initial public release.

- Deterministic canonical JSON encoding (`canonical_bytes`,
  `content_sha256`) — same dict on any host, same hash.
- `validate_event` with base fields (`event_id`, `observed_at_utc`),
  self-receipt check, and pluggable `required=` list. Enforces
  lowercase-64-hex on every `*_sha256` field.
- `append_event`: atomic (`fsync`) append, sequence-enforcing,
  previous-hash-linking, duplicate-receipt idempotent, event_id-reuse
  rejecting.
- `verify_ledger`: end-to-end walk asserting entry-hash, chain link,
  sequence, tag scoping, and per-event validation.
- Optional `tag` argument scopes the ledger — mixing tags is rejected.
- Single-file JSON-lines storage; CLI `receipt-chain append/verify`.
- 18 tests covering: canonical encoding determinism, event validation
  edge cases, two-event append+verify, idempotency, event_id reuse,
  tamper detection (entry-hash, chain, sequence), tag scoping, blank
  lines, malformed JSON error reporting, empty-ledger case, summary
  receipt stability.
- MIT license, Python 3.10+, zero runtime dependencies.
