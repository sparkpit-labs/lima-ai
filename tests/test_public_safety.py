"""Planted-pattern tests for the public safety scan.

Bad examples are assembled dynamically so this test file itself stays
clean under the scan it tests.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_public_safety as scan_module  # noqa: E402


def planted_samples() -> dict[str, str]:
    return {
        "aws": "AKIA" + "IOSFODNN7EXAMPLE",
        "github": "ghp_" + "A" * 36,
        "github-fine": "github_pat_" + "B" * 22,
        "gitlab": "glpat-" + "C" * 20,
        "slack": "xoxb-" + "1234567890-abcdefghij",
        "google": "AIza" + "D" * 35,
        "openai": "sk-" + "E" * 24,
        "pem-block": "-----BEGIN " + "RSA PRIVATE KEY-----",
        "upper-case": "PASSWORD" + "=hunter2hunter2",
        "windows-path": "C:" + "\\Users\\someone\\file.txt",
        "posix-path": "/home/" + "someone/file.txt",
        "mac-path": "/Users/" + "someone/file.txt",
        "work-order": "WO" + " #999",
        "task-id": "T-" + "999",
        "signature": "Sign" + "ed: SomeAgent | 2026-12-23",
        "unapproved-email": "someone@" + "example-company.com",
        "personal-email": "jane.doe@" + "gmail.com",
        "windows-path-lower": "c:" + "\\users\\someone\\file.txt",
        "windows-path-escaped": "C:" + "\\\\Users\\\\someone",
        "huggingface": "hf_" + "F" * 34,
        "db-case": "DB_" + "PASS" + "WORD=hunter2hunter2",
        "json-case": '"pass' + 'word": "hunter2"',
        "env-case": "API_" + "KEY=abcd1234abcd1234",
    }


class PublicSafetyScanTests(unittest.TestCase):
    def _scan_one(self, content: str, name: str = "planted.txt") -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / name).write_text(content, encoding="utf-8")
            return scan_module.scan(root, [])

    def test_each_planted_pattern_is_caught(self):
        for label, sample in planted_samples().items():
            with self.subTest(label=label):
                findings = self._scan_one(f"before {sample} after\n")
                self.assertTrue(findings, f"{label} was not caught")
                # The matched value must never be printed back.
                self.assertNotIn(sample, " ".join(findings))

    def test_clean_file_passes(self):
        content = "Contact shop@example.com or philip@sparkpitlabs.com.\n"
        self.assertEqual(self._scan_one(content), [])

    def test_file_sharing_scanner_name_is_not_skipped(self):
        sample = planted_samples()["aws"]
        findings = self._scan_one(sample + "\n", name="check_public_safety.py")
        self.assertTrue(findings)

    def test_denylist_terms_are_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.txt").write_text("mention of SecretProjectName here\n")
            self.assertEqual(scan_module.scan(root, []), [])
            self.assertTrue(scan_module.scan(root, ["secretprojectname"]))

    def test_denylist_env_loading_and_missing_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            deny = Path(tmp) / "denylist.txt"
            deny.write_text("# comment\nSecretProjectName\n")
            os.environ["PUBLIC_SAFETY_DENYLIST"] = str(deny)
            try:
                terms, _ = scan_module.load_denylist()
                self.assertEqual(terms, ["SecretProjectName"])
                os.environ["PUBLIC_SAFETY_DENYLIST"] = str(Path(tmp) / "missing")
                self.assertEqual(scan_module.main([tmp]), 2)
            finally:
                del os.environ["PUBLIC_SAFETY_DENYLIST"]


class RecheckFixTests(unittest.TestCase):
    def _scan_one(self, content, name="planted.txt", encoding="utf-8"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / name).write_bytes(content.encode(encoding))
            return scan_module.scan(root, [])

    def test_filename_is_scanned(self):
        sample = planted_samples()["aws"]
        self.assertTrue(self._scan_one("clean\n", name=sample + ".txt"))

    def test_utf16_file_is_scanned(self):
        sample = planted_samples()["aws"]
        self.assertTrue(self._scan_one(sample + "\n", encoding="utf-16"))

    def test_zero_byte_file_scanned_as_plain_text_even_and_odd(self):
        sample = planted_samples()["aws"].encode()
        for pad in (b"\x00", b"\x00\x00"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "blob.bin").write_bytes(pad + sample + b"\x00")
                self.assertTrue(scan_module.scan(root, []))

    def test_bom_denylist_first_term_applies_and_empty_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            deny = Path(tmp) / "denylist.txt"
            deny.write_bytes(b"\xef\xbb\xbfSecretProjectName\n")
            os.environ["PUBLIC_SAFETY_DENYLIST"] = str(deny)
            try:
                terms, _ = scan_module.load_denylist()
                self.assertEqual(terms, ["SecretProjectName"])
                deny.write_text("# only comments\n")
                self.assertEqual(scan_module.main([tmp]), 2)
            finally:
                del os.environ["PUBLIC_SAFETY_DENYLIST"]


if __name__ == "__main__":
    unittest.main()
