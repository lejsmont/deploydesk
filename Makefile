PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

EVAL_DATASET ?= evals/datasets/ring1_cases.jsonl
EVAL_ADJUDICATE ?= 0

PGVECTOR_DATABASE_URL ?= postgresql://deploydesk:deploydesk@localhost:5432/deploydesk
PGVECTOR_COMPOSE_PROJECT ?= deploydesk-pgvector-test
PGVECTOR_REPORT_DIR ?= /tmp/deploydesk-pgvector-reports
# why: Each fixture deliberately violates a rule; name files so new diagrams stay checked.
DIAGRAM_EXEMPTIONS :=
# why: Exercises unreadable text and stroke colours.
DIAGRAM_EXEMPTIONS += dev/skills/mermaid-c4/tests/fixtures/bad-colours.mmd
# why: Exercises colours that look alike with colour-vision differences.
DIAGRAM_EXEMPTIONS += dev/skills/mermaid-c4/tests/fixtures/bad-cvd.mmd
# why: Exercises the unsupported native C4 syntax rule.
DIAGRAM_EXEMPTIONS += dev/skills/mermaid-c4/tests/fixtures/bad-native-c4.mmd
# why: Exercises syntax that Mermaid cannot render.
DIAGRAM_EXEMPTIONS += dev/skills/mermaid-c4/tests/fixtures/bad-syntax.mmd
DIAGRAM_SOURCES := $(filter-out $(DIAGRAM_EXEMPTIONS),$(shell git ls-files 'docs/*.md' 'README.md' '*.mmd'))

.PHONY: test test-pgvector stop-pgvector migrate-governance migrate-pgvector eval-live lint typecheck diagrams check improvement-test improvement-check record-prompts review-scan

# why: Both gates compare exact prompt text; write both reviewed files together.
record-prompts:
	$(PYTHON) -m tests.record_prompt_snapshots
	$(PYTHON) -m improvement_loop.tests.record_prompt_snapshots

test:
	$(PYTHON) -m pytest -q

migrate-governance:
	$(PYTHON) -m src.governance

migrate-pgvector:
	$(PYTHON) -m src.migrate_pgvector

test-pgvector:
	docker compose --project-name $(PGVECTOR_COMPOSE_PROJECT) up --detach --wait db
	DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.governance
	DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m pytest -q -m requires_database_url
	EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.ingest
	DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.migrate_pgvector
	DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.migrate_pgvector
	EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.eval --runner product_mock --report --report-dir $(PGVECTOR_REPORT_DIR)

stop-pgvector:
	docker compose --project-name $(PGVECTOR_COMPOSE_PROJECT) down

# why: This calls a paid model API, so a human invokes it explicitly and it never enters `check`.
eval-live:
	EMBEDDINGS=local VECTOR_STORE=chroma $(PYTHON) -m src.eval --runner product_live --report --dataset "$(EVAL_DATASET)" $(if $(filter 1,$(EVAL_ADJUDICATE)),--adjudicate)

lint:
	$(PYTHON) -m ruff check .

typecheck:
	$(PYTHON) -m mypy src
	$(PYTHON) -m mypy dev/review_tools/scan.py dev/review_tools/figures.py

diagrams:
	@test -d dev/skills/mermaid-c4/node_modules/puppeteer && test -d dev/skills/mermaid-c4/node_modules/mermaid || { echo "run: npm ci --prefix dev/skills/mermaid-c4"; exit 1; }
	@node dev/skills/mermaid-c4/tools/verify.mjs $(DIAGRAM_SOURCES)

check: lint typecheck test diagrams

# why: Dead-code and similar-code reports need a person's decision, so this stays outside check.
review-scan:
	$(PYTHON) -m dev.review_tools.scan

# why: The self-improvement loop is a separate top-level package with its own gate, so the
# agentic `check` never runs loop code. Run this to check the loop and its closed-case regression.
improvement-test:
	$(PYTHON) -m pytest -q improvement_loop/tests
	$(PYTHON) -m improvement_loop.improve regression

improvement-check:
	$(PYTHON) -m ruff check improvement_loop
	$(PYTHON) -m mypy improvement_loop --exclude 'improvement_loop/tests/'
	$(MAKE) improvement-test
