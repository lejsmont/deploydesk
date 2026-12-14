# Skill: write-tests

## Principles
- Test **behavior, not implementation** — a behavior-preserving refactor must not break tests.
- **F.I.R.S.T.**: Fast, Isolated, Repeatable, Self-validating, Timely.
- Clear arrange/act/assert; failure messages explain the "why".
- Every fixed bug gets a **regression test** that fails before the fix, passes
  after. Every guard, limit, refusal, and outcome a function can return gets a test,
  shown to fail when that branch is removed, bug or not. A test that passes both ways
  is not testing what its name says.
- Cover unhappy paths: empty input, timeouts, tool/LLM errors, malformed output.

## Procedure
1. Identify the unit / critical path changed.
2. Unit tests for core logic; an integration test for any critical path.
3. Name `test_<unit>_<condition>_<expected>`.
4. Same result every run — stub/mock LLM and network calls.

## Stack
pytest; tests in `tests/` mirroring `src/`. A fixture that two test modules use lives in
`tests/conftest.py`. A helper function or class that two test modules use lives in a module of its
own under `tests/`, as `tests/documentation_text.py` does.
