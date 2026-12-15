.DEFAULT_GOAL := help
.PHONY: help install format lint lint-fix typecheck test check probe probe-dump clean

UV ?= uv

help: ## Show this help
	@awk 'BEGIN {FS = ":.*##"} /^[a-zA-Z_-]+:.*##/ {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dev tools (Home Assistant, ruff, mypy, pytest) into .venv
	$(UV) sync

format: ## Format code with ruff
	$(UV) run ruff format .

lint: ## Check formatting and lint with ruff
	$(UV) run ruff format --check .
	$(UV) run ruff check .

lint-fix: ## Apply ruff auto-fixes and formatting
	$(UV) run ruff check --fix .
	$(UV) run ruff format .

typecheck: ## Type-check with mypy (strict)
	$(UV) run mypy

test: ## Run the test suite
	$(UV) run pytest

check: lint typecheck test ## Run all checks (lint, typecheck, test)

probe: ## Read-only probe of the live API (prompts for credentials)
	$(UV) run scripts/probe.py

probe-dump: ## Same as probe, also writes a redacted probe-output.json
	$(UV) run scripts/probe.py --dump

clean: ## Remove caches
	rm -rf .mypy_cache .ruff_cache .pytest_cache
	find . -name __pycache__ -type d -prune -not -path './.venv/*' -exec rm -rf {} +
