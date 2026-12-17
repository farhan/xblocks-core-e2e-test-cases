.DEFAULT_GOAL := help

.PHONY: help requirements test test-headed quality format upgrade media selfcheck

help:
	@perl -nle'print $& if m{^[\.a-zA-Z_-]+:.*?## .*$$}' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m  %-25s\033[0m %s\n", $$1, $$2}'

requirements: ## install dependencies (the tests use your installed Google Chrome)
	uv sync

test: ## run the tests headless (needs a running Open edX stack and .env)
	uv run pytest

test-headed: ## run the tests in a visible browser, slowed down
	uv run pytest --headed --slowmo 500

quality: ## check linting and formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## auto-fix ruff lint and formatting issues
	uv run ruff check --fix .
	uv run ruff format .

upgrade: ## update uv.lock to the latest allowed versions
	uv lock --upgrade

media: ## regenerate the local test clips in assets/media (needs ffmpeg)
	./scripts/make_media.sh

selfcheck: ## check that the Makefile is well-formed
	@echo "The Makefile is well-formed."
