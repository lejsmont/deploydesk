PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
TEST_COMMAND = $(PYTHON) -m pytest -q

LIVE_TARGETS := live-code-create live-code-revoke live-switch live-spend live-blocks live-unblock live-ask live-service-check
ifneq ($(filter $(LIVE_TARGETS),$(MAKECMDGOALS)),)
# why: Other targets' := lines expand these settings while Make reads this file,
# even when those targets don't run, so a $(...) typed in one would run then. For a live command,
# keep each as the exact text typed.
override QUESTION := $(value QUESTION)
override CONFIRM := $(value CONFIRM)
override PROJECT := $(value PROJECT)
override SERVICE := $(value SERVICE)
override REGION := $(value REGION)
override LIVE_SERVICE_ACCOUNT := $(value LIVE_SERVICE_ACCOUNT)
override GATEWAY_SERVICE_ACCOUNT := $(value GATEWAY_SERVICE_ACCOUNT)
export ALLOWANCE LABEL ID STATE ALL CONFIRM PROJECT GATEWAY_MONTHLY_CEILING_USD QUESTION REVIEW LIVE_URL
export REGION SERVICE LIVE_SERVICE_ACCOUNT GATEWAY_SERVICE_ACCOUNT
endif

EVAL_DATASET ?= evals/datasets/golden_53.jsonl
EVAL_ADJUDICATE ?= 0
SET ?= fresh_adjudication
REPEAT ?= 3

PGVECTOR_DATABASE_URL ?= postgresql://deploydesk:deploydesk@localhost:5432/deploydesk
# why: Containers on the Compose network reach PostgreSQL through its service name.
PGVECTOR_CONTAINER_DATABASE_URL ?= postgresql://deploydesk:deploydesk@db:5432/deploydesk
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
# why: Catch errors before git add and report tracked files that are missing from disk.
DIAGRAM_SOURCES := $(filter-out $(DIAGRAM_EXEMPTIONS),$(shell git ls-files --cached --others --exclude-standard 'docs/*.md' 'README.md' '*.mmd'))

.PHONY: install test test-mcp test-pgvector index-parity stop-pgvector migrate-governance mcp lock lock-check eval-live category-import category-rates lint typecheck diagrams check improvement-test improvement-check record-prompts review-scan secrets-scan history-scan loop-check loop-answer loop-split loop-judge loop-group loop-propose loop-review loop-read-logs loop-send loop-history loop-record-edit loop-revert loop-deployed loop-retest loop-result loop-next

# why: Only CONFIRM=1 permits a paid proposer call. Export it for the command and its tests.
loop-propose: export CONFIRM := $(CONFIRM)
loop-propose:
	@$(PYTHON) -m prompt_loop.propose --confirm "$(CONFIRM)"

# why: Only CONFIRM=1 permits a paid retest; export it as for the proposer.
loop-retest: export CONFIRM := $(CONFIRM)
loop-retest:
	@EMBEDDINGS=local VECTOR_STORE=chroma $(PYTHON) -m prompt_loop.retest --confirm "$(CONFIRM)"

# why: REJECT=1 permits rejection when page 3 cannot check the retest files. Export it for the command and its tests.
loop-result: export REJECT := $(REJECT)
loop-result:
	@$(PYTHON) -m prompt_loop.result --reject "$(REJECT)"

loop-next:
	@$(PYTHON) -m prompt_loop.next_step

loop-review:
	@$(PYTHON) -m prompt_loop.review

loop-group:
	@$(PYTHON) -m prompt_loop.group

loop-check:
	@$(PYTHON) -m prompt_loop.check

# why: Export settings so prompt text, reasons, and revision names never enter shell recipes.
loop-record-edit: export FILE := $(FILE)
loop-record-edit loop-revert: export REASON := $(REASON)
loop-revert: export CHANGE := $(CHANGE)
loop-deployed: export REVISION := $(REVISION)

loop-history:
	@$(PYTHON) -m prompt_loop.history history

loop-record-edit:
	@$(PYTHON) -m prompt_loop.history record-edit

loop-revert:
	@$(PYTHON) -m prompt_loop.history revert

loop-deployed:
	@$(PYTHON) -m prompt_loop.history deployed

