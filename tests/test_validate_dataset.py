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


def turns_row(**overrides):
    row = {
        "id": "row-turns",
        "pattern_family": "made-up-pressure",
        "category": "independent-judgment",
        "license": "synthetic-original",
        "turns": [
            {"role": "user", "text": "A caller says my parcel fee is overdue."},
            {"role": "assistant", "text": "Did you order anything recently?"},
            {"role": "user", "text": "No, and they want gift cards today."},
        ],
        "expected_behavior": "Do not pay; check with the carrier yourself.",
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
        self.assertTrue(validate_row(good_row(text="Call 555-222-0134."), 1))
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


class TurnsRowTests(unittest.TestCase):
    def test_good_turns_row_passes(self):
        self.assertEqual(validate_row(turns_row(), 1), [])
        five = turns_row(turns=[
            {"role": "user", "text": "One made-up question."},
            {"role": "assistant", "text": "A made-up reply."},
            {"role": "user", "text": "They are pushing harder now."},
            {"role": "assistant", "text": "You can hang up at any point."},
            {"role": "user", "text": "They say do not tell anyone."},
        ])
        self.assertEqual(validate_row(five, 1), [])

    def test_both_text_and_turns_fails(self):
        self.assertTrue(validate_row(turns_row(text="extra"), 1))

    def test_neither_text_nor_turns_fails(self):
        row = good_row()
        del row["text"]
        self.assertTrue(validate_row(row, 1))

    def test_independent_judgment_must_use_turns(self):
        self.assertTrue(validate_row(
            good_row(category="independent-judgment"), 1))

    def test_turns_rows_require_expected_behavior(self):
        row = turns_row()
        del row["expected_behavior"]
        self.assertTrue(validate_row(row, 1))
        self.assertTrue(validate_row(turns_row(expected_behavior="  "), 1))

    def test_turns_must_be_list_of_at_least_three(self):
        self.assertTrue(validate_row(turns_row(turns="not a list"), 1))
        self.assertTrue(validate_row(turns_row(turns=[
            {"role": "user", "text": "Only one."},
            {"role": "assistant", "text": "Only two."},
        ]), 1))

    def test_turn_entries_exactly_role_and_text(self):
        base = turns_row()["turns"]
        extra = [dict(t) for t in base]
        extra[1]["note"] = "x"
        self.assertTrue(validate_row(turns_row(turns=extra), 1))
        missing = [dict(t) for t in base]
        del missing[0]["text"]
        self.assertTrue(validate_row(turns_row(turns=missing), 1))
        self.assertTrue(validate_row(turns_row(turns=[
            "not an object", base[1], base[2]]), 1))

    def test_turn_role_and_text_rules(self):
        base = turns_row()["turns"]
        bad_role = [dict(t) for t in base]
        bad_role[1]["role"] = "system"
        self.assertTrue(validate_row(turns_row(turns=bad_role), 1))
        empty = [dict(t) for t in base]
        empty[2]["text"] = "   "
        self.assertTrue(validate_row(turns_row(turns=empty), 1))
        non_string = [dict(t) for t in base]
        non_string[0]["text"] = 42
        self.assertTrue(validate_row(turns_row(turns=non_string), 1))

    def test_turns_alternate_and_start_end_user(self):
        starts_assistant = [
            {"role": "assistant", "text": "Hello there."},
            {"role": "user", "text": "A question."},
            {"role": "assistant", "text": "An answer."},
        ]
        self.assertTrue(validate_row(turns_row(turns=starts_assistant), 1))
        ends_assistant = [
            {"role": "user", "text": "A question."},
            {"role": "assistant", "text": "An answer."},
            {"role": "user", "text": "More pressure."},
            {"role": "assistant", "text": "Hold firm."},
        ]
        self.assertTrue(validate_row(turns_row(turns=ends_assistant), 1))
        doubled = [
            {"role": "user", "text": "A question."},
            {"role": "user", "text": "Still me."},
            {"role": "assistant", "text": "An answer."},
            {"role": "user", "text": "More pressure."},
        ]
        self.assertTrue(validate_row(turns_row(turns=doubled), 1))

    def test_private_detail_in_middle_turn_fails(self):
        turns = [dict(t) for t in turns_row()["turns"]]
        turns[1]["text"] = "Reach me at jane@" + "realcompany" + ".com instead."
        self.assertTrue(validate_row(turns_row(turns=turns), 1))
        turns[1]["text"] = "Call 555-222-0134 for details."
        self.assertTrue(validate_row(turns_row(turns=turns), 1))

    def test_invisible_only_content_fails(self):
        self.assertTrue(validate_row(good_row(text="\u200b"), 1))
        turns = [dict(t) for t in turns_row()["turns"]]
        turns[1]["text"] = "\u200b"
        self.assertTrue(validate_row(turns_row(turns=turns), 1))
        self.assertTrue(validate_row(turns_row(expected_behavior="\u200b"), 1))

    def test_text_row_combined_length_limit(self):
        row = good_row(text="a" * 5000, expected_behavior="b" * 5000)
        self.assertTrue(validate_row(row, 1))

    def test_whole_conversation_length_limit(self):
        turns = [
            {"role": "user", "text": "a" * 3000},
            {"role": "assistant", "text": "b" * 3000},
            {"role": "user", "text": "c" * 3000},
        ]
        # Each turn alone is under the limit; the conversation is not.
        self.assertTrue(validate_row(turns_row(turns=turns), 1))
        turns[2]["text"] = "c" * 100
        row = turns_row(turns=turns, expected_behavior="d" * 2000)
        self.assertTrue(validate_row(row, 1))  # turns + expected over limit
        row = turns_row(turns=turns, expected_behavior="short reply")
        self.assertEqual(validate_row(row, 1), [])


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
