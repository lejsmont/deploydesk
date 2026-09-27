# ADR-0039: Keep offline commands inside the installed agent package

- **Status:** Accepted
- **Date:** 2026-09-26
- **Ring:** 6

## Context

Evaluation, judging, label preparation, and summary writing sat beside modules that
answer customer questions. A reader could not tell which files the service uses.
The existing developer commands and the improvement loop import those tools, while
the web service needs some of the same settings, saved record shapes, and policy code.

## Decision

DeployDesk places the seven offline Python modules in `deploydesk.offline` and keeps
their command names under `src/`. The service and terminal answer path cannot import
the offline package. The offline commands may import shared agent code. A source
test checks both that rule and whether each module outside `offline/` has a caller
from the service, terminal command, ingestion, or database setup commands.

## Worked examples

### A customer question uses the request code

1. A customer sends a billing question to the web service.
2. `app.py` calls the answer graph and its search and tool helpers.
3. The service returns the answer without importing the offline package.

Test: `test_live_modules_do_not_import_offline_code_and_have_a_command_caller`
in [`tests/test_agent_offline_imports.py`](../../tests/test_agent_offline_imports.py).

### Evaluation shares search ranking with live answers

1. A developer runs the evaluation command against a loaded policy index.
2. `offline/eval.py` calls `retrieve_candidate_pool` for the full ranked list.
   Live `retrieve` asks for the answer window. Both functions call `_retrieve`
   in `retrieve.py`, so offline code imports request code.
3. The report shows the candidate request count and ranks. Moving `_retrieve`
   into the offline package would make live `retrieve` import offline code.

Tests: `test_eval_report_candidate_count_follows_retrieve_candidate_multiplier`
in [`tests/offline/test_eval.py`](../../tests/offline/test_eval.py) and
`test_retrieve_embeds_query_then_reranks_store_candidates` in
[`tests/test_retrieve.py`](../../tests/test_retrieve.py).

### A developer runs the existing eval command

1. A developer runs `python3 -m src.eval --runner product_mock --report`.
2. The command shim starts `deploydesk.offline.eval` and writes the case results
   and Markdown report.
3. The developer sees a `product_mock` row in the terminal table and the two
   saved files under the chosen output directories.

Test: `test_eval_cli_writes_report_and_prints_table` in
[`tests/offline/test_eval.py`](../../tests/offline/test_eval.py).

### A request module tries to load an offline command

1. A new request module imports `deploydesk.offline.eval`.
2. The import test names that module and fails `make check`.
3. The change cannot pass the repository gate until the import is removed.

Test: `test_new_live_import_of_offline_module_is_found` in
[`tests/test_agent_offline_imports.py`](../../tests/test_agent_offline_imports.py).

## Alternatives considered

- Put the tools in a separate top-level package: this could keep seven offline
  source files out of the image. Ruff's first-party list, coverage's `--source=src`,
  and the review scan's paths would each need to learn the new package. The image
  would still copy command shims that point at a package it does not contain.
- Leave the files beside the request modules: every reader must repeat the import
  scan to tell which code can answer a customer.

## Consequences

The source tree shows which modules run only when a developer asks for an offline
task, and the established commands still work. The installed package and container
image still contain these offline files; the split changes import paths and reading
order, not image size. If offline commands later need an independent release or
installation, a separate package may be worth its build and command changes.