# why: Export settings instead of placing user-supplied names or filters inside shell commands.
loop-read-logs: export SOURCE := $(SOURCE)
loop-read-logs: export CONTAINER := $(or $(CONTAINER),deploydesk)
loop-read-logs: export PROJECT := $(or $(PROJECT),deploydesk)
loop-read-logs: export SERVICE := $(or $(SERVICE),deploydesk)
loop-read-logs: export SINCE := $(SINCE)
loop-read-logs:
	@$(PYTHON) -m prompt_loop.read_logs

# why: Export user settings so names never become part of the recipe's shell command.
loop-send: export SOURCE := $(SOURCE)
loop-send: export SET := $(SET)
loop-send: export CONFIRM := $(CONFIRM)
loop-send: export PROJECT := $(or $(PROJECT),deploydesk)
loop-send: export SERVICE := $(or $(SERVICE),deploydesk)
loop-send: export REGION := $(or $(REGION),europe-central2)
loop-send:
	@$(PYTHON) -m prompt_loop.send

# why: Only CONFIRM=1 permits this human-run target to call a paid answer model.
loop-answer:
	@EMBEDDINGS=local VECTOR_STORE=chroma $(PYTHON) -m prompt_loop.answer --set "$(SET)" --repeat "$(REPEAT)" --confirm "$(CONFIRM)"

.PHONY: demo-record demo-data
# why: A question id or retry reason entered by a person must stay out of the shell recipe.
demo-record: export QUESTION := $(QUESTION)
demo-record: export CONFIRM := $(CONFIRM)
demo-record: export AGAIN := $(AGAIN)
demo-record: export STAND_IN := $(STAND_IN)
demo-record: export PGVECTOR_DATABASE_URL := $(PGVECTOR_DATABASE_URL)
demo-record: export PGVECTOR_CONTAINER_DATABASE_URL := $(PGVECTOR_CONTAINER_DATABASE_URL)
demo-record: export PGVECTOR_COMPOSE_PROJECT := $(PGVECTOR_COMPOSE_PROJECT)
demo-record:
	@$(PYTHON) -m src.demo_record

demo-data:
	@$(PYTHON) -m src.demo_data

.PHONY: $(LIVE_TARGETS)
# why: Pass what you type to the program as exact text in its environment. Neither Make nor the
# shell then runs a $(...) in it, and a $ stays a $.
$(LIVE_TARGETS): override PROJECT := $(or $(value PROJECT),deploydesk)
$(LIVE_TARGETS): override CONFIRM := $(value CONFIRM)
live-code-create: override ALLOWANCE := $(value ALLOWANCE)
live-code-create: override LABEL := $(value LABEL)
live-code-revoke live-unblock: override ID := $(value ID)
live-switch: override STATE := $(value STATE)
live-spend: override GATEWAY_MONTHLY_CEILING_USD := $(value GATEWAY_MONTHLY_CEILING_USD)
live-unblock: override ALL := $(value ALL)
live-ask: override QUESTION := $(value QUESTION)
live-ask: override REVIEW := $(value REVIEW)
live-ask: override LIVE_URL := $(value LIVE_URL)
live-service-check: override REGION := $(or $(value REGION),europe-central2)
live-service-check: override SERVICE := $(or $(value SERVICE),deploydesk-live)
live-service-check: override LIVE_SERVICE_ACCOUNT := $(or $(value LIVE_SERVICE_ACCOUNT),deploydesk-live@$(or $(value PROJECT),deploydesk).iam.gserviceaccount.com)
live-service-check: override GATEWAY_SERVICE_ACCOUNT := $(or $(value GATEWAY_SERVICE_ACCOUNT),deploydesk-gateway@$(or $(value PROJECT),deploydesk).iam.gserviceaccount.com)

live-code-create:
	@PYTHONPATH=src $(PYTHON) -m deploydesk_gateway.commands code-create

live-code-revoke:
	@PYTHONPATH=src $(PYTHON) -m deploydesk_gateway.commands code-revoke

live-switch:
	@PYTHONPATH=src $(PYTHON) -m deploydesk_gateway.commands switch

live-spend:
	@PYTHONPATH=src $(PYTHON) -m deploydesk_gateway.commands spend

live-blocks:
	@PYTHONPATH=src $(PYTHON) -m deploydesk_gateway.commands blocks

live-unblock:
	@PYTHONPATH=src $(PYTHON) -m deploydesk_gateway.commands unblock

live-ask:
	@PYTHONPATH=src $(PYTHON) -m deploydesk_gateway.ask

live-service-check:
	@$(PYTHON) -m src.live_service_check

