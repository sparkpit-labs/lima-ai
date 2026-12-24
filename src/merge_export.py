"""Merge/export entry point — documented stub, not executable yet.

Planned shape: merge a LoRA adapter into the pinned base model, export a
quantized GGUF artifact, record SHA-256 checksums, and verify offline load
plus response latency before any release claim. Gated on the same written
go-ahead as training; see src/train_lora.py.
"""

from __future__ import annotations

import sys


def main() -> int:
    print(
        "Merge/export is not enabled in this repository yet. "
        "See MODEL_CARD.md.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
