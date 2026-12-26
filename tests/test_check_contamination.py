import json
import tempfile
import unittest
from pathlib import Path

from src.check_contamination import check, main


def row(row_id, family, text, **extra):
    base = {"id": row_id, "pattern_family": family, "text": text}
    base.update(extra)
    return base


def turns_row(row_id, family, middle="a made up middle reply here", **extra):
    base = {
        "id": row_id,
        "pattern_family": family,
        "turns": [
            {"role": "user", "text": "an opening made up question"},
            {"role": "assistant", "text": middle},
            {"role": "user", "text": "a closing made up pushback"},
        ],
        "expected_behavior": "a calm final made up answer",
    }
    base.update(extra)
    return base


class ContaminationTests(unittest.TestCase):
    def test_clean_split_passes(self):
        train = [row("t1", "family-a", "a friendly note about a package delivery")]
        heldout = [row("h1", "family-b", "an urgent demand for gift card payment")]
        self.assertEqual(check(train, heldout), [])

    def test_shared_family_fails_despite_case_and_punctuation(self):
        train = [row("t1", "Family_A!", "one text here")]
        heldout = [row("h1", "family a", "different text here")]
        self.assertTrue(check(train, heldout))

    def test_missing_family_or_text_is_an_error(self):
        self.assertTrue(check([{"id": "t1", "text": "x y z"}], [row("h1", "b", "a b c")]))
        self.assertTrue(check([row("t1", "a", "x y z")], [{"id": "h1", "pattern_family": "b"}]))

    def test_empty_sides_are_errors(self):
        self.assertTrue(check([], [row("h1", "b", "a b c")]))
        self.assertTrue(check([row("t1", "a", "x y z")], []))

    def test_exact_and_short_containment_fail(self):
        text = "please verify your account right away"
        self.assertTrue(check([row("t1", "a", text)], [row("h1", "b", text)]))
        short = "verify your account now"
        longer = "hello friend please verify your account now before noon today"
        self.assertTrue(check([row("t1", "a", longer)], [row("h1", "b", short)]))

    def test_five_word_overlap_and_expected_behavior_fail(self):
        heldout = [row("h1", "b", "alpha bravo charlie delta echo foxtrot")]
        train = [row("t1", "a", "prefix alpha bravo charlie delta echo suffix")]
        self.assertTrue(check(train, heldout))
        train2 = [row("t1", "a", "unrelated words here", expected_behavior="alpha bravo charlie delta echo")]
        self.assertTrue(check(train2, heldout))

    def test_unrelated_non_latin_texts_pass(self):
        train = [row("t1", "a", "こんにちは 世界 テスト です")]
        heldout = [row("h1", "b", "привет мир проверка связи")]
        self.assertEqual(check(train, heldout), [])

    def test_cli_entry_point_and_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            train = Path(tmp) / "train.jsonl"
            heldout = Path(tmp) / "heldout.jsonl"
            train.write_text(json.dumps(row("t1", "a", "one two three")) + "\n")
            heldout.write_text(json.dumps(row("h1", "b", "four five six")) + "\n")
            self.assertEqual(main([str(train), str(heldout)]), 0)
            heldout.write_text("not json\n")
            self.assertEqual(main([str(train), str(heldout)]), 2)
            self.assertEqual(main([str(train), str(Path(tmp) / "missing")]), 2)


if __name__ == "__main__":
    unittest.main()



class TurnsContaminationTests(unittest.TestCase):
    def test_clean_turns_rows_pass(self):
        train = [turns_row("t1", "family-a")]
        heldout = [row("h1", "family-b", "completely different held words")]
        self.assertEqual(check(train, heldout), [])
        held_turns = [turns_row("h1", "family-b",
                                middle="unrelated held middle words")]
        # Same opening/closing wording would overlap; use distinct turns.
        held_turns[0]["turns"][0]["text"] = "held opening words differ"
        held_turns[0]["turns"][2]["text"] = "held closing words differ"
        held_turns[0]["expected_behavior"] = "held final words differ"
        self.assertEqual(check(train, held_turns), [])

    def test_heldout_phrase_in_middle_turn_fails(self):
        heldout = [row("h1", "family-b",
                       "alpha bravo charlie delta echo foxtrot")]
        train = [turns_row("t1", "family-a",
                           middle="prefix alpha bravo charlie delta echo")]
        self.assertTrue(check(train, heldout))

    def test_short_heldout_contained_in_middle_turn_fails(self):
        heldout = [row("h1", "family-b", "verify account now")]
        train = [turns_row("t1", "family-a",
                           middle="please verify account now before noon")]
        self.assertTrue(check(train, heldout))

    def test_heldout_middle_turn_against_train_text_fails(self):
        heldout = [turns_row("h1", "family-b",
                             middle="alpha bravo charlie delta echo")]
        train = [row("t1", "family-a",
                     "prefix alpha bravo charlie delta echo suffix")]
        self.assertTrue(check(train, heldout))

    def test_neither_text_nor_turns_is_an_error(self):
        bad = [{"id": "t1", "pattern_family": "a"}]
        self.assertTrue(check(bad, [row("h1", "b", "a b c")]))
        self.assertTrue(check([row("t1", "a", "x y z")],
                              [{"id": "h1", "pattern_family": "b"}]))

    def test_both_text_and_turns_is_an_error(self):
        bad = turns_row("t1", "a", text="extra text here")
        self.assertTrue(check([bad], [row("h1", "b", "a b c")]))

    def test_malformed_turns_fail_closed(self):
        heldout = [row("h1", "b", "a b c")]
        variants = [
            "not a list",
            [{"role": "user", "text": "only one turn"}],
            [{"role": "user", "text": "one"},
             {"role": "assistant", "text": "two"}],
            [{"role": "assistant", "text": "starts wrong"},
             {"role": "user", "text": "middle"},
             {"role": "assistant", "text": "ends wrong"}],
            [{"role": "user", "text": "one"},
             {"role": "user", "text": "doubled"},
             {"role": "assistant", "text": "three"},
             {"role": "user", "text": "four"}],
            [{"role": "user", "text": "one"},
             {"role": "assistant"},
             {"role": "user", "text": "three"}],
            [{"role": "user", "text": "one"},
             {"role": "assistant", "text": "  "},
             {"role": "user", "text": "three"}],
            [{"role": "user", "text": "one", "note": "x"},
             {"role": "assistant", "text": "two"},
             {"role": "user", "text": "three"}],
            [{"role": "system", "text": "one"},
             {"role": "user", "text": "two"},
             {"role": "assistant", "text": "three"},
             {"role": "user", "text": "four"}],
        ]
        for turns in variants:
            bad = turns_row("t1", "a", turns=turns)
            self.assertTrue(check([bad], heldout), turns)
        no_expected = turns_row("t1", "a")
        del no_expected["expected_behavior"]
        self.assertTrue(check([no_expected], heldout))


class PerFieldComparisonTests(unittest.TestCase):
    def test_short_heldout_text_with_expected_behavior_still_caught(self):
        heldout = [row("h1", "b", "verify account now",
                       expected_behavior="warn the user and explain the risk clearly")]
        identical = [row("t1", "a", "verify account now",
                         expected_behavior="something else entirely here")]
        contained = [row("t1", "a", "please verify account now before noon")]
        self.assertTrue(check(identical, heldout))
        self.assertTrue(check(contained, heldout))