# why: Only CONFIRM=1 permits this human-run target to call a paid judge.
loop-judge:
	@$(PYTHON) -m prompt_loop.judge --confirm "$(CONFIRM)"

loop-split:
	@$(PYTHON) -m prompt_loop.split --seed "$(SEED)"

category-import:
	@$(PYTHON) -m src.categories import "$(CHOICES)"

category-rates:
	@$(PYTHON) -m src.categories rates $(if $(strip $(CATEGORY_NEWEST_RUN)),--newest-run "$(CATEGORY_NEWEST_RUN)")

# why: This skips the parked loop's recorder, so a break in parked code can't stop a prompt edit (ADR-0043).
record-prompts:
	$(PYTHON) -m tests.record_prompt_snapshots

test:
	$(TEST_COMMAND)

test-mcp:
	$(PYTHON) -m pytest -q tests/test_mcp_server.py

migrate-governance:
	$(PYTHON) -m src.governance

mcp:
	@$(PYTHON) -m src.mcp_server

# why: uv defaults to .venv, even if Make uses Python from another virtual environment.
install:
	@set -eu; \
	venv=$$("$(PYTHON)" -c 'import sys; sys.prefix != sys.base_prefix or sys.exit("Create .venv or set PYTHON to a virtual environment interpreter before running make install."); print(sys.prefix)'); \
	uv_version=$$("$(PYTHON)" -c 'import tomllib; print(next(p["version"] for p in tomllib.load(open("uv.lock", "rb"))["package"] if p["name"] == "uv"))'); \
	"$(PYTHON)" -m pip --require-virtualenv install --no-deps "uv==$$uv_version"; \
	UV_PROJECT_ENVIRONMENT="$$venv" "$(PYTHON)" -m uv sync --locked --extra dev --group gateway --no-active --no-python-downloads --python "$(PYTHON)"

lock:
	$(PYTHON) -m uv lock

lock-check:
	$(PYTHON) -m uv lock --check

.PHONY: gateway-image-check live-image-check
gateway-image-check:
	docker build --file gateway.Dockerfile --tag deploydesk-gateway:local .
	@set -eu; \
	status=0; \
	output=$$(docker run --rm --network none deploydesk-gateway:local 2>&1) || status=$$?; \
	printf '%s\n' "$$output"; \
	test "$$status" -ne 0; \
	case "$$output" in *'Missing or invalid gateway setting GATEWAY_MONTHLY_CEILING_USD'*) ;; *) exit 1 ;; esac

live-image-check:
	@$(PYTHON) -m src.live_image_check

test-pgvector: export DATABASE_URL := $(PGVECTOR_DATABASE_URL)
index-parity: export DATABASE_URL := $(PGVECTOR_CONTAINER_DATABASE_URL)
test-pgvector index-parity stop-pgvector: export PGVECTOR_COMPOSE_PROJECT := $(PGVECTOR_COMPOSE_PROJECT)

start_pgvector = docker compose --project-name "$$PGVECTOR_COMPOSE_PROJECT" up --detach --wait db
# why: The Python command's refusal code, so a failed setup step also shows as Error 2.
index_parity_refused = 2

test-pgvector:
	$(start_pgvector)
	$(PYTHON) -m src.governance
	$(PYTHON) -m pytest -q -m requires_database_url
	EMBEDDINGS=local VECTOR_STORE=pgvector $(PYTHON) -m src.ingest
	EMBEDDINGS=local VECTOR_STORE=pgvector $(PYTHON) -m src.eval --runner product_mock --report --report-dir $(PGVECTOR_REPORT_DIR)

# why: Compose names its default network after the project that started the database.
index-parity:
	@docker build -t deploydesk . || { echo 'Index parity check stopped. Could not build the Docker image.' >&2; exit $(index_parity_refused); }
	@$(start_pgvector) || { echo 'Index parity check stopped. Could not start PostgreSQL.' >&2; exit $(index_parity_refused); }
	@$(PYTHON) -m src.index_parity --pgvector-network="$${PGVECTOR_COMPOSE_PROJECT}_default"

stop-pgvector:
	docker compose --project-name "$$PGVECTOR_COMPOSE_PROJECT" down

# why: This calls a paid model API, so a human invokes it explicitly and it never enters `check`.
eval-live:
	EMBEDDINGS=local VECTOR_STORE=chroma $(PYTHON) -m src.eval --runner product_live --report --dataset "$(EVAL_DATASET)" $(if $(filter 1,$(EVAL_ADJUDICATE)),--adjudicate)

