PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

PGVECTOR_DATABASE_URL ?= postgresql://deploydesk:deploydesk@localhost:5432/deploydesk
PGVECTOR_COMPOSE_PROJECT ?= deploydesk-pgvector-test

.PHONY: test test-pgvector migrate-governance lint typecheck check

test:
	$(PYTHON) -m pytest -q

migrate-governance:
	$(PYTHON) -m src.governance

test-pgvector:
	docker compose --project-name $(PGVECTOR_COMPOSE_PROJECT) up --detach --wait db
	DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.governance
	DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m pytest -q -m requires_database_url
	VECTOR_STORE=pgvector DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.eval --runner product_mock

lint:
	$(PYTHON) -m ruff check .

typecheck:
	$(PYTHON) -m mypy src

check: lint typecheck test
