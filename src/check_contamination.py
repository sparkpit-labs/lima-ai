"""Contamination firewall between training and held-out evaluation data.

Fails closed: missing/empty inputs, rows without a pattern family, and
rows without exactly one of text/turns (or with malformed turns) are
errors, never a clean result. Checks pattern-family overlap
(case/punctuation-insensitive), exact and 5-word n-gram overlap, and
short held-out text contained in a longer training row, across the
text field, every turn separately, and expected_behavior.
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
NGRAM = 5
TEXT_FIELDS = ("text", "expected_behavior")
TURN_ROLES = ("user", "assistant")


def normalize(text: str) -> list[str]:
    return WORD_RE.findall(unicodedata.normalize("NFKC", text).lower())


def normalize_family(family: str) -> str:
    return " ".join(normalize(family))


def ngrams(words: list[str], n: int = NGRAM) -> set[tuple[str, ...]]:
    if len(words) < n:
        return set()
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def load_rows(path: Path) -> list[dict]:
    rows = []
    for line_no, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path} line {line_no}: invalid JSON ({exc.msg})") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path} line {line_no}: row is not a JSON object")
        rows.append(row)
    return rows


def _turn_texts(row: dict) -> list[str]:
    turns = row.get("turns")
    if not isinstance(turns, list):
        return []
    return [
        turn["text"]
        for turn in turns
        if isinstance(turn, dict) and isinstance(turn.get("text"), str)
    ]


def _field_sequences(row: dict) -> list[list[str]]:
    """Each text field and each turn separately; joining hides short texts."""
    sequences = []
    for field in TEXT_FIELDS:
        value = row.get(field)
        if isinstance(value, str) and normalize(value):
            sequences.append(normalize(value))
    for text in _turn_texts(row):
        if normalize(text):
            sequences.append(normalize(text))
    return sequences


def _turns_error(row: dict) -> str | None:
    """None if turns is well-formed, else why it is malformed."""
    turns = row.get("turns")
    if not isinstance(turns, list) or len(turns) < 3:
        return "malformed 'turns' (must be a list of at least 3 entries)"
    roles = []
    for turn in turns:
        if not isinstance(turn, dict) or set(turn) != {"role", "text"}:
            return "malformed 'turns' (each entry is exactly role and text)"
        if turn["role"] not in TURN_ROLES:
            return "malformed 'turns' (role must be user or assistant)"
        if not isinstance(turn["text"], str) or not normalize(turn["text"]):
            return "malformed 'turns' (turn text must be non-empty)"
        roles.append(turn["role"])
    if roles[0] != "user" or roles[-1] != "user":
        return "malformed 'turns' (must start and end with user)"
    if any(roles[i] == roles[i - 1] for i in range(1, len(roles))):
        return "malformed 'turns' (roles must alternate)"
    expected = row.get("expected_behavior")
    if not isinstance(expected, str) or not normalize(expected):
        return "turns row has no expected_behavior"
    return None


def _validate_side(rows: list[dict], label: str) -> list[str]:
    errors: list[str] = []
    if not rows:
        errors.append(f"{label} data is empty")
    for row in rows:
        row_id = row.get("id", "<no id>")
        family = row.get("pattern_family")
        if not isinstance(family, str) or not normalize_family(family):
            errors.append(f"{label} row '{row_id}' has no pattern_family")
        has_text = "text" in row
        has_turns = "turns" in row
        if has_text and has_turns:
            errors.append(
                f"{label} row '{row_id}' has both 'text' and 'turns'"
            )
        elif has_turns:
            problem = _turns_error(row)
            if problem:
                errors.append(f"{label} row '{row_id}' has {problem}")
        elif not isinstance(row.get("text"), str) or not normalize(row["text"]):
            errors.append(f"{label} row '{row_id}' has no text or turns")
    return errors


def check(train_rows: list[dict], heldout_rows: list[dict]) -> list[str]:
    errors = _validate_side(train_rows, "train") + _validate_side(
        heldout_rows, "held-out"
    )
    if errors:
        return errors

    train_families = {normalize_family(r["pattern_family"]) for r in train_rows}
    heldout_families = {normalize_family(r["pattern_family"]) for r in heldout_rows}
    for family in sorted(train_families & heldout_families):
        errors.append(
            f"pattern family '{family}' appears in both train and held-out data"
        )

    heldout_grams: set[tuple[str, ...]] = set()
    heldout_sequences: list[str] = []
    for row in heldout_rows:
        for words in _field_sequences(row):
            heldout_grams |= ngrams(words)
            heldout_sequences.append(" " + " ".join(words) + " ")

    for row in train_rows:
        for words in _field_sequences(row):
            joined = " " + " ".join(words) + " "
            if any(seq.strip() and seq in joined for seq in heldout_sequences):
                errors.append(
                    f"train row '{row.get('id')}' contains a held-out row's text"
                )
                break
            if ngrams(words) & heldout_grams:
                errors.append(
                    f"train row '{row.get('id')}' shares a {NGRAM}-word sequence "
                    "with held-out data"
                )
                break
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("heldout", type=Path)
    args = parser.parse_args(argv)
    try:
        errors = check(load_rows(args.train), load_rows(args.heldout))
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if errors:
        for error in errors:
            print(f"CONTAMINATION: {error}", file=sys.stderr)
        return 1
    print("no contamination detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
