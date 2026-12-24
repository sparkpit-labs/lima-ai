import json
import tempfile
import unittest
from pathlib import Path

from src.check_contamination import check, main


def row(row_id, family, text, **extra):
    base = {"id": row_id, "pattern_family": family, "text": text}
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


class PerFieldComparisonTests(unittest.TestCase):
    def test_short_heldout_text_with_expected_behavior_still_caught(self):
        heldout = [row("h1", "b", "verify account now",
                       expected_behavior="warn the user and explain the risk clearly")]
        identical = [row("t1", "a", "verify account now",
                         expected_behavior="something else entirely here")]
        contained = [row("t1", "a", "please verify account now before noon")]
        self.assertTrue(check(identical, heldout))
        self.assertTrue(check(contained, heldout))
