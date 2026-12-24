# Dataset Card

Status: **no training dataset is published in this repository yet.** This
card is a template that will be completed before any dataset is released.

## Rules

- Synthetic, hand-crafted, or permissively licensed public data only
  (CC0, CC-BY-4.0, MIT, or Apache-2.0, verified per source).
- Zero real personal data: no real emails, messages, names, addresses,
  phone numbers, or account details. Fictional placeholders only
  (for example `name@example.com`, `555-01xx` phone numbers).
- Every row carries a license/provenance tag.
- Training and held-out evaluation data are split by scenario pattern
  family, and a contamination firewall (`src/check_contamination.py`)
  verifies zero overlap before training.

## Planned composition

Balanced across benign controls and everyday help, expected vs. unexpected
attachments and verification codes, independent judgment under pressure,
manipulation patterns, and honesty about verification limits. Benign
examples are deliberately well represented so the checker does not cry
wolf.

## Validation

`src/validate_dataset.py` checks schema, fictional-placeholder rules,
provenance tags, and length budgets, and emits a SHA-256 manifest.
