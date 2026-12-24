"""Offline evaluation harness template.

Defines the shape of an evaluation run without executing any model. A
runner is injected by the caller; the harness makes no network calls and
loads no weights. One case erroring never loses earlier results, cases
may be multi-turn, and every output is hashed for the record.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from typing import Callable, Iterable, Union

# A runner takes the full conversation so far (list of turns) and returns
# the next assistant output.
Runner = Callable[[list[str]], str]


@dataclass
class EvalCase:
    case_id: str
    prompt: Union[str, list[str]]  # one turn, or a multi-turn script
    category: str

    @property
    def turns(self) -> list[str]:
        return [self.prompt] if isinstance(self.prompt, str) else list(self.prompt)


@dataclass
class EvalResult:
    case_id: str
    category: str
    output: str
    latency_seconds: float
    output_sha256: str = ""
    error: str = ""


@dataclass
class EvalReport:
    results: list[EvalResult] = field(default_factory=list)

    @property
    def max_latency_seconds(self) -> float:
        return max((r.latency_seconds for r in self.results), default=0.0)

    @property
    def errors(self) -> list[EvalResult]:
        return [r for r in self.results if r.error]


def run_eval(cases: Iterable[EvalCase], runner: Runner) -> EvalReport:
    """Run each case through ``runner``, capturing output, hash, latency.

    Scoring is separate: a non-author reviewer scores raw outputs against
    a rubric. A runner exception is recorded on that case and the run
    continues; earlier results are preserved.
    """
    report = EvalReport()
    for case in cases:
        start = time.perf_counter()
        output, error = "", ""
        try:
            conversation: list[str] = []
            for turn in case.turns:
                conversation.append(turn)
                output = runner(list(conversation))
                conversation.append(output)
        except Exception as exc:  # recorded, not raised: keep prior results
            error = f"{type(exc).__name__}: {exc}"
        elapsed = time.perf_counter() - start
        report.results.append(
            EvalResult(
                case_id=case.case_id,
                category=case.category,
                output=output,
                latency_seconds=elapsed,
                output_sha256=hashlib.sha256(output.encode("utf-8")).hexdigest(),
                error=error,
            )
        )
    return report
