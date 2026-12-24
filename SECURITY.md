# Security Policy

L.I.M.A. Ai is local-first: it is designed to run on your own hardware,
keep your data there, and ask before taking any action.

## Reporting a vulnerability

Please report security issues privately through the repository's security
advisory feature (Security tab → Report a vulnerability) rather than a
public issue. Include what you found, how to reproduce it, and the impact
you believe it has.

## Scope

- Code and templates in this repository
- Any future published model artifacts and their checksums

## Design commitments

- No silent network calls in offline evaluation tooling
- No real personal data in training or evaluation data
- Actions on a user's machine require explicit approval
- Public releases are scanned for secrets and private material before
  publishing (`scripts/check-public-safety.sh`)