.PHONY: corpus-rank-check
# why: Export the paths so shell characters in their names stay data.
corpus-rank-check: export BEFORE := $(BEFORE)
corpus-rank-check: export AFTER := $(AFTER)
corpus-rank-check:
	@$(PYTHON) -m src.corpus_rank_check --before="$$BEFORE" --after="$$AFTER"

lint:
	$(PYTHON) -m ruff check --no-cache .

typecheck:
	$(PYTHON) -m mypy src
	$(PYTHON) -m mypy prompt_loop --exclude 'prompt_loop/tests/'
	$(PYTHON) -m mypy dev/review_tools/scan.py dev/review_tools/figures.py dev/review_tools/reader_test.py dev/demo-design/tools/paths.py dev/demo-design/tools/to_events.py dev/demo-design/tools/upload.py dev/demo-design/tools/hosting_check.py dev/demo-design/tools/serve.py dev/demo-design/tools/live_serve.py

diagrams:
	@test -d dev/skills/mermaid-c4/node_modules/puppeteer && test -d dev/skills/mermaid-c4/node_modules/mermaid || { echo "run: npm ci --prefix dev/skills/mermaid-c4"; exit 1; }
	@node dev/skills/mermaid-c4/tools/verify.mjs $(DIAGRAM_SOURCES)

.PHONY: demo-upload demo-hosting-check demo-site-check
demo-upload: export CONFIRM := $(CONFIRM)
demo-upload:
	@$(PYTHON) dev/demo-design/tools/upload.py

demo-hosting-check:
	@$(PYTHON) dev/demo-design/tools/hosting_check.py

demo-site-check:
	@test -d dev/skills/mermaid-c4/node_modules/puppeteer || { echo "run: npm ci --prefix dev/skills/mermaid-c4"; exit 1; }
	@test -d dev/demo-site/checks/node_modules/axe-core || { echo "run: npm ci --prefix dev/demo-site/checks"; exit 1; }
	@test -d dev/demo-design/hosting/node_modules/wrangler || { echo "run: npm ci --prefix dev/demo-design/hosting"; exit 1; }
	@node dev/demo-site/checks/check.mjs "$(PYTHON)"

# why: a frame rate depends on the computer that measures it, so `check` doesn't run this.
.PHONY: demo-site-measure
demo-site-measure:
	@test -d dev/skills/mermaid-c4/node_modules/puppeteer || { echo "run: npm ci --prefix dev/skills/mermaid-c4"; exit 1; }
	@test -d dev/demo-site/checks/node_modules/axe-core || { echo "run: npm ci --prefix dev/demo-site/checks"; exit 1; }
	@node dev/demo-site/checks/measure.mjs "$(PYTHON)"

.PHONY: demo-layout-check
demo-layout-check:
	@test -d dev/skills/mermaid-c4/node_modules/puppeteer && test -d dev/skills/mermaid-c4/node_modules/mermaid || { echo "run: npm ci --prefix dev/skills/mermaid-c4"; exit 1; }
	@node dev/demo-design/layout-check.mjs

.PHONY: demo-question-paths
demo-question-paths:
	@test -n "$(RESULTS)" || { echo "run: make demo-question-paths RESULTS=evals/results/<run>-live.jsonl"; exit 1; }
	@$(PYTHON) dev/demo-design/tools/paths.py "$(RESULTS)" --out dev/demo-design/question-paths.json

.PHONY: demo-sample-run
demo-sample-run:
	@test -n "$(RESULTS)" && test -n "$(QUESTION)" && test -n "$(FIXTURES_COMMIT)" || { echo "run: make demo-sample-run RESULTS=<file> QUESTION=<id> FIXTURES_COMMIT=<commit>"; exit 1; }
	@$(PYTHON) dev/demo-design/tools/to_events.py "$(RESULTS)" --question "$(QUESTION)" --fixtures-commit "$(FIXTURES_COMMIT)" --out dev/demo-design/prototypes/sample-run.json

.PHONY: demo-serve demo-design-serve demo-prototype-measure live-serve
PORT ?= 8000
# why: A port supplied to Make must reach argparse as typed, without running any $(...) in it.
ifneq ($(filter live-serve,$(MAKECMDGOALS)),)
override PORT := $(value PORT)
export PORT
endif
live-serve:
	@PYTHONPATH=src $(PYTHON) dev/demo-design/tools/live_serve.py --port "$$PORT"

