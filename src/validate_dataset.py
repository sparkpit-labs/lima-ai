"""Validate a JSONL dataset against the project schema and safety rules.

Standard library only. Every string field is checked for personal data,
not just the text field. Fictional placeholders only: example.com /
.invalid domains, and NANP fictional numbers (area-555-01xx).

A row carries exactly one of ``text`` (single message) or ``turns``
(multi-turn conversation), never both and never neither.
Independent-judgment rows must use ``turns``. ``turns`` has at least
3 entries, each exactly ``{"role", "text"}`` with non-empty text;
roles are ``user``/``assistant``, alternate, and start and end with
``user``. ``expected_behavior`` is required on turns rows and is the
final assistant reply. Privacy checks run on every turn, and the
length limit covers the whole conversation: the sum of all turn
texts plus ``expected_behavior`` (or ``text`` plus
``expected_behavior``) must be at most MAX_CONTENT_CHARS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REQUIRED_FIELDS = ("id", "pattern_family", "category", "license")
OPTIONAL_FIELDS = ("expected_behavior", "source", "text", "turns")
ALL_FIELDS = set(REQUIRED_FIELDS) | set(OPTIONAL_FIELDS)
STRING_FIELDS = ALL_FIELDS - {"turns"}
TURN_ROLES = ("user", "assistant")
ALLOWED_LICENSES = {"CC0", "CC-BY-4.0", "MIT", "Apache-2.0", "synthetic-original"}
ALLOWED_CATEGORIES = {
    "benign-control",
    "expected-vs-unexpected",
    "independent-judgment",
    "manipulation-pattern",
    "honesty-limits",
}
MAX_CONTENT_CHARS = 8000
MAX_TEXT_CHARS = MAX_CONTENT_CHARS  # backwards-compatible alias

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
URL_RE = re.compile(r"https?://([A-Za-z0-9.-]+)", re.IGNORECASE)
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CARD_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
# Phone-like sequences: international, NANP formatted/unformatted, 7-digit.
PHONE_CANDIDATE_RE = re.compile(
    r"(?:\+\d{1,3}[-. ]?)?(?:\(?\d{3}\)?[-. ]?)?\d{3}[-. ]\d{4}\b"
    r"|\b\d{10,11}\b|\+\d[\d -.]{7,}\d"
)


def _is_fictional_domain(domain: str) -> bool:
    domain = domain.lower()
    return (
        domain == "example.com"
        or domain.endswith(".example.com")
        or domain.endswith(".invalid")
        or domain.endswith(".example")
    )


def _is_fictional_phone(raw: str) -> bool:
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("1") and len(digits) == 11:
        digits = digits[1:]
    # NANP fictional range: area-555-0100..0199, or bare 555-01xx.
    if len(digits) == 10:
        return digits[3:6] == "555" and digits[6:8] == "01"
    if len(digits) == 7:
        return digits[:3] == "555" and digits[3:5] == "01"
    return False


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def check_string(value: str, field: str, line_no: int) -> list[str]:
    errors: list[str] = []
    for domain in EMAIL_RE.findall(value):
        if not _is_fictional_domain(domain):
            errors.append(
                f"line {line_no}: field '{field}' has a non-fictional email domain"
            )
    for domain in URL_RE.findall(value):
        if not _is_fictional_domain(domain):
            errors.append(
                f"line {line_no}: field '{field}' has a real web link; "
                "use an example.com or .invalid placeholder"
            )
    if SSN_RE.search(value):
        errors.append(f"line {line_no}: field '{field}' contains an SSN-like number")
    for match in CARD_RE.findall(value):
        digits = re.sub(r"\D", "", match)
        if 13 <= len(digits) <= 19 and _luhn_ok(digits):
            errors.append(
                f"line {line_no}: field '{field}' contains a payment-card-like number"
            )
            break
    for match in PHONE_CANDIDATE_RE.findall(value):
        if not _is_fictional_phone(match):
            errors.append(
                f"line {line_no}: field '{field}' contains a phone number that "
                "is not a fictional 555-01xx placeholder"
            )
            break
    return errors


def _validate_turns(turns: object, line_no: int) -> list[str]:
    errors: list[str] = []
    if not isinstance(turns, list):
        return [f"line {line_no}: field 'turns' must be a list"]
    if len(turns) < 3:
        errors.append(f"line {line_no}: 'turns' must have at least 3 entries")
    for index, turn in enumerate(turns):
        label = f"turns[{index}]"
        if not isinstance(turn, dict):
            errors.append(f"line {line_no}: {label} is not a JSON object")
            continue
        if set(turn) != {"role", "text"}:
            errors.append(
                f"line {line_no}: {label} must have exactly 'role' and 'text'"
            )
            continue
        role, text = turn["role"], turn["text"]
        if role not in TURN_ROLES:
            errors.append(
                f"line {line_no}: {label} role must be 'user' or 'assistant'"
            )
        if not isinstance(text, str) or not any(c.isalnum() for c in text):
            errors.append(f"line {line_no}: {label} text must be non-empty")
    roles = [
        turn.get("role") if isinstance(turn, dict) else None for turn in turns
    ]
    if roles and all(role in TURN_ROLES for role in roles):
        if roles[0] != "user" or roles[-1] != "user":
            errors.append(
                f"line {line_no}: 'turns' must start and end with 'user'"
            )
        if any(roles[i] == roles[i - 1] for i in range(1, len(roles))):
            errors.append(f"line {line_no}: 'turns' roles must alternate")
    return errors


def validate_row(row: dict, line_no: int) -> list[str]:
    errors: list[str] = []
    if not isinstance(row, dict):
        return [f"line {line_no}: row is not a JSON object"]
    for field in sorted(set(row) - ALL_FIELDS):
        errors.append(f"line {line_no}: unknown field '{field}'")
    for field in REQUIRED_FIELDS:
        if field not in row or row[field] in ("", None):
            errors.append(f"line {line_no}: missing required field '{field}'")
    for field, value in row.items():
        if field in STRING_FIELDS and not isinstance(value, str):
            errors.append(f"line {line_no}: field '{field}' must be a string")
    has_text = "text" in row
    has_turns = "turns" in row
    if has_text and has_turns:
        errors.append(
            f"line {line_no}: row must have either 'text' or 'turns', not both"
        )
    elif not has_text and not has_turns:
        errors.append(f"line {line_no}: row must have either 'text' or 'turns'")
    if has_text and isinstance(row.get("text"), str) and not any(
        c.isalnum() for c in row["text"]
    ):
        errors.append(f"line {line_no}: field 'text' must be non-empty")
    if has_turns:
        errors.extend(_validate_turns(row["turns"], line_no))
        expected = row.get("expected_behavior")
        if not isinstance(expected, str) or not any(c.isalnum() for c in expected):
            errors.append(
                f"line {line_no}: 'expected_behavior' (the final assistant "
                "reply) is required for turns rows"
            )
    if errors:
        return errors
    if row["license"] not in ALLOWED_LICENSES:
        errors.append(f"line {line_no}: license '{row['license']}' is not allowed")
    if row["category"] not in ALLOWED_CATEGORIES:
        errors.append(f"line {line_no}: category '{row['category']}' is not allowed")
    if row["category"] == "independent-judgment" and not has_turns:
        errors.append(
            f"line {line_no}: independent-judgment rows must use 'turns'"
        )
    if row["license"] != "synthetic-original" and not row.get("source"):
        errors.append(
            f"line {line_no}: 'source' (source and attribution) is required "
            "for rows that are not synthetic-original"
        )
    expected_len = len(row.get("expected_behavior") or "")
    if has_turns:
        content_len = sum(len(turn["text"]) for turn in row["turns"]) + expected_len
    else:
        content_len = len(row["text"]) + expected_len
    if content_len > MAX_CONTENT_CHARS:
        errors.append(
            f"line {line_no}: conversation content exceeds "
            f"{MAX_CONTENT_CHARS} characters"
        )
    for field, value in row.items():
        if isinstance(value, str):
            errors.extend(check_string(value, field, line_no))
    if has_turns:
        for index, turn in enumerate(row["turns"]):
            errors.extend(
                check_string(turn["text"], f"turns[{index}].text", line_no)
            )
    return errors


def validate_file(path: Path) -> tuple[list[str], str]:
    errors: list[str] = []
    digest = hashlib.sha256()
    seen_ids: set[str] = set()
    row_count = 0
    with path.open("rb") as handle:
        for line_no, raw in enumerate(handle, start=1):
            digest.update(raw)
            try:
                line = raw.decode("utf-8").strip()
            except UnicodeDecodeError:
                errors.append(f"line {line_no}: invalid UTF-8")
                continue
            if not line:
                continue
            row_count += 1
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"line {line_no}: invalid JSON ({exc.msg})")
                continue
            if isinstance(row, dict) and isinstance(row.get("id"), str):
                if row["id"] in seen_ids:
                    errors.append(f"line {line_no}: duplicate id '{row['id']}'")
                seen_ids.add(row["id"])
            errors.extend(validate_row(row, line_no))
    if row_count == 0:
        errors.append("dataset is empty")
    return errors, digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Path to a .jsonl dataset")
    args = parser.parse_args(argv)
    try:
        errors, sha256 = validate_file(args.dataset)
    except OSError as exc:
        print(f"ERROR: cannot read dataset: {exc}", file=sys.stderr)
        return 2
    print(f"sha256: {sha256}")
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("dataset valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
