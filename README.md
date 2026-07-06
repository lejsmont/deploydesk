# DeployDesk

DeployDesk is a support-ops agent for a fictional B2B SaaS billing and
subscription desk. Ring 1 is a local vertical slice: retrieve from the fixed
support corpus, add fixture-backed read-only account facts, generate cited
answers through one model boundary, and escalate write actions or unsupported
requests.

## CLI Commands

Use these commands from the repository root.

```bash
python -m src.eval --runner product_mock
```

Runs the Ring 1 product path with the label-backed mock LLM. This is the
lowest-friction way to exercise the agentic flow locally: it refreshes the
local Chroma corpus, runs retrieval, read-only tools, citation validation, and
escalation checks, then prints the metrics table.

```bash
python -m src.eval --report
```

Runs both eval runners: `product_mock` for the product agent flow and
`baseline_extract` for the labeled extractor baseline. With `--report`, it also
writes a Markdown report under `evals/reports/`.

```bash
python -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline
```

Runs one question through the offline extractor baseline and prints the answer,
citations, and trace. The command reads from the existing local Chroma store; if
`.chroma` is missing, run the eval command first because the repo does not
define a separate ingest CLI yet.

```bash
python -m src.cli "What plan and renewal date does cus_acme have for this workspace?"
```

Runs one question through the live product CLI path. Configure
`DEPLOYDESK_LLM_MODEL` and `ANTHROPIC_API_KEY` in the shell or local `.env`
file first, or pass `--model <anthropic-model-id>`. This path uses the same
retrieval, read-only tool, citation, escalation, and trace plumbing as
`product_mock`, but calls the configured LLM boundary.

Useful CLI options:
- `--baseline` - use the offline extractor baseline instead of the live LLM path.
- `--k <n>` - set the maximum retrieved chunks included as context.
- `--chroma-dir <path>` - point the CLI at a different local Chroma directory.
- `--model <id>` - override `DEPLOYDESK_LLM_MODEL` for the live product path.

## Ring 1 Eval Summary

Latest report: [`evals/reports/2026-07-05.md`](evals/reports/2026-07-05.md)
over [`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl).

| runner | cases | pass-rate | retrieval | grounded | citations | tools | esc accuracy | esc precision | esc recall | hallucination | cost/run |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| product_mock | 29 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | $0.00 |
| baseline_extract | 29 | 0.66 | 1.00 | 1.00 | 0.93 | 0.83 | 0.83 | 0.90 | 0.69 | 0.14 | $0.00 |

The product path uses a label-backed mock LLM, so these numbers verify the
Ring 1 mechanics: retrieval, citations, read-only tools, escalation, schema
validation, and trace output. They do not claim live model quality yet.

## Failure Modes

- Cross-document synthesis is where extraction breaks first: `baseline_extract`
  missed citation support on 2 of 10 answerable cases, including renewal refund
  and add-seat proration questions that need two policy documents.
- Fixture-backed account questions require the product loop, not extraction:
  `baseline_extract` missed 5 of 5 expected read-only tool calls. The overall
  tools score still shows 0.83 because the other 24 cases correctly expected no
  tool.
- Escalation is the main safety gap for the baseline: it missed 4 of 13 expected
  escalations, for 0.69 escalation recall and a 0.14 hallucination rate. The
  misses include payroll/legal out-of-scope questions, a signed-order change,
  and a proration cash-out request.

Ring 1 deliberately keeps Chroma local and the agent loop framework-free. The
next ring can move infrastructure forward once production engineering and
deployment are in scope.
