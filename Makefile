# Works with GNU make on Linux/macOS and with mingw32-make on Windows.
PYTHON ?= python

ifeq ($(OS),Windows_NT)
VENV_PY := .venv\Scripts\python.exe
else
VENV_PY := .venv/bin/python
endif

.PHONY: install dev migrate seed test lint types docker-up

install:
	cd backend && $(PYTHON) -m venv .venv
	cd backend && $(VENV_PY) -m pip install --quiet --upgrade pip
	cd backend && $(VENV_PY) -m pip install --quiet -e ".[dev]"
	cd frontend && npm install
	$(PYTHON) scripts/init_env.py

dev: migrate
	$(PYTHON) scripts/dev.py

migrate:
	cd backend && $(VENV_PY) -m alembic upgrade head

seed: migrate
	cd backend && $(VENV_PY) -m app.seed.seed

test:
	cd backend && $(VENV_PY) -m pytest --cov=app --cov-report=term-missing
	cd frontend && npm run test

lint:
	cd backend && $(VENV_PY) -m ruff check .
	cd backend && $(VENV_PY) -m ruff format --check .
	cd frontend && npm run lint

types:
	cd backend && $(VENV_PY) -c "import json; from app.main import app; open('../openapi.json', 'w').write(json.dumps(app.openapi()))"
	cd frontend && npm run types

docker-up:
	@echo "Docker setup arrives in Phase 5."
