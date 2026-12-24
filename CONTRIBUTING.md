# Contributing

Thanks for your interest. This project is in early development; the most
useful contributions right now are careful reviews, test improvements, and
clear issue reports.

## Ground rules

- **No real personal data, ever.** Examples must be fictional
  (`name@example.com`, `555-01xx` numbers, invented names and domains).
- **No secrets.** Never commit keys, tokens, passwords, or private paths.
  Run `bash scripts/check-public-safety.sh` before pushing.
- **Standard library first.** Tools in this repository use Python 3.12
  standard library only unless a dependency is explicitly approved.
- **Tests with changes.** Run `python3 -m unittest discover -s tests`.

## Pull requests

Keep changes small and focused, describe what changed and why, and note how
you tested it. Behavior changes that affect safety verdicts need evaluation
evidence, not just intuition.
