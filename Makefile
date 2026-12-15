.DEFAULT_GOAL := help
.PHONY: help install format lint lint-fix typecheck test check probe probe-dump deploy ha-logs clean

UV ?= uv

# Home Assistant running in k3s, reached over SSH. Override on the command line,
# e.g. `make deploy HA_SSH=user@host`.
HA_SSH ?= user@homeassistant.local
HA_NAMESPACE ?= home-assistant
HA_DEPLOYMENT ?= home-assistant
HA_CONTAINER ?= home-assistant
KUBECTL = kubectl -n $(HA_NAMESPACE)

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

deploy: check ## Copy the integration into the HA pod and restart it
	COPYFILE_DISABLE=1 tar -czf - --exclude='__pycache__' -C custom_components yale_connect | \
		ssh $(HA_SSH) '$(KUBECTL) exec -i deploy/$(HA_DEPLOYMENT) -c $(HA_CONTAINER) -- \
			sh -c "rm -rf /config/custom_components/yale_connect && tar -xzf - -C /config/custom_components"'
	@# Delete the pod instead of `rollout restart`: it leaves the Deployment spec
	@# untouched, so Argo CD sees no drift.
	ssh $(HA_SSH) '$(KUBECTL) delete $$($(KUBECTL) get pod -o name) --wait=true && \
		$(KUBECTL) rollout status deploy/$(HA_DEPLOYMENT) --timeout=300s'

ha-logs: ## Show recent yale_connect log lines from Home Assistant
	ssh $(HA_SSH) '$(KUBECTL) logs deploy/$(HA_DEPLOYMENT) -c $(HA_CONTAINER) --since=1h | grep -i yale_connect || true'

clean: ## Remove caches
	rm -rf .mypy_cache .ruff_cache .pytest_cache
	find . -name __pycache__ -type d -prune -not -path './.venv/*' -exec rm -rf {} +
