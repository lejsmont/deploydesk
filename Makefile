PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

PGVECTOR_DATABASE_URL ?= postgresql://deploydesk:deploydesk@localhost:5432/deploydesk
PGVECTOR_COMPOSE_PROJECT ?= deploydesk-pgvector-test
PGVECTOR_REPORT_DIR ?= /tmp/deploydesk-pgvector-reports

.PHONY: test test-pgvector stop-pgvector migrate-governance migrate-pgvector eval-live lint typecheck check

test:
	$(PYTHON) -m pytest -q
	$(PYTHON) -m src.improve regression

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
	EMBEDDINGS=local VECTOR_STORE=chroma $(PYTHON) -m src.eval --runner product_live --report

lint:
	$(PYTHON) -m ruff check .

typecheck:
	$(PYTHON) -m mypy src

check: lint typecheck test
