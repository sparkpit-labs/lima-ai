# L.I.M.A. Ai

**Loyal Intelligence Machine Assistant** — an open-source, local-first AI
assistant by SparkPit Labs, built to help everyday people spot scams.

> Status: early development. Nothing here is a finished product yet, and no
> model weights are published in this repository. **No general scam
> protection is claimed.**

## What it does

An advice-only scam checker in development: paste a suspicious message,
get a plain verdict, the reasons behind it, and what cannot be verified
from text alone. It never opens links, sends messages, or moves money.

## Principles

- **Local first.** Your data stays on your hardware.
- **Ask before acting.** No silent actions, ever.
- **Honest limits.** If something cannot be verified, it says so.
- **Open source.** Read the code, run it, control it.

## Repository layout

- `src/` — dataset validation, contamination firewall, offline evaluation
  harness template, and documented stubs for future training/export steps.
- `data/` — schema and pattern-family skeletons. Training data, when it
  exists, is synthetic or permissively licensed only — never real user data.
- `configs/` — pinned model and training configuration templates.
- `tests/` — unit tests (Python 3.12, standard library only).
- `scripts/check-public-safety.sh` — scans the tree for secret-shaped
  strings, personal emails, private paths, and internal identifiers
  before publishing; private names are blocked via a denylist kept
  outside this repository.

## Development

Requires Python 3.12+. No third-party packages are needed for the tools in
this repository.

```sh
python3 -m unittest discover -s tests
bash scripts/check-public-safety.sh
```

## License

MIT — see [LICENSE](LICENSE). Upstream model licenses and attribution are
tracked in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md),
[MODEL_CARD.md](MODEL_CARD.md), and [DATASET_CARD.md](DATASET_CARD.md).
