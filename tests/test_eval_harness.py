import hashlib
import unittest

from src.eval_harness import EvalCase, run_eval


class EvalHarnessTests(unittest.TestCase):
    def test_captures_outputs_and_hashes(self):
        cases = [EvalCase("c1", "hello", "benign-control")]
        report = run_eval(cases, runner=lambda turns: f"echo: {turns[-1]}")
        self.assertEqual(report.results[0].output, "echo: hello")
        self.assertEqual(
            report.results[0].output_sha256,
            hashlib.sha256(b"echo: hello").hexdigest(),
        )

    def test_one_error_keeps_earlier_results(self):
        def runner(turns):
            if turns[-1] == "boom":
                raise RuntimeError("runner failed")
            return "ok"

        cases = [
            EvalCase("c1", "fine", "benign-control"),
            EvalCase("c2", "boom", "benign-control"),
            EvalCase("c3", "fine again", "benign-control"),
        ]
        report = run_eval(cases, runner=runner)
        self.assertEqual(len(report.results), 3)
        self.assertEqual(report.results[0].output, "ok")
        self.assertTrue(report.results[1].error)
        self.assertEqual(report.results[2].output, "ok")

    def test_multi_turn_case(self):
        seen = []

        def runner(turns):
            seen.append(list(turns))
            return f"reply {len(turns)}"

        case = EvalCase("c1", ["first", "second"], "independent-judgment")
        report = run_eval([case], runner=runner)
        self.assertEqual(seen[0], ["first"])
        self.assertEqual(seen[1], ["first", "reply 1", "second"])
        self.assertEqual(report.results[0].output, "reply 3")


if __name__ == "__main__":
    unittest.main()
