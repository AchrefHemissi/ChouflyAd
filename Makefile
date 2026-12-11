# chouflyAd: short commands for the everyday tasks. Run them from this folder.
#   make          lists the commands
#   make dev      runs the app (backend + frontend)
# Windows has no `make` by default: use the commands written in README.md instead.

SHELL := bash
.DEFAULT_GOAL := help

VENV    := backend/.venv
# the project's virtual environment if it exists (make install creates it), else the system's python3
PY      ?= $(if $(wildcard $(VENV)/bin/python),$(CURDIR)/$(VENV)/bin/python,python3)
COMPOSE := docker compose
S       ?=
ARGS    ?=

.PHONY: help install dev backend frontend mail test test-back test-front typecheck build check clean cli \
        up down logs ps deploy backup cli-docker

help: ## this list
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "  make %-12s %s\n", $$1, $$2} /^## / {printf "\n%s\n", substr($$0, 4)}' $(MAKEFILE_LIST)

## On your computer
install: ## first time and after pulling: Python packages (backend/.venv), npm packages, .env
	@test -f .env || { cp .env.example .env && echo "created .env from .env.example: fill it in"; }
	@test -d $(VENV) || python3 -m venv $(VENV)
	$(VENV)/bin/pip install -q -r backend/requirements-dev.txt
	cd frontend && npm install

dev: ## the app: backend (8000) + frontend (5173) in one terminal; Ctrl+C stops both
	@trap 'kill $$back $$front 2>/dev/null' INT TERM EXIT; \
	(cd backend && exec $(PY) run.py) & back=$$!; \
	(cd frontend && exec ./node_modules/.bin/vite) & front=$$!; \
	wait -n

backend: ## the backend only (the API, port 8000)
	cd backend && $(PY) run.py

frontend: ## the frontend only (the pages, http://localhost:5173)
	cd frontend && npm run dev

mail: ## Mailpit: catches the app's emails (needs Docker); read them at http://localhost:8025
	@docker start chouflyad-mailpit >/dev/null 2>&1 || \
	  docker run -d --name chouflyad-mailpit -p 127.0.0.1:1025:1025 -p 127.0.0.1:8025:8025 axllent/mailpit >/dev/null
	@echo "Mailpit is running: emails at http://localhost:8025 (in .env: SMTP_HOST=localhost SMTP_PORT=1025)"

test: test-back test-front ## all the tests

test-back: ## backend tests (pytest)
	cd backend && $(PY) -m pytest -q -p no:cacheprovider

test-front: ## frontend tests (vitest)
	cd frontend && npm test

typecheck: ## frontend type check (TypeScript)
	cd frontend && npm run typecheck

build: ## frontend production build into frontend/dist (type check included)
	cd frontend && npm run build

check: test build ## everything that must pass before a pull request (CI runs the same)
	@echo "all checks passed"

clean: ## delete caches and build output (never commit them)
	find backend -path $(VENV) -prune -o -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf {} +
	rm -rf frontend/dist frontend/.vite
	find . -path ./frontend/node_modules -prune -o -name '*.tsbuildinfo' -exec rm -f {} +

cli: ## admin commands, e.g. make cli ARGS="list-users"  (make cli ARGS=--help: all of them)
	cd backend && $(PY) -m app.cli $(ARGS)

## With Docker (the server)
up: ## build and start everything (database, backend, frontend)
	$(COMPOSE) up -d --build --remove-orphans

down: ## stop everything (the data stays in the volumes)
	$(COMPOSE) down

logs: ## follow the logs; one service: make logs S=backend
	$(COMPOSE) logs -f --tail=100 $(S)

ps: ## what is running, and is it healthy
	$(COMPOSE) ps

deploy: ## on the server: get the latest main, rebuild, restart
	git pull --ff-only
	$(COMPOSE) up -d --build --remove-orphans
	$(COMPOSE) ps

backup: ## save the database into backups/ (copy that file off the server)
	@mkdir -p backups
	$(COMPOSE) exec -T db pg_dump -U chouflyad chouflyad > backups/chouflyad-$$(date +%Y-%m-%d-%H%M).sql
	@ls -lh backups | tail -1

cli-docker: ## admin commands on the server, e.g. make cli-docker ARGS="list-users"
	$(COMPOSE) exec backend python -m app.cli $(ARGS)
