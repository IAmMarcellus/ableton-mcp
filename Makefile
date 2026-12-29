# Keep developer tools out of the environment used by the stdio client.
DEV_ENV ?= .venv-dev
BIN := $(abspath $(DEV_ENV))/bin
PYTHON := $(BIN)/python
RUFF := $(BIN)/ruff
PYTEST := $(PYTHON) -m pytest -q
SOURCES := src MCP_Server AbletonMCP_Remote_Script tests scripts typings
export DEV_ENV
unexport UV_PROJECT_ENVIRONMENT

.PHONY: setup format format-check lint typecheck architecture test-unit test-contracts test-integration verify
verify: format-check lint typecheck architecture test-unit test-contracts test-integration

setup:
	uv run --no-project --isolated python -I scripts/check_dev_env.py
	UV_PROJECT_ENVIRONMENT="$$DEV_ENV" uv sync --locked --group dev

format:
	$(RUFF) check --select I --fix $(SOURCES)
	$(RUFF) format $(SOURCES)

format-check:
	$(RUFF) format --check $(SOURCES)

lint:
	$(RUFF) check $(SOURCES)

typecheck:
	$(BIN)/pyrefly check --python-interpreter-path $(PYTHON)
	cd AbletonMCP_Remote_Script && $(BIN)/pyrefly check --python-interpreter-path $(PYTHON)

architecture:
	PYTHONPATH=src:. $(BIN)/lint-imports --no-cache

test-unit:
	$(PYTEST) tests/unit/test_*.py

test-contracts:
	$(PYTEST) tests/contracts/test_*.py

test-integration:
	$(PYTEST) tests/integration/test_*.py
