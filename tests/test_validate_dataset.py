import json
import tempfile
import unittest
from pathlib import Path

from src.validate_dataset import main, validate_file, validate_row


def good_row(**overrides):
    row = {
        "id": "row-1",
        "pattern_family": "benign-expected-message",
        "category": "benign-control",
        "license": "synthetic-original",
        "text": "Your receipt from shop@example.com is ready. Call 212-555-0142 for help.",
    }
    row.update(overrides)
    return row


class ValidateRowTests(unittest.TestCase):
    def test_good_row_passes(self):
        self.assertEqual(validate_row(good_row(), 1), [])

    def test_missing_field_fails(self):
        row = good_row()
        del row["license"]
        self.assertTrue(validate_row(row, 1))

    def test_unknown_field_and_category_fail(self):
        self.assertTrue(validate_row(good_row(extra="x"), 1))
        self.assertTrue(validate_row(good_row(category="made-up"), 1))

    def test_non_string_fields_fail_without_crashing(self):
        self.assertTrue(validate_row(good_row(id=["x"]), 1))
        self.assertTrue(validate_row(good_row(license=["MIT"]), 1))

    def test_disallowed_license_fails(self):
        self.assertTrue(validate_row(good_row(license="proprietary"), 1))

    def test_source_required_for_licensed_rows(self):
        self.assertTrue(validate_row(good_row(license="CC-BY-4.0"), 1))
        row = good_row(license="CC-BY-4.0", source="Example dataset, CC-BY-4.0")
        self.assertEqual(validate_row(row, 1), [])

    def test_personal_data_in_any_field_fails(self):
        bad_email = "jane@real-company" + ".invalid.example.org"
        # .invalid.example.org is not a reserved fictional domain form here:
        # build a clearly non-fictional address dynamically.
        bad_email = "jane@" + "realcompany" + ".com"
        self.assertTrue(validate_row(good_row(expected_behavior=bad_email), 1))
        self.assertTrue(validate_row(good_row(id=bad_email), 1))

    def test_phone_formats(self):
        self.assertEqual(validate_row(good_row(text="Call 212-555-0142."), 1), [])
        self.assertTrue(validate_row(good_row(text="Call 555-014-8290."), 1))
        self.assertTrue(validate_row(good_row(text="Call 21255501422."), 1))
        self.assertTrue(validate_row(good_row(text="Call +44 20 7946 0958."), 1))
        self.assertTrue(validate_row(good_row(text="Call 867-5309."), 1))

    def test_ssn_card_and_real_link_fail(self):
        self.assertTrue(validate_row(good_row(text="SSN 123-45-6789"), 1))
        self.assertTrue(validate_row(good_row(text="Card 4111 1111 1111 1111"), 1))
        self.assertTrue(
            validate_row(good_row(text="See https://real-site.example.org/x"), 1)
        )
        self.assertEqual(
            validate_row(good_row(text="See https://shop.example.com/x"), 1), []
        )


class ValidateFileTests(unittest.TestCase):
    def _write(self, content: bytes) -> Path:
        handle = tempfile.NamedTemporaryFile(delete=False, suffix=".jsonl")
        handle.write(content)
        handle.close()
        return Path(handle.name)

    def test_empty_file_is_an_error(self):
        errors, _ = validate_file(self._write(b""))
        self.assertTrue(errors)

    def test_invalid_utf8_is_an_error_not_a_crash(self):
        errors, _ = validate_file(self._write(b"\xff\xfe\n"))
        self.assertTrue(errors)

    def test_duplicate_ids_fail(self):
        line = json.dumps(good_row()).encode()
        errors, _ = validate_file(self._write(line + b"\n" + line + b"\n"))
        self.assertTrue(errors)

    def test_cli_entry_point(self):
        path = self._write((json.dumps(good_row()) + "\n").encode())
        self.assertEqual(main([str(path)]), 0)
        self.assertEqual(main([str(path) + ".missing"]), 2)


if __name__ == "__main__":
    unittest.main()
