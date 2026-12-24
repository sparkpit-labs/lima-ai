"""Scan the repository tree for secrets and private material.

Fails closed: unreadable files and scan errors are failures, never a
clean result. Findings report file, line, and pattern label only — the
matched value is never printed, so CI logs cannot leak it.

Private names do not belong in this public script. Point the
PUBLIC_SAFETY_DENYLIST environment variable at a file OUTSIDE the
repository (one literal term per line, '#' comments allowed) and those
terms are blocked too. Without it, the scan still covers the generic
patterns below, and says so.
"""

from __future__ import annotations

import codecs
import os
import re
import sys
from pathlib import Path

# (label, regex). Generic shapes only — no private names here.
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github-token", re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}")),
    ("github-fine-grained-token", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("gitlab-token", re.compile(r"glpat-[A-Za-z0-9_-]{20,}")),
    ("slack-token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("google-api-key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("openai-style-key", re.compile(r"sk-(?:ant-)?[A-Za-z0-9_-]{20,}")),
    ("npm-token", re.compile(r"npm_[A-Za-z0-9]{36}")),
    ("pypi-token", re.compile(r"pypi-[A-Za-z0-9_-]{20,}")),
    ("huggingface-token", re.compile(r"hf_[A-Za-z0-9]{20,}")),
    ("private-key-block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("password-assignment", re.compile(r"(?i)['\"]?password['\"]?\s*[:=]\s*['\"]?\S+")),
    ("secret-assignment", re.compile(r"(?i)['\"]?(?:api[_-]?key|secret|token)['\"]?\s*[:=]\s*['\"]?[^\s'\",}]{8,}")),
    ("windows-user-path", re.compile(r"(?i)[A-Za-z]:\\\\?Users\\\\?")),
    ("windows-unc-path", re.compile(r"\\\\[A-Za-z0-9_.-]+\\[A-Za-z0-9_.$-]+")),
    ("posix-home-path", re.compile(r"/(?:home|Users)/[A-Za-z0-9_.-]+/")),
    ("work-order-id", re.compile(r"\bWO\s*#\s*\d+", re.IGNORECASE)),
    ("internal-task-id", re.compile(r"\bT-\d{3,}\b")),
    ("agent-signature", re.compile(r"Signed:\s*\S.*\|\s*\d{4}-\d{2}-\d{2}")),
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
ALLOWED_EMAIL_DOMAINS = ("example.com", "example.invalid")
ALLOWED_EMAILS = {"philip@sparkpitlabs.com"}
SKIP_DIRS = {".git", "__pycache__"}


def _email_findings(line: str) -> bool:
    for match in EMAIL_RE.finditer(line):
        address = match.group(0).lower()
        domain = match.group(1).lower()
        if address in ALLOWED_EMAILS:
            continue
        if domain == "example.com" or domain.endswith((".example.com", ".invalid")):
            continue
        return True
    return False


def load_denylist() -> tuple[list[str], str | None]:
    path = os.environ.get("PUBLIC_SAFETY_DENYLIST")
    if not path:
        return [], None
    terms = []
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        term = raw.strip()
        if term and not term.startswith("#"):
            terms.append(term)
    return terms, path


def scan(root: Path, denylist: list[str]) -> list[str]:
    findings: list[str] = []
    self_path = Path(__file__).resolve()
    deny_res = [
        (f"denylist-term-{i + 1}", re.compile(re.escape(term), re.IGNORECASE))
        for i, term in enumerate(denylist)
    ]
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.resolve() == self_path:
            continue
        # File and folder names are published too; scan them.
        rel = str(path.relative_to(root))
        for label, pattern in PATTERNS + deny_res:
            if pattern.search(rel):
                findings.append(f"{rel}: filename-{label}")
        if _email_findings(rel):
            findings.append(f"{rel}: filename-personal-email")
        try:
            raw = path.read_bytes()
        except OSError as exc:
            findings.append(f"{rel}: unreadable ({exc})")
            continue
        # Scan as plain text AND as UTF-16: a zero byte must not hide
        # plain-text secrets, and UTF-16 text must not pass unread.
        texts = [raw.decode("utf-8-sig", errors="replace")]
        if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) or b"\x00" in raw:
            for encoding in ("utf-16-le", "utf-16-be"):
                try:
                    texts.append(raw.decode(encoding))
                except UnicodeDecodeError:
                    texts.append(raw.decode(encoding, errors="replace"))
        text = "\n".join(texts)
        for line_no, line in enumerate(text.splitlines(), start=1):
            for label, pattern in PATTERNS + deny_res:
                if pattern.search(line):
                    findings.append(
                        f"{path.relative_to(root)}:{line_no}: {label}"
                    )
            if _email_findings(line):
                findings.append(
                    f"{path.relative_to(root)}:{line_no}: personal-email"
                )
    return findings


def main(argv: list[str] | None = None) -> int:
    root = Path(argv[0]).resolve() if argv else Path(__file__).resolve().parent.parent
    try:
        denylist, denylist_path = load_denylist()
    except OSError as exc:
        print(f"PUBLIC-SAFETY: FAILED — cannot read denylist: {exc}", file=sys.stderr)
        return 2
    if denylist_path and not denylist:
        print("PUBLIC-SAFETY: FAILED — denylist has no terms", file=sys.stderr)
        return 2
    findings = scan(root, denylist)
    if findings:
        for finding in findings:
            print(f"PUBLIC-SAFETY: {finding}", file=sys.stderr)
        print("PUBLIC-SAFETY: FAILED — review findings above (values withheld).",
              file=sys.stderr)
        return 1
    note = (
        f" (denylist: {len(denylist)} terms from outside the repo)"
        if denylist_path
        else " (no denylist configured; generic patterns only)"
    )
    print(f"PUBLIC-SAFETY: clean{note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
