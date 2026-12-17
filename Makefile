PYTHON ?= python3
VENV ?= .venv
VENV_PYTHON := $(VENV)/bin/python
VENV_PIP := $(VENV)/bin/pip
VENV_PYTEST := $(VENV)/bin/pytest
STAMP := $(VENV)/.installed

.DEFAULT_GOAL := help

.PHONY: help install test run clean

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

define ensure_venv
	@test -x "$(VENV_PYTHON)" || $(PYTHON) -m venv "$(VENV)"
	$(VENV_PIP) install -r requirements.txt
	@touch "$(STAMP)"
endef

$(STAMP): requirements.txt
	$(ensure_venv)

install: ## Create .venv and install dependencies
	$(ensure_venv)

test: $(STAMP) ## Run the test suite
	$(VENV_PYTEST) -q

run: $(STAMP) ## Run the procurement pipeline
	$(VENV_PYTHON) pipeline.py

clean: ## Remove virtual environment and caches
	rm -rf "$(VENV)" __pycache__ .pytest_cache
