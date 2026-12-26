# Generative AI & Contributor Provenance Policy (`AI_PROVENANCE_POLICY.md`)

**Author & Principal Architect:** Dr. Vander Geraldo Rodrigues da Cunha Júnior (`CRM/MG 58.130`, Uberaba/MG, Brazil — `vgrcjr@gmail.com`)  
**Policy Alignment:** NLnet Foundation Generative AI Policy v2.0 (October 20, 2026) & Exclusive Human Authorship Standard (`1 = 1`)

## 1. Exclusive Human Authorship & Engineering Accountability (`1 = 1`)
All software architecture, cryptographic and mathematical specifications, threat models, critical code review (`1 = 1`), release sign-offs, and 100% of technical, ethical, and legal accountability belong exclusively to human contributors. Generative AI systems hold zero legal personality and are never credited as authors or co-authors.

## 2. Historical Disclosure (Pre-v1.0 Baseline Prototypes — Context of Use: COU)
Initial pre-grant prototypes and packaging harnesses utilized LLM coding assistants strictly as auxiliary computational scaffolding and test-harness aids under 1:1 human architectural specification, line-by-line human review, and deterministic automated verification (including external Plonky2 / `qp-poseidon-core` Goldilocks field reference vectors, SHA-256 release digests, and `pytest` suites).

## 3. Forward Open-Source Governance (`v1.0+` & Public Grant Milestones)
In strict compliance with NLnet Foundation Generative AI Policy v2.0:
- **100% Human-Written Artifacts:** All production source code, protocol specifications, fuzzing harnesses, packaging recipes, and documentation developed for `v1.0+` milestones must be authored directly by human contributors without LLM code/prose generation.
- **Permitted Read-Only Security Analysis:** Contributors may employ AI tools strictly in a **read-only** diagnostic capacity (static bug hunting, adversarial edge-case review, or specification consistency checks), provided all resulting code and mitigations are crafted from scratch by a human who understands and can explain every line.
- **Machine-Readable Per-Commit Provenance:** Any commit where a read-only AI tool assisted security review must record a machine-readable Git trailer:
  `AI-Review-Assistance: <model-name-and-version> (read-only check; 100% human-authored code)`