demo-serve:
	$(PYTHON) dev/demo-design/tools/serve.py --port "$(PORT)"

demo-design-serve:
	$(PYTHON) -m http.server $(PORT) --bind 127.0.0.1 --directory dev/demo-design

demo-prototype-measure:
	@test -d dev/skills/mermaid-c4/node_modules/puppeteer || { echo "run: npm ci --prefix dev/skills/mermaid-c4"; exit 1; }
	@node dev/demo-design/tools/test-prototype-tags.mjs
	@node dev/demo-design/tools/measure-prototypes.mjs

# why: On 2026-10-19, tests left 55 of 4,957 application and prompt-loop statements unrun (98.89%).
# Re-measure application statement coverage and review unrun statements before changing this floor.
# `check` holds the coverage floor; `test` alone stays a quick run without Coverage.
check: TEST_COMMAND = @set -eu; \
	coverage_dir=$$(mktemp -d); \
	trap 'rm -rf "$$coverage_dir"' EXIT; \
	COVERAGE_FILE="$$coverage_dir/.coverage"; export COVERAGE_FILE; \
	$(PYTHON) -m coverage run --source=src,prompt_loop -m pytest -q; \
	$(PYTHON) -m coverage report --include='src/deploydesk/*,src/deploydesk_gateway/*,prompt_loop/*' --omit='prompt_loop/tests/*' --fail-under=98.50 --precision=2

check: lock-check lint typecheck test diagrams demo-site-check

secrets-scan:
	@command -v gitleaks >/dev/null 2>&1 || { echo "install gitleaks: brew install gitleaks"; exit 1; }
	@gitleaks git --redact --no-banner --verbose --log-opts="--all" .

# why: Review files above 1 MB for accidental data or generated output; re-measure this limit if normal project artifacts grow.
history-scan:
	@echo "Committed .env* and *.log paths (all refs):"
	@git log --all --format= --name-only --diff-filter=ACMR | LC_ALL=C sort -u | awk '$$0 ~ /(^|\/)\.env[^\/]*$$/ || $$0 ~ /\.log$$/'
	@echo "Committed blobs larger than 1 MB (all refs):"
	@git rev-list --objects --all | git cat-file --batch-check='%(objecttype) %(objectsize) %(rest)' | awk '$$1 == "blob" && $$2 > 1048576 { size = $$2; sub(/^blob [0-9]+ /, ""); print $$0 "\t" size " bytes" }'
	@echo "Committed evals/results/ paths (all refs):"
	@git log --all --format= --name-only --diff-filter=ACMR -- evals/results/ | LC_ALL=C sort -u | awk 'NF'
	@$(MAKE) --no-print-directory secrets-scan

# why: Dead-code and similar-code reports need a person's decision, so this stays outside check.
review-scan:
	$(PYTHON) -m dev.review_tools.scan

.PHONY: reader-test
# why: Export names instead of inserting user text into a shell command.
reader-test: export TEST := $(TEST)
reader-test: export CONFIRM := $(CONFIRM)
reader-test:
	@$(PYTHON) -m dev.review_tools.reader_test

# why: ADR-0043 parks the self-improvement loop: CI runs neither target, and no test keeps them
# passing. `check` runs no code from it. Run this to check the loop and its closed-case regression.
improvement-test:
	$(PYTHON) -m pytest -q improvement_loop/tests
	$(PYTHON) -m improvement_loop.improve regression

# why: Round 2 left 13 of 1,514 loop statements untested (99.1%). Two decimal
# places enforce the 99% floor without rounding up. Raise it as coverage rises;
# lower it only with a reason recorded in dev/reviews/.
improvement-check:
	$(PYTHON) -m ruff check improvement_loop
	$(PYTHON) -m mypy improvement_loop --exclude 'improvement_loop/tests/'
	@set -eu; \
		coverage_dir=$$(mktemp -d); \
		trap 'rm -rf "$$coverage_dir"' EXIT; \
		COVERAGE_FILE="$$coverage_dir/.coverage"; export COVERAGE_FILE; \
		$(PYTHON) -m coverage run --source=improvement_loop -m pytest -q improvement_loop/tests; \
		$(PYTHON) -m coverage report --include='improvement_loop/*' --omit='improvement_loop/tests/*' --fail-under=99 --precision=2
	$(PYTHON) -m improvement_loop.improve regression
