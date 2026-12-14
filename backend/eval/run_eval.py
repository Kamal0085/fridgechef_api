"""Measure the AI feature on a fixed test set of 20 pantries.

Run from backend/:  python -m eval.run_eval
Needs GEMINI_API_KEY in .env. Writes eval/results.md.

Metrics:
- pass rate: answers that pass ALL output checks (valid JSON, schema, uses pantry items)
- fallback rate: 100% - pass rate (these users would get the rule-based fallback)
- pantry coverage: share of recipe ingredients the user already has (higher = better use of the fridge)
- response time: average and worst (max) latency
"""
import json
import pathlib
import statistics
import time

from app import ai

here = pathlib.Path(__file__).parent
cases = json.loads((here / "test_set.json").read_text())
passed, latencies, coverage, failures = 0, [], [], []

for n, pantry in enumerate(cases):
    if n:
        time.sleep(7)   # stay under the free-tier limit of ~10 requests per minute
    result, latency, error = ai.suggest(pantry)
    latencies.append(latency)
    if result:
        passed += 1
        have = set(pantry)
        for r in result.recipes:
            coverage.append(sum(ai._matches(i, have) for i in r.ingredients) / len(r.ingredients))
    else:
        failures.append(f"{', '.join(pantry)} -> {error}")
    print(f"{'PASS' if result else 'FAIL'} {latency:.2f}s {pantry} {error or ''}")

n = len(cases)
lines = [
    "# AI evaluation results", "",
    f"Model: {ai.config.GEMINI_MODEL}, test set: {n} pantries (eval/test_set.json)", "",
    "| Metric | Result |", "| --- | --- |",
    f"| Output-check pass rate | {100*passed/n:.0f}% ({passed}/{n}) |",
    f"| Fallback rate | {100*(n-passed)/n:.0f}% |",
    f"| Avg pantry coverage of recipe ingredients | {100*statistics.mean(coverage):.0f}% |" if coverage else "| Avg pantry coverage | n/a |",
    f"| Avg response time | {statistics.mean(latencies):.2f} s |",
    f"| Max response time | {max(latencies):.2f} s |",
    "", "Failures:", *([f"- {f}" for f in failures] or ["- none"]),
]
(here / "results.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
