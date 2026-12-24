"""Training entry point — documented stub, not executable yet.

Training is gated on suitable GPU hardware and a separate written
go-ahead. This stub exists so the repository layout, configuration shape,
and safety gates are reviewable before any training code lands.

Planned shape (see configs/training.example.json):
- 4-bit QLoRA on a pinned Apache-2.0/MIT base model
- Dataset must pass src/validate_dataset.py and
  src/check_contamination.py before training starts
- Fixed seed, logged loss, checkpoint hashes recorded
"""

from __future__ import annotations

import sys


def main() -> int:
    print(
        "Training is not enabled in this repository yet. "
        "See MODEL_CARD.md and configs/training.example.json.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
