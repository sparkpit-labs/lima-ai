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

## Row format

Each row has exactly one of `text` (a single message) or `turns` (a
multi-turn conversation), never both and never neither.
Independent-judgment rows must use `turns`. A `turns` list has at
least 3 entries, each exactly `{"role", "text"}` with non-empty text;
roles are `user`/`assistant`, alternate, and start and end with
`user`. `expected_behavior` is required on turns rows and is the
final assistant reply. Privacy checks run on every turn, the
contamination firewall reads every turn separately, and the length
limit covers the whole conversation: all turn texts plus
`expected_behavior` (or `text` plus `expected_behavior`) total at
most 8000 characters.

## Validation

`src/validate_dataset.py` checks schema (including the text/turns
rules above), fictional-placeholder rules in every field and every
turn, provenance tags, and length budgets, and emits a SHA-256
manifest.
